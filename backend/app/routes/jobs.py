from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import HTTPBearer
from app.supabase_client import supabase
from app.schemas.hr import JobResponse
from app.schemas.application import JobApplicationCreate, JobApplicationResponse
from app.decorators import cached_endpoint
from typing import List
from ML_models.resume_parsing.pipeline import run_resume_evaluation
from pydantic import BaseModel

security = HTTPBearer()

router = APIRouter(prefix="/jobs", tags=["jobs"])


# ======================================================
# Get All Jobs
# ======================================================
@router.get("/", response_model=List[JobResponse])
# @cached_endpoint("open_jobs", ttl=300)
def get_open_jobs(page: int = 1, limit: int = 10):
    try:
        offset = (page - 1) * limit
        response = (
            supabase.table("job_postings")
            .select("*, companies!left(name)")
            .eq("status", "open")
            .range(offset, offset + limit - 1)
            .execute()
        )
        jobs = response.data

        for job in jobs:
            job["company_name"] = job.get("companies", {}).get("name")
            if "companies" in job:
                del job["companies"]

            # Fetch department name separately
            if job.get("department_id"):
                dept_response = (
                    supabase.table("departments")
                    .select("name")
                    .eq("id", job["department_id"])
                    .execute()
                )
                if dept_response.data:
                    job["department_name"] = dept_response.data[0]["name"].strip()
                else:
                    job["department_name"] = "Unknown Department"
            else:
                job["department_name"] = "Unknown Department"

        return [JobResponse(**job) for job in jobs]

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ======================================================
# Get Job Details
# ======================================================
@router.get("/{job_id}")
@cached_endpoint("job_details", ttl=300)
def get_job_details(job_id: str):
    try:
        response = (
            supabase.table("job_postings")
            .select("*, companies!left(name)")
            .eq("id", job_id)
            .execute()
        )
        if not response.data:
            raise HTTPException(status_code=404, detail="Job not found")

        job = response.data[0]
        job["company_name"] = job.get("companies", {}).get("name")
        if "companies" in job:
            del job["companies"]

        # Fetch department name
        if job.get("department_id"):
            dept_response = (
                supabase.table("departments")
                .select("name")
                .eq("id", job["department_id"])
                .execute()
            )
            if dept_response.data:
                job["department_name"] = dept_response.data[0]["name"].strip()
            else:
                job["department_name"] = "Unknown Department"
        else:
            job["department_name"] = "Unknown Department"

        return job
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ======================================================
# Get Current Candidate
# ======================================================
def get_current_candidate(token: str = Depends(security)):
    try:
        response = supabase.auth.get_user(token.credentials)
        user = response.user
        if not user:
            raise HTTPException(status_code=401, detail="Invalid token")
        role = user.user_metadata.get("role", "employee")
        if role != "candidate":
            raise HTTPException(
                status_code=403, detail="Access denied. Candidate role required."
            )
        return user
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid token")


# ======================================================
# Apply for Job (Modified)
# ======================================================
class ApplyRequest(BaseModel):
    candidate_id: str
    candidate_name: str
    job_title: str


@router.post("/{job_id}/apply")
def apply_for_job(
    job_id: str,
    body: ApplyRequest,
    current_user=Depends(get_current_candidate),
):
    """
    Candidate applies for a job — directly triggers Celery resume evaluation.
    Does not insert into Supabase or perform duplicate checks.
    Evaluation and storage happen inside the ML pipeline.
    """
    try:
        # Optional: Verify job exists (ensures valid job_id)
        job_response = (
            supabase.table("job_postings").select("title").eq("id", job_id).execute()
        )
        if not job_response.data:
            raise HTTPException(status_code=404, detail="Job not found")

        job_title = job_response.data[0].get("title", body.job_title)

        # ✅ Trigger Celery task asynchronously
        run_resume_evaluation.delay(
            current_user.id,
            body.candidate_name,
            job_title,
        )

        return {
            "message": f"Resume evaluation started for {body.candidate_name} - {job_title}",
            "job_id": job_id,
            "candidate_id": body.candidate_id,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to trigger evaluation: {str(e)}"
        )
