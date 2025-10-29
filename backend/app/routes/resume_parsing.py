from fastapi import APIRouter, UploadFile, Form
from datetime import datetime
import shutil, os
from supabase import create_client
from ML_models.resume_parsing.pipeline import run_resume_parsing
from ML_models.ai_video_interview.utils import storage_utils

router = APIRouter()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


@router.post("/upload_resume/")
async def upload_resume(
    file: UploadFile,
    candidate_id: str = Form(...),
    candidate_name: str = Form(...),
    job_title: str = Form(...),
    job_description: str = Form(...)
):
    """Upload resume to Supabase and trigger Celery parsing task."""
    os.makedirs("uploads", exist_ok=True)
    local_path = f"uploads/{candidate_id}.pdf"

    # Save locally first
    with open(local_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Upload file to Supabase Storage
    remote_path = f"resumes/{candidate_id}.pdf"
    try:
        from ML_models.ai_video_interview.utils import storage_utils
        storage_utils.upload_file(local_path, remote_path)
    except Exception as e:
        print(f"⚠️ Upload failed: {e}")
        return {"status": "error", "message": "Resume upload failed"}

    # ✅ Just trigger the Celery worker — no DB insert here
    run_resume_parsing.delay(candidate_id, candidate_name, job_title, job_description)

    return {
        "status": "processing",
        "message": f"Resume uploaded. Parsing for {candidate_name} started.",
        "candidate_id": candidate_id
    }


@router.get("/resume_status/{candidate_id}")
def get_resume_status(candidate_id: str):
    """Return current parsing status and results."""
    data = supabase.table("parsed_resumes").select("*").eq("candidate_id", candidate_id).execute()
    if not data.data:
        return {"status": "not_found"}
    return data.data[0]
