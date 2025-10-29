# backend/app/routes/resume_parsing.py
from fastapi import APIRouter, UploadFile, Form, HTTPException
from datetime import datetime
import shutil, os
from supabase import create_client
from ML_models.ai_video_interview.utils import storage_utils
from ML_models.resume_parsing.pipeline import (
    run_resume_parsing,
    run_resume_evaluation,
)

# ✅ Use prefix="/resume" to match Swagger paths
router = APIRouter(prefix="/resume", tags=["Resume Parsing"])

# === Supabase Client ===
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# ---------------------------------------------------------------
# 1️⃣ Upload Resume → Parse and Store Summary + Embeddings
# ---------------------------------------------------------------
@router.post("/upload_resume/")
async def upload_resume(
    file: UploadFile,
    candidate_id: str = Form(...),
    candidate_name: str = Form(...),
):
    """
    Upload resume to Supabase Storage, create parsed_resumes entry,
    and trigger Celery background parsing.
    """
    os.makedirs("uploads", exist_ok=True)
    local_path = f"uploads/{candidate_id}.pdf"

    # Save locally first
    with open(local_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Upload to Supabase Storage
    remote_path = f"resumes/{candidate_id}.pdf"
    try:
        storage_utils.upload_file(local_path, remote_path)
        print(f"[{candidate_id}] ✅ Resume uploaded successfully.")
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Upload failed: {e}")
        raise HTTPException(status_code=500, detail="Resume upload failed")

    # Optional: create placeholder record
    try:
        supabase.table("parsed_resumes").upsert({
            "candidate_id": candidate_id,
            "candidate_name": candidate_name,
            "created_at": datetime.now().isoformat(),
        }).execute()
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Placeholder insert skipped: {e}")

    # Trigger background parsing
    run_resume_parsing.delay(candidate_id, candidate_name)

    # Cleanup local file
    try:
        os.remove(local_path)
    except Exception:
        pass

    return {
        "status": "queued",
        "candidate_id": candidate_id,
        "message": "Resume uploaded and parsing started."
    }

# ---------------------------------------------------------------
# 2️⃣ Evaluate Candidate for Job (After Application)
# ---------------------------------------------------------------
@router.post("/evaluate_resume/")
async def evaluate_resume(
    candidate_id: str = Form(...),
    candidate_name: str = Form(...),
    job_title: str = Form(...),
):
    """
    Evaluate candidate's stored resume against job_postings data.
    Automatically fetches job description & requirements.
    """

    # Fetch job details from Supabase
    job_data = supabase.table("job_postings") \
        .select("description, requirements") \
        .eq("title", job_title) \
        .limit(1) \
        .execute()

    if not job_data.data:
        raise HTTPException(status_code=404, detail=f"No job posting found for {job_title}")

    print(f"[{candidate_id}] 🚀 Queuing evaluation for {job_title}")

    # Trigger Celery background evaluation task
    run_resume_evaluation.delay(candidate_id, candidate_name, job_title)

    return {
        "status": "queued",
        "candidate_id": candidate_id,
        "job_title": job_title,
        "message": f"Evaluation started for {job_title}",
    }
