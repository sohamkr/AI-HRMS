# app/routes/serve.py
import os
import logging
from typing import List, Dict, Optional, Any
from typing import Tuple

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from dotenv import load_dotenv
import pandas as pd
import joblib

# supabase client
from supabase import create_client, Client

# load environment
load_dotenv()

# logging
logger = logging.getLogger("attrition_router")
logging.basicConfig(level=logging.INFO)

router = APIRouter(prefix="/ml", tags=["Attrition Prediction"])

# config
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
MODEL_PATH = os.getenv(
    "ATTRITION_MODEL_PATH",
    os.path.join(os.path.dirname(__file__), "..", "..", "ML_models", "employee_attrition", "models", "attrition.joblib")
)

# global placeholders (initialized at startup)
supabase: Optional[Client] = None
MODEL: Optional[Any] = None
THRESHOLD: float = 0.5


# -------------------------
# Pydantic input model
# -------------------------
class EmployeeInput(BaseModel):
    EmployeeID: Optional[str] = None
    Age: Optional[int] = None
    Gender: Optional[str] = None
    MaritalStatus: Optional[str] = None
    Department: Optional[str] = None
    JobRole: Optional[str] = None
    YearsAtCompany: Optional[int] = None
    YearsSinceLastPromotion: Optional[int] = None
    MonthlyIncome: Optional[float] = None
    WorkLifeBalance: Optional[int] = None
    JobSatisfaction: Optional[int] = None
    PerformanceRating: Optional[int] = None
    CommuteDistance: Optional[float] = None
    NumberOfCompaniesWorked: Optional[int] = None


# -------------------------
# Startup: init supabase and load model (deferred to startup)
# -------------------------
@router.on_event("startup")
def startup():
    global supabase, MODEL, THRESHOLD
    # Supabase init
    if SUPABASE_URL and SUPABASE_KEY:
        try:
            supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
            logger.info("Supabase client initialized")
        except Exception as e:
            supabase = None
            logger.exception("Failed to initialize Supabase client: %s", e)
    else:
        supabase = None
        logger.warning("SUPABASE_URL or SUPABASE_KEY not set; Supabase client unavailable")

    # Model load
    try:
        if not os.path.exists(MODEL_PATH):
            logger.error("Attrition model file not found at: %s", MODEL_PATH)
            MODEL = None
            return
        saved = joblib.load(MODEL_PATH)
        MODEL = saved.get("model")
        THRESHOLD = saved.get("threshold", THRESHOLD)
        if MODEL is None:
            logger.error("Loaded joblib but 'model' key missing")
        else:
            logger.info("Loaded attrition model from %s (threshold=%s)", MODEL_PATH, THRESHOLD)
    except Exception as e:
        MODEL = None
        logger.exception("Failed to load attrition model: %s", e)


# -------------------------
# Helpers (robust to different supabase client shapes)
# -------------------------
def ensure_model():
    if MODEL is None:
        raise HTTPException(status_code=503, detail="Attrition model not loaded. Check server logs or ATTRITION_MODEL_PATH")


def ensure_supabase():
    if supabase is None:
        raise HTTPException(status_code=503, detail="Supabase client not configured. Set SUPABASE_URL and SUPABASE_KEY in .env")


def _parse_supabase_response(res) -> Tuple[Optional[Any], Optional[Any]]:
    """
    Normalize different shapes of Supabase client responses.
    Returns (data, error) where `error` is truthy when something went wrong.
    """
    # try attribute-style (APIResponse object)
    try:
        data = getattr(res, "data", None)
        error = getattr(res, "error", None)
        status_code = getattr(res, "status_code", None)
        if error:
            return data, error
        if status_code is not None:
            if int(status_code) // 100 != 2:
                return data, {"status_code": status_code, "message": "Non-2xx response"}
            return data, None
        if data is not None:
            return data, None
    except Exception:
        pass

    # try dict-like
    try:
        if isinstance(res, dict):
            data = res.get("data", None)
            error = res.get("error", None)
            status_code = res.get("status_code", res.get("status", None))
            if error:
                return data, error
            if status_code is not None:
                if int(status_code) // 100 != 2:
                    return data, {"status_code": status_code, "message": "Non-2xx response"}
                return data, None
            return data, None
    except Exception:
        pass

    # fallback: if it's list/dict, treat as data
    if isinstance(res, (list, dict)):
        return res, None

    # final fallback: try .data attribute or return as-is
    return getattr(res, "data", None) or None, None


def fetch_employee_rows_from_view() -> List[Dict]:
    """
    Fetch all rows from view employee_attrition_features.
    Returns list of dict rows (possibly empty).
    Raises RuntimeError on Supabase-level errors.
    """
    ensure_supabase()
    try:
        res = supabase.table("employee_attrition_features").select("*").execute()
    except Exception as e:
        logger.exception("Supabase query failed (exception on execute): %s", e)
        raise RuntimeError(f"Supabase query failed: {e}")

    data, error = _parse_supabase_response(res)
    if error:
        logger.error("Supabase returned an error when fetching features: %s", error)
        raise RuntimeError(f"Supabase fetch error: {error}")
    return data or []


def fetch_single_employee_from_view(employee_id: str) -> Optional[Dict]:
    ensure_supabase()
    try:
        res = supabase.table("employee_attrition_features").select("*").eq("EmployeeID", employee_id).limit(1).execute()
    except Exception as e:
        logger.exception("Supabase single-employee query failed: %s", e)
        raise RuntimeError(f"Supabase single-employee query failed: {e}")

    data, error = _parse_supabase_response(res)
    if error:
        logger.error("Supabase returned an error when fetching single employee: %s", error)
        raise RuntimeError(f"Supabase fetch single error: {error}")
    if not data:
        return None
    if isinstance(data, list):
        return data[0] if data else None
    return data


