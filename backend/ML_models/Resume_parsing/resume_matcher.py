import os
import json
import pymupdf
from sentence_transformers import SentenceTransformer, util
from langchain_groq import ChatGroq
from langchain.prompts import PromptTemplate
from langchain.output_parsers import ResponseSchema, StructuredOutputParser
from supabase import create_client
from dotenv import load_dotenv

# ======================================================
# Load Env & Models
# ======================================================
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

if not all([GROQ_API_KEY, SUPABASE_URL, SUPABASE_KEY]):
    raise ValueError("⚠️ Missing environment variables in .env")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
llm = ChatGroq(model="llama-3.1-8b-instant", api_key=GROQ_API_KEY)

jd_embedding_cache = {}

# ======================================================
# Utilities
# ======================================================
def extract_text_from_pdf(file_path: str) -> str:
    """Extracts plain text from a PDF file using PyMuPDF."""
    text = []
    with pymupdf.open(file_path) as doc:
        for page in doc:
            content = page.get_text("text").strip()
            if content:
                text.append(content)
    return "\n".join(text).strip()


def get_jd_embedding(jd_text: str):
    """Caches and returns embeddings for job descriptions."""
    if jd_text in jd_embedding_cache:
        return jd_embedding_cache[jd_text]
    emb = embedder.encode(jd_text, convert_to_tensor=True)
    jd_embedding_cache[jd_text] = emb
    return emb


def get_parser_and_prompt():
    """Builds a safe structured LLM output parser and prompt."""
    schemas = [
        ResponseSchema(name="match_score", description="Overall JD match score (0–100)."),
        ResponseSchema(name="strengths", description="List of skills or experiences explicitly mentioned in the resume that match the job."),
        ResponseSchema(name="missing_skills", description="List of required skills not found in the resume."),
        ResponseSchema(name="summary", description="A concise factual summary of the candidate’s resume content. Do not infer or assume information."),
    ]
    parser = StructuredOutputParser.from_response_schemas(schemas)
    fmt = parser.get_format_instructions()

    prompt = PromptTemplate(
        template=(
            "You are an AI HR evaluator. Compare the following candidate resume with the job description. "
            "Return ONLY valid JSON — no markdown, no commentary, no explanations. "
            "Do not assume or infer anything not explicitly present in the resume.\n\n"
            "{format_instructions}\n\n"
            "=== Job Description ===\n{jd_text}\n\n"
            "=== Resume Text ===\n{resume_text}\n"
        ),
        input_variables=["jd_text", "resume_text"],
        partial_variables={"format_instructions": fmt},
    )
    return parser, prompt


# ======================================================
# 1️⃣ Store Parsed Resume
# ======================================================
def store_parsed_resume(candidate_id: str, candidate_name: str, resume_path: str):
    """Parses, embeds, and stores candidate's resume in Supabase."""
    print(f"[{candidate_id}] ⚙️ Starting resume parsing...")

    resume_text = extract_text_from_pdf(resume_path)
    if not resume_text:
        raise ValueError("❌ Could not extract text from resume")

    # Generate embeddings
    resume_embeddings = embedder.encode(resume_text).tolist()

    # Generate summary using LLM (safe fallback)
    summary_prompt = f"Summarize the following resume factually in 4-5 lines. Do not infer: {resume_text[:2000]}"
    try:
        summary_response = llm.invoke(summary_prompt)
        resume_summary = summary_response.content.strip()
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ LLM summary generation failed: {e}")
        resume_summary = resume_text[:500]  # fallback short snippet

    payload = {
        "candidate_id": candidate_id,
        "candidate_name": candidate_name,
        "resume_summary": resume_summary,
        "resume_embeddings": resume_embeddings,
        "updated_at": "now()",
    }

    # Manual upsert
    try:
        existing = supabase.table("parsed_resumes").select("candidate_id").eq("candidate_id", candidate_id).execute()
        if existing.data:
            supabase.table("parsed_resumes").update(payload).eq("candidate_id", candidate_id).execute()
            print(f"[{candidate_id}] 🔄 Updated existing parsed resume.")
        else:
            supabase.table("parsed_resumes").insert(payload).execute()
            print(f"[{candidate_id}] 🆕 Inserted new parsed resume.")
    except Exception as e:
        print(f"[{candidate_id}] ❌ Failed to store parsed resume: {e}")
        raise e

    return {"status": "completed"}


