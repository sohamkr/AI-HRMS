import os
from datetime import datetime
from pathlib import Path
from supabase import create_client
from ML_models.ai_video_interview.utils.queue_utils import celery_app
from ML_models.resume_parsing.resume_matcher import store_parsed_resume, evaluate_resume_for_job
from ML_models.ai_video_interview.utils import storage_utils

# === Supabase Setup ===
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


# -------------------------
# 1️⃣ Task: Resume Parsing
# -------------------------
@celery_app.task(name="ML_models.resume_parsing.pipeline.run_resume_parsing")
def run_resume_parsing(candidate_id: str, candidate_name: str):
    """Parse a candidate's resume, extract embeddings, and store in parsed_resumes."""
    print(f"[{candidate_id}] 🚀 Starting resume parsing for {candidate_name}")

    temp_dir = Path(os.getenv("TEMP", "/tmp"))
    local_resume_path = str(temp_dir / f"{candidate_id}.pdf")
    remote_resume_path = f"resumes/{candidate_id}.pdf"

    # --- Download from Supabase ---
    try:
        storage_utils.download_file(remote_resume_path, local_resume_path)
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Resume download failed: {e}")
        return {"status": "error", "message": "Resume download failed"}

    # --- Parse and store ---
    try:
        result = store_parsed_resume(candidate_id, candidate_name, local_resume_path)
        print(f"[{candidate_id}] ✅ Resume parsing completed and stored.")
    except Exception as e:
        print(f"[{candidate_id}] ❌ Parsing failed: {e}")
        result = {"status": "failed", "error": str(e)}

    # --- Cleanup ---
    try:
        if os.path.exists(local_resume_path):
            os.remove(local_resume_path)
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Cleanup failed: {e}")

    return result


# -------------------------
# 2️⃣ Task: Job Evaluation
# -------------------------
@celery_app.task(name="ML_models.resume_parsing.pipeline.run_resume_evaluation")
def run_resume_evaluation(candidate_id: str, candidate_name: str, job_title: str):
    """
    Compare a candidate's parsed resume with the given job title from job_postings.
    Uses stored resume embeddings and summary.
    """
    print(f"[{candidate_id}] 🎯 Starting evaluation for job: {job_title}")

    try:
        result = evaluate_resume_for_job(candidate_id, candidate_name, job_title)
        print(f"[{candidate_id}] ✅ Evaluation completed for {job_title}")
        return {"status": "completed", "result": result}
    except Exception as e:
        print(f"[{candidate_id}] ❌ Evaluation failed for {job_title}: {e}")
        return {"status": "failed", "error": str(e)}
