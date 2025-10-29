import os
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
from dotenv import load_dotenv
from celery import Celery

# Load environment variables
load_dotenv()

# ======================================================
# Redis / Upstash Configuration Helper
# ======================================================
def _ensure_rediss_and_ssl_params(url: str) -> str:
    """
    Ensures Celery broker URLs use 'rediss://' for secure Upstash Redis
    and include ssl_cert_reqs=NONE if needed.
    """
    if not url:
        return url

    p = urlparse(url)
    scheme = p.scheme.lower()

    if scheme in ("http", "https"):
        raise ValueError("Celery requires redis:// or rediss:// URLs, not HTTP(S).")

    # Auto-upgrade to rediss:// for Upstash
    if scheme == "redis" and "upstash.io" in p.netloc:
        scheme = "rediss"

    # Add missing SSL params for Upstash
    query = parse_qs(p.query)
    if scheme == "rediss" and "ssl_cert_reqs" not in query:
        query["ssl_cert_reqs"] = ["CERT_NONE"]

    new_query = urlencode(query, doseq=True)
    new_parts = (scheme, p.netloc, p.path, p.params, new_query, p.fragment)
    return urlunparse(new_parts)


# ======================================================
# Resolve Redis URLs
# ======================================================
_candidates = [os.getenv("REDIS_URL"), os.getenv("UPSTASH_REDIS_URL")]
broker_url = next((u for u in _candidates if u), None)

if not broker_url:
    raise RuntimeError("❌ Redis broker URL not found. Please set REDIS_URL or UPSTASH_REDIS_URL in .env.")

broker_url = _ensure_rediss_and_ssl_params(broker_url)
result_backend = os.getenv("CELERY_RESULT_BACKEND") or broker_url
result_backend = _ensure_rediss_and_ssl_params(result_backend)

os.environ["CELERY_BROKER_URL"] = broker_url
os.environ["CELERY_RESULT_BACKEND"] = result_backend



celery_app = Celery("hrms_tasks", broker=broker_url, backend=result_backend)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    result_expires=86400,  # 1 day
)

celery_app.autodiscover_tasks([
    "ML_models.ai_video_interview",
    "ML_models.resume_parsing",        
])

# Force import pipelines so Celery registers them
import ML_models.ai_video_interview.pipeline
import ML_models.resume_parsing.pipeline

# # ======================================================
# # Optional Queue Routing (advanced optimization)
# # ======================================================
# celery_app.conf.task_routes = {
#     "ML_models.resume_parsing.pipeline.run_resume_parsing": {"queue": "resume_parsing"},
#     "ML_models.resume_parsing.pipeline.run_resume_evaluation": {"queue": "resume_evaluation"},
#     "ML_models.ai_video_interview.pipeline.run_full_analysis": {"queue": "ai_video_interview"},
# }

# print("✅ Celery app initialized successfully with Redis broker:", broker_url)
