from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import joblib
import pandas as pd
import os

app = FastAPI(title="HRMS Attrition Prediction API")

# ----------------------------
# Load trained model once
# ----------------------------
MODEL_PATH = os.path.join("models", "attrition.joblib")

try:
    saved = joblib.load(MODEL_PATH)
    model = saved["model"]
    threshold = saved["threshold"]
    print(f"✅ Model loaded successfully with threshold={threshold}")
except Exception as e:
    print(f"❌ Failed to load model: {e}")
    model, threshold = None, 0.5

# ----------------------------
# Pydantic schema for request body
# ----------------------------
class EmployeeInput(BaseModel):
    Age: int
    Gender: str
    MaritalStatus: str
    Department: str
    JobRole: str
    YearsAtCompany: int
    YearsSinceLastPromotion: int
    MonthlyIncome: float
    WorkLifeBalance: int
    JobSatisfaction: int
    PerformanceRating: int
    CommuteDistance: float
    NumberOfCompaniesWorked: int


# ----------------------------
# Routes
# ----------------------------
@app.get("/")
def root():
    return {"message": "HRMS Attrition Prediction API is running 🚀"}


@app.post("/predict_attrition/")
def predict_attrition(employee: EmployeeInput):
    """Predict attrition probability for a given employee."""
    if model is None:
        raise HTTPException(status_code=503, detail="Model not loaded on server.")

    try:
        # Convert input to DataFrame
        df = pd.DataFrame([employee.dict()])

        # Make prediction
        proba = model.predict_proba(df)[:, 1][0]
        pred = int(proba >= threshold)

        return {
            "attrition_probability": round(float(proba), 4),
            "attrition_prediction": pred,
            "threshold": threshold
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")
