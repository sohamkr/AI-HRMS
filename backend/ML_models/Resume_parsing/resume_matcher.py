import os
import json
import pymupdf
from sentence_transformers import SentenceTransformer, util
from langchain_groq import ChatGroq
from langchain.prompts import PromptTemplate
from langchain.output_parsers import ResponseSchema, StructuredOutputParser
from dotenv import load_dotenv

# ======================================================
# Load Env & Models
# ======================================================
load_dotenv()
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
if not GROQ_API_KEY:
    raise ValueError("⚠️ Missing GROQ_API_KEY in .env")

embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
llm = ChatGroq(model="llama-3.1-8b-instant", api_key=GROQ_API_KEY)

jd_embedding_cache = {}


# ======================================================
# Utilities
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
    if jd_text in jd_embedding_cache:
        return jd_embedding_cache[jd_text]
    emb = embedder.encode(jd_text, convert_to_tensor=True)
    jd_embedding_cache[jd_text] = emb
    return emb


# ======================================================
# Prompt Setup
# ======================================================
def get_parser_and_prompt():
    schemas = [
        ResponseSchema(name="match_score", description="Overall JD match score (0–100)."),
        ResponseSchema(name="strengths", description="List of strong skills or experiences relevant to JD."),
        ResponseSchema(name="missing_skills", description="List of missing skills compared to JD."),
        ResponseSchema(name="summary", description="A summary of the candidate's resume, including their extra curricular acitivites, projects, project names, achievements and achievement names summaries."),
    ]
    parser = StructuredOutputParser.from_response_schemas(schemas)
    fmt = parser.get_format_instructions()

    prompt = PromptTemplate(
        template=(
            "You are an expert AI HR evaluator. Compare the resume with the job description "
            "and output ONLY a valid JSON object in this format:\n\n"
            "{format_instructions}\n\n"
            "Job Description:\n{jd_text}\n\n"
            "Candidate Resume:\n{resume_text}"
        ),
        input_variables=["jd_text", "resume_text"],
        partial_variables={"format_instructions": fmt},
    )
    return parser, prompt


# ======================================================
# Main Function
# ======================================================
def parse_resume(file_path: str, job_description: str) -> dict:
    resume_text = extract_text_from_pdf(file_path)
    if not resume_text:
        raise ValueError("❌ Could not extract text from resume")

    # Compute similarity (optional metric for relevance)
    jd_emb = get_jd_embedding(job_description)
    res_emb = embedder.encode(resume_text, convert_to_tensor=True)
    sim_score = float(util.cos_sim(res_emb, jd_emb)[0][0]) * 100

    parser, prompt = get_parser_and_prompt()
    query = prompt.format(jd_text=job_description[:1000], resume_text=resume_text[:1500])

    response = llm.invoke(query)
    raw_text = response.content.strip()

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError:
        try:
            data = parser.parse(raw_text)
        except Exception:
            data = {
                "match_score": round(sim_score, 2),
                "strengths": [],
                "missing_skills": [],
                "summary": "Parsing failed — invalid LLM response.",
            }

    # Add similarity score if LLM score missing
    if not data.get("match_score"):
        data["match_score"] = round(sim_score, 2)

    return data


# ======================================================
# Example Usage
# ======================================================
if __name__ == "__main__":
    JD = """
    We are hiring an AI/ML Engineer with experience in deep learning (PyTorch, CNNs, transformers),
    data preprocessing, and model optimization. Experience with cloud MLOps is a plus.
    """

    resume_path = "C:/Users/PRATHAM/OneDrive/Desktop/HRMS--Hackathon/backend/ML_models/Resume_parsing/Mishika Goyal.pdf"

    print("⚙️ Parsing resume...")
    result = parse_resume(resume_path, JD)

    print("\n✅ Final Output:\n", result)