# ======================================================
# 2️⃣ Evaluate Resume for Job
# ======================================================
def evaluate_resume_for_job(candidate_id: str, candidate_name: str, job_title: str):
    """Compares candidate’s stored resume against a job posting from Supabase."""
    print(f"[{candidate_id}] 🚀 Starting evaluation for job: {job_title}")

    # --- Fetch stored resume data ---
    res = supabase.table("parsed_resumes").select("resume_summary, resume_embeddings").eq("candidate_id", candidate_id).execute()
    if not res.data:
        raise ValueError("❌ Resume not found for candidate.")
    resume_summary = res.data[0]["resume_summary"]
    resume_embeddings = res.data[0]["resume_embeddings"]

    # --- Fetch job posting ---
    job_data = supabase.table("job_postings").select("description, requirements").eq("title", job_title).limit(1).execute()
    if not job_data.data:
        raise ValueError(f"❌ No job posting found for title: {job_title}")

    job_info = job_data.data[0]
    jd_text = f"{job_info.get('description', '')}\n\nRequirements:\n{job_info.get('requirements', '')}"

    # --- Compute similarity ---
    jd_emb = get_jd_embedding(jd_text)
    try:
        sim_score = float(util.cos_sim(jd_emb, resume_embeddings)[0][0]) * 100
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ Similarity computation failed: {e}")
        sim_score = 0.0

    # --- LLM evaluation ---
    parser, prompt = get_parser_and_prompt()
    query = prompt.format(jd_text=jd_text[:1000], resume_text=resume_summary[:1500])

    try:
        response = llm.invoke(query)
        raw_text = response.content.strip()
        print(f"[{candidate_id}] 🤖 LLM Raw Response: {raw_text[:300]}...")

        # Clean Markdown or invalid JSON wrappers
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`").replace("json", "").strip()

        data = json.loads(cleaned)
    except Exception as e:
        print(f"[{candidate_id}] ⚠️ JSON parse/LLM error ({e}), falling back to similarity only.")
        data = {"match_score": round(sim_score, 2), "strengths": [], "missing_skills": []}

    # --- Post-process ---
    if not data.get("match_score"):
        data["match_score"] = round(sim_score, 2)
    if not data.get("strengths"):
        data["strengths"] = ["No clear strengths identified"]
    if not data.get("missing_skills"):
        data["missing_skills"] = ["No major missing skills detected"]

    # --- Store evaluation ---
    payload = {
        "candidate_id": candidate_id,
        "candidate_name": candidate_name,
        "job_title": job_title,
        "match_score": data.get("match_score", 0),
        "strengths": data.get("strengths", []),
        "missing_skills": data.get("missing_skills", []),
        "updated_at": "now()",
    }

    try:
        supabase.table("job_applications_matches").insert(payload).execute()
        print(f"[{candidate_id}] 🎯 Evaluation stored for job: {job_title}")
    except Exception as e:
        print(f"[{candidate_id}] ❌ Failed to insert evaluation: {e}")

    return data


# ======================================================
# Example Usage
# ======================================================
if __name__ == "__main__":
    CANDIDATE_ID = "12345"
    CANDIDATE_NAME = "Test Candidate"
    JOB_TITLE = "AI Engineer"
    TEST_RESUME = "C:/path/to/resume.pdf"

    print("⚙️ Storing parsed resume...")
    store_parsed_resume(CANDIDATE_ID, CANDIDATE_NAME, TEST_RESUME)

    print("\n🎯 Evaluating for job...")
    evaluate_resume_for_job(CANDIDATE_ID, CANDIDATE_NAME, JOB_TITLE)