def insert_prediction_record(employee_id: str, prob: float, pred: int, model_version: str = "v1"):
    ensure_supabase()
    payload = {
        "employee_id": str(employee_id),
        "attrition_probability": float(prob),
        "attrition_prediction": int(pred),
        "model_version": model_version
    }
    try:
        res = supabase.table("attrition_predictions").insert(payload).execute()
    except Exception as e:
        logger.exception("Supabase insert failed with exception: %s", e)
        raise RuntimeError(f"Supabase insert failed: {e}")

    data, error = _parse_supabase_response(res)
    if error:
        logger.error("Supabase returned an error on insert: %s", error)
        raise RuntimeError(f"Supabase insert error: {error}")
    return data


# -------------------------
# Routes
# -------------------------
@router.get("/", summary="Attrition router root")
def root():
    return {"message": "HRMS Attrition Prediction API (router) is ready 🚀"}


@router.post("/predict_attrition/", summary="Predict attrition from provided employee JSON")
def predict_attrition(employee: EmployeeInput):
    """
    Input: JSON matching EmployeeInput (fields used in training).
    Returns probability and binary prediction using model threshold.
    """
    ensure_model()
    try:
        data = employee.dict()
        # drop EmployeeID if provided (model expects feature columns only)
        data.pop("EmployeeID", None)
        df = pd.DataFrame([data])
        proba = MODEL.predict_proba(df)[:, 1][0]
        pred = int(proba >= THRESHOLD)
        return {"attrition_probability": float(proba), "attrition_prediction": pred, "threshold": float(THRESHOLD)}
    except Exception as e:
        logger.exception("Prediction error: %s", e)
        raise HTTPException(status_code=500, detail=f"Prediction failed: {e}")


@router.get("/attrition_all/", summary="Predict attrition for all employees fetched from DB view")
def attrition_all(store_results: bool = True):
    """
    Fetch features from DB view 'employee_attrition_features', run predictions for all rows.
    If store_results=True, inserts predictions into 'attrition_predictions'.
    """
    ensure_model()
    rows = fetch_employee_rows_from_view()
    if not rows:
        raise HTTPException(status_code=404, detail="No employee rows returned from view")

    df = pd.DataFrame(rows)
    expected = [
        "EmployeeID", "Age", "Gender", "MaritalStatus", "Department", "JobRole",
        "YearsAtCompany", "YearsSinceLastPromotion", "MonthlyIncome", "WorkLifeBalance",
        "JobSatisfaction", "PerformanceRating", "CommuteDistance", "NumberOfCompaniesWorked"
    ]
    # fill missing expected columns with safe defaults
    for col in expected:
        if col not in df.columns:
            df[col] = "Unknown" if col in ["EmployeeID", "Gender", "MaritalStatus", "Department", "JobRole"] else 0

    employee_ids = df["EmployeeID"].astype(str).tolist()
    X = df.drop(columns=["EmployeeID"])

    try:
        proba = MODEL.predict_proba(X)[:, 1]
        preds = (proba >= THRESHOLD).astype(int)
    except Exception as e:
        logger.exception("Model prediction error: %s", e)
        raise HTTPException(status_code=500, detail=f"Model prediction error: {e}")

    results = []
    for eid, p, pr in zip(employee_ids, proba, preds):
        if store_results:
            try:
                insert_prediction_record(employee_id=eid, prob=float(p), pred=int(pr))
            except Exception:
                logger.exception("Failed to insert prediction for %s", eid)
        results.append({"employee_id": eid, "attrition_probability": float(p), "attrition_prediction": int(pr)})

    return {"count": len(results), "results": results}


@router.get("/attrition/{employee_id}", summary="Get last saved prediction or compute live for a single employee")
def attrition_for_employee(employee_id: str):
    ensure_supabase()
    # try last saved
    try:
        res = supabase.table("attrition_predictions").select("*").eq("employee_id", employee_id).order("created_at", desc=True).limit(1).execute()
    except Exception as e:
        logger.exception("Supabase query for existing prediction failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))

    data, error = _parse_supabase_response(res)
    if error:
        logger.error("Supabase returned error when checking existing predictions: %s", error)
    if data:
        # return saved record
        if isinstance(data, list):
            return data[0] if data else {}
        return data

    # compute live
    ensure_model()
    emp = fetch_single_employee_from_view(employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail="Employee not found in features view")

    df = pd.DataFrame([emp])
    X = df.drop(columns=["EmployeeID"]) if "EmployeeID" in df.columns else df

    try:
        p = float(MODEL.predict_proba(X)[:, 1][0])
        pr = int(p >= THRESHOLD)
        insert_prediction_record(employee_id=employee_id, prob=p, pred=pr)
        return {"employee_id": employee_id, "attrition_probability": p, "attrition_prediction": pr}
    except Exception as e:
        logger.exception("Error predicting for employee_id %s: %s", employee_id, e)
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/debug_supabase", summary="Debug: inspect raw supabase response shape")
def debug_supabase():
    """
    Returns repr and attribute inspection of a sample supabase response.
    Use this to see what attributes your installed supabase client exposes.
    """
    ensure_supabase()
    try:
        res = supabase.table("employee_attrition_features").select("*").limit(1).execute()
    except Exception as e:
        return {"error": f"execute() threw exception: {e}"}

    return {
        "repr": repr(res),
        "dir": sorted([a for a in dir(res) if not a.startswith("_")]),
        "data_attr": getattr(res, "data", None),
        "error_attr": getattr(res, "error", None),
        "status_code_attr": getattr(res, "status_code", None),
    }
