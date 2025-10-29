from dotenv import load_dotenv
load_dotenv()
import os
import traceback

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.requests import Request

# Import Redis client
from app.redis_client import redis_client

# Import middleware
from app.middleware import RateLimitMiddleware, CacheMiddleware

# Import routers
from app.routes import auth, hr, public, jobs, candidate, ai_interview
from app.payroll.routes import router as payroll_router
from app.performance.routes import router as perf_router
from app.leave.routes import router as leave_router

async def lifespan(app: FastAPI):
    # Startup
    try:
        if redis_client.redis.ping():
            print("✓ Upstash Redis connected successfully!")
        else:
            print("✗ Upstash Redis connection failed")
    except Exception as e:
        print(f"✗ Upstash Redis connection error: {e}")

    yield

    # Shutdown (optional cleanup)
    print("Shutting down...")

app = FastAPI(lifespan=lifespan, title="HRMS Main API")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Custom middlewares
app.add_middleware(RateLimitMiddleware, requests_per_minute=100)
app.add_middleware(CacheMiddleware, cache_ttl=300)

# Root endpoint
@app.get("/")
def read_root():
    """Provides a welcome message for the API root."""
    return {"message": "Welcome to the HRMS API"}

@app.get("/health")
def health_check():
    """Checks if the API server is running."""
    return {"status": "ok"}

@app.get("/test-supabase")
def test_supabase():
    return {"message": "Supabase client is set up correctly"}

# Include routers
app.include_router(auth.router)
app.include_router(hr.router)
app.include_router(public.router)
app.include_router(jobs.router)
app.include_router(candidate.router)
app.include_router(payroll_router)
app.include_router(leave_router)
app.include_router(perf_router, prefix="/api/performance")
app.include_router(ai_interview.router)

# DEV-only: detailed exception handler (temporary — remove in prod)
@app.exception_handler(Exception)
async def dev_exception_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    print("=== DEV EXCEPTION TRACEBACK START ===")
    print(tb)
    print("=== DEV EXCEPTION TRACEBACK END ===")
    return JSONResponse(status_code=500, content={"error": str(exc), "traceback": tb})
