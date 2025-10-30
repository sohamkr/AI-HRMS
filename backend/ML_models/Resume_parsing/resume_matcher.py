import os
import json
import time
from typing import List, Dict, Any
import pymupdf  
from sentence_transformers import SentenceTransformer, util
from langchain_groq import ChatGroq
from langchain.prompts import PromptTemplate
from langchain.output_parsers import ResponseSchema, StructuredOutputParser
from supabase import create_client
from dotenv import load_dotenv
import pprint


# ======================================================
# 1️⃣ Load Environment & Initialize Models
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
# 3️⃣ Embedding Utilities
# ======================================================
def extract_text_from_pdf(file_path: str) -> str:
    text = []
    with pymupdf.open(file_path) as doc:
        for page in doc:
            content = page.get_text("text").strip()
            if content:
                text.append(content)
    return "\n".join(text).strip()

def get_jd_embedding(jd_text: str):
    """Return cached or new embedding for the JD."""
    if jd_text in jd_embedding_cache:
        return jd_embedding_cache[jd_text]
    emb = embedder.encode(jd_text, convert_to_tensor=True)
    jd_embedding_cache[jd_text] = emb
    return emb

def get_parser_and_prompt():
    schemas = [
        ResponseSchema(name="match_score", description="Overall JD match score (0–100)."),
        ResponseSchema(name="strengths", description="List of strong skills or experiences relevant to JD."),
        ResponseSchema(name="missing_skills", description="List of missing skills compared to JD."),
        ResponseSchema(name="summary", description="A concise summary of the candidate’s resume including skills(this should include all the skills), projects and achievements."),
    ]

    structured_parser = StructuredOutputParser.from_response_schemas(response_schemas)
    format_instructions = structured_parser.get_format_instructions()

    prompt = PromptTemplate(
        template=(
            "You are an AI HR evaluator. Compare the candidate's resume with the job description "
            "and return a JSON object strictly following this format:\n\n"
            "{format_instructions}\n\n"
            "Do NOT include explanations or any text outside the JSON.\n\n"
            "Job Description:\n{jd_text}\n\n"
            "Candidate Resume:\n{resume_text}"
        ),
        input_variables=["jd_text", "resume_text"],
        partial_variables={"format_instructions": format_instructions},
    )
    return prompt, structured_parser

# ======================================================
# 1️⃣ Store Parsed Resume
# ======================================================
def store_parsed_resume(candidate_id: str, candidate_name: str, resume_path: str):
    resume_text = extract_text_from_pdf(resume_path)
    if not resume_text:
        raise ValueError("❌ Could not extract text from resume")

    resume_embeddings = embedder.encode(resume_text).tolist()

    parser, prompt = get_parser_and_prompt()
    summary_prompt = f"Summarize the following resume in a paragraph: {resume_text[:2000]}"
    summary_response = llm.invoke(summary_prompt)
    resume_summary = summary_response.content.strip()

    payload = {
        "candidate_id": candidate_id,
        "candidate_name": candidate_name,
        "resume_summary": resume_summary,
        "resume_embeddings": resume_embeddings,
        "updated_at": "now()",
    }

    # Upsert into parsed_resumes
    supabase.table("parsed_resumes").upsert(payload, on_conflict=["candidate_id"]).execute()
    print(f"[{candidate_id}] ✅ Resume summary & embeddings stored successfully.")

    return {"status": "completed"}

# ======================================================
# 2️⃣ Evaluate Resume for Job
# ======================================================
def evaluate_resume_for_job(candidate_id: str, candidate_name: str, job_title: str):
    """Evaluate a candidate's resume against a specific job title using embeddings + LLM reasoning."""

    # --- 1️⃣ Fetch candidate resume embeddings + summary ---
    res = supabase.table("parsed_resumes").select("resume_summary, resume_embeddings").eq("candidate_id", candidate_id).execute()
    if not res.data:
        raise ValueError("Resume not found for candidate.")

    resume_summary = res.data[0]["resume_summary"]
    resume_embeddings = res.data[0]["resume_embeddings"]

    # --- 2️⃣ Fetch job description + requirements ---
    job_data = supabase.table("job_postings").select("description, requirements").eq("title", job_title).limit(1).execute()
    if not job_data.data:
        raise ValueError(f"No job posting found for title: {job_title}")

    job_info = job_data.data[0]
    jd_text = f"{job_info.get('description', '')}\n\nRequirements:\n{job_info.get('requirements', '')}"

    # --- 3️⃣ Compute JD embedding + cosine similarity ---
    jd_emb = get_jd_embedding(jd_text)
    sim_score = max(0.0, min(100.0, float(util.cos_sim(jd_emb, resume_embeddings)[0][0]) * 100))

    # --- 4️⃣ LLM reasoning with numerical context ---
    parser, prompt = get_parser_and_prompt()
    query = prompt.format(
        jd_text=jd_text[:1200],
        resume_text=f"{resume_summary}\n\n[Embedding Similarity Score: {round(sim_score, 2)}%]"
    )

    try:
        response = llm.invoke(query)
        raw_text = response.content.strip()
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        print(f"[{candidate_id}] ⚠️ LLM output parsing failed — fallback to numeric similarity.")
        data = {"match_score": round(sim_score, 2), "strengths": [], "missing_skills": []}
    except Exception as e:
        print(f"[{candidate_id}] ❌ LLM evaluation error: {e}")
        data = {"match_score": round(sim_score, 2), "strengths": [], "missing_skills": []}

    # --- 5️⃣ Finalize match score ---
    if not data.get("match_score"):
        data["match_score"] = round(sim_score, 2)

    # --- 6️⃣ Store results in Supabase ---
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
        print(f"[{candidate_id}] 🎯 Evaluation stored successfully for {job_title}")
    except Exception as e:
        print(f"[{candidate_id}] ❌ Failed to save evaluation in Supabase: {e}")

    return data
