import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./trustchain.db")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
USE_LLM_EXTRACTOR = os.getenv("USE_LLM_EXTRACTOR", "false").lower() in {"1", "true", "yes"}
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

CONFLICT_PENALTY_LAMBDA_DEFAULT = 0.22
CALIBRATION_PENALTY_DEFAULT = 0.0
NUMERIC_CONFLICT_THRESHOLD = 0.15
ESCALATE_CONFLICT_SEVERITY = 0.35
APPROVE_CONFIDENCE_FLOOR = 0.72
HIGH_TRUST_WEIGHT = 0.80
LOAN_TO_REVENUE_SOFT = 0.35
LOAN_TO_REVENUE_HARD = 0.50

BASE_MANDATORY_ATTRIBUTES = [
    "annual_revenue_lakhs",
    "debt_to_equity",
    "business_vintage_years",
    "credit_bureau_score",
    "gst_compliance_active",
    "active_litigation",
]

ATTRIBUTE_LABELS = {
    "annual_revenue_lakhs": "Annual Revenue",
    "debt_to_equity": "Debt-to-Equity Ratio",
    "business_vintage_years": "Business Vintage",
    "credit_bureau_score": "Credit Bureau Score",
    "gst_compliance_active": "GST Compliance",
    "active_litigation": "Active Litigation",
    "cash_runway_months": "Cash Runway",
}

SOURCE_PRIORS = {
    "BANK_STATEMENT_API": {"display_name": "Bank Statement API", "alpha": 18.0, "beta": 2.0, "reliability": 0.900},
    "GST_FILING_PORTAL": {"display_name": "GST Filing Portal", "alpha": 17.0, "beta": 2.0, "reliability": 0.895},
    "CREDIT_BUREAU": {"display_name": "Credit Bureau", "alpha": 16.0, "beta": 2.0, "reliability": 0.889},
    "COURT_REGISTRY": {"display_name": "Court Registry", "alpha": 15.0, "beta": 2.0, "reliability": 0.882},
    "SELF_DECLARATION": {"display_name": "Self Declaration", "alpha": 6.0, "beta": 4.0, "reliability": 0.600},
    "BROKER_SUMMARY": {"display_name": "Broker Summary", "alpha": 7.0, "beta": 3.0, "reliability": 0.700},
}

VALID_SOURCE_TYPES = list(SOURCE_PRIORS.keys())
CANONICAL_ATTRIBUTES = list(ATTRIBUTE_LABELS.keys())
