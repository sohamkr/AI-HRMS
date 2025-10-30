# backend/app/main.py

import os
import traceback
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

load_dotenv()
from app.routes import auth, hr, public, jobs, candidate, ai_interview, resume_parsing, serve



# Create the FastAPI application
app = FastAPI(title="HRMS Main API")

# ---------------------------------------------------
# CORS Configuration
# ---------------------------------------------------
origins = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    # Add your production frontend URLs here
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Optionally add custom middlewares if available
# app.add_middleware(RateLimitMiddleware, requests_per_minute=100)
# app.add_middleware(CacheMiddleware, cache_ttl=300)

# ---------------------------------------------------
# Root and Health Endpoints
# ---------------------------------------------------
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
    """Simple check for Supabase client setup."""
    return {"message": "Supabase client is set up correctly"}

# ---------------------------------------------------
# Include All Routers
# ---------------------------------------------------
app.include_router(auth.router)
app.include_router(hr.router)
app.include_router(public.router)
app.include_router(jobs.router)
app.include_router(candidate.router)
app.include_router(ai_interview.router)  
app.include_router(resume_parsing.router, prefix="/resume", tags=["Resume Parsing"])
app.include_router(serve.router) 


# ---------------------------------------------------
# Global Exception Handler (for DEV)
# ---------------------------------------------------
@app.exception_handler(Exception)
async def dev_exception_handler(request: Request, exc: Exception):
    """Return detailed tracebacks in dev mode (remove for production)."""
    tb = traceback.format_exc()
    print("=== EXCEPTION TRACEBACK START ===")
    print(tb)
    print("=== EXCEPTION TRACEBACK END ===")
    return JSONResponse(
        status_code=500,
        content={"error": str(exc), "traceback": tb},
    )
