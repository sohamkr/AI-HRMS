import os
from datetime import datetime
from pathlib import Path
from supabase import create_client
from ML_models.ai_video_interview.utils.queue_utils import celery_app
from ML_models.Resume_parsing.resume_matcher import parse_resume  # ✅ your resume parser

# === Supabase Client ===
SUPABASE_URL: str = os.environ.get("SUPABASE_URL")
SUPABASE_KEY: str = os.environ.get("SUPABASE_SERVICE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


@celery_app.task(name="ML_models.resume_parsing.pipeline.run_resume_parsing")
def run_resume_parsing(candidate_id: str, candidate_name: str, job_title: str, job_description: str):
    """
    Celery task for asynchronous resume parsing.
    Runs in the background and inserts a Supabase record *only* when completed.
    """
    print(f"[{candidate_id}] 🚀 Starting resume parsing for candidate: {candidate_name} ({job_title})")

    temp_dir = Path(os.getenv("TEMP", "/tmp"))
    local_resume_path = str(temp_dir / f"{candidate_id}.pdf")

    # --- 1️⃣ Download from Supabase Storage ---
    remote_resume_path = f"resumes/{candidate_id}.pdf"
    try:
        from ML_models.ai_video_interview.utils import storage_utils
        storage_utils.download_file(remote_resume_path, local_resume_path)
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Resume download failed: {e}")
        _insert_final_record(
            candidate_id=candidate_id,
            candidate_name=candidate_name,
            job_title=job_title,
            match_score=0,
            strengths=[],
            missing_skills=[],
            summary=f"Download failed: {str(e)}",
            status="failed"
        )
        return {"status": "error", "message": "Resume download failed"}

    # --- 2️⃣ Parse Resume ---
    try:
        result = parse_resume(local_resume_path, job_description)
        result["status"] = "completed"
    except Exception as e:
        print(f"[{candidate_id}] ❌ Resume parsing failed: {e}")
        result = {
            "status": "failed",
            "match_score": 0,
            "strengths": [],
            "missing_skills": [],
            "summary": f"Parsing failed: {str(e)}",
        }

    # --- 3️⃣ Insert Final Result into Supabase ---
    try:
        _insert_final_record(
            candidate_id=candidate_id,
            candidate_name=candidate_name,
            job_title=job_title,
            match_score=result.get("match_score", 0),
            strengths=result.get("strengths", []),
            missing_skills=result.get("missing_skills", []),
            summary=result.get("summary", ""),
            status=result.get("status", "failed"),
        )

        print(f"[{candidate_id}] ✅ Resume parsing result ({result['status']}) inserted successfully for {candidate_name}.")
    except Exception as e:
        print(f"[{candidate_id}] ❌ Failed to insert result in Supabase: {e}")

    # --- 4️⃣ Cleanup ---
    try:
        if os.path.exists(local_resume_path):
            os.remove(local_resume_path)
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Failed to clean up local file: {e}")

    return {"status": result.get("status", "unknown")}


# === Helper Function ===
def _insert_final_record(candidate_id, candidate_name, job_title, match_score, strengths, missing_skills, summary, status):
    """Insert final resume parsing result into Supabase after processing completes."""
    try:
        supabase.table("parsed_resumes").insert({
            "candidate_id": candidate_id,
            "candidate_name": candidate_name,
            "job_title": job_title,
            "match_score": match_score,
            "strengths": strengths,
            "missing_skills": missing_skills,
            "summary": summary,
            "status": status,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }).execute()
        print(f"[{candidate_id}] 📝 Final record inserted ({status}) for {candidate_name}.")
    except Exception as e:
        print(f"[{candidate_id}] ❌ Error inserting final record: {e}")
