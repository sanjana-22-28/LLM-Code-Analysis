"""
Central Configuration for LLM Code Analysis System
"""
import os
from dotenv import load_dotenv

load_dotenv()

# ── API Configuration ──────────────────────────────────────────────────────
GEMINI_API_KEY = os.getenv("GOOGLE_GEMINI_API_KEY", "")
GEMINI_MODEL   = "gemini-1.5-flash"

# ── Flask ──────────────────────────────────────────────────────────────────
FLASK_SECRET   = os.getenv("FLASK_SECRET_KEY", "dev-secret")
FLASK_DEBUG    = os.getenv("FLASK_DEBUG", "True") == "True"
FLASK_HOST     = os.getenv("FLASK_HOST", "127.0.0.1")
FLASK_PORT     = int(os.getenv("FLASK_PORT", 5000))

# ── Analysis Thresholds ────────────────────────────────────────────────────
MAX_FILE_SIZE_KB         = int(os.getenv("MAX_FILE_SIZE_KB", 500))
COMPLEXITY_THRESHOLD     = 10    # McCabe cyclomatic complexity → HIGH
FUNCTION_LENGTH_THRESHOLD = 50   # lines → long method smell
CLASS_LENGTH_THRESHOLD   = 300   # lines → large class smell
NESTING_DEPTH_THRESHOLD  = 4     # indent levels → deep nesting smell
MAX_PARAMS_THRESHOLD     = 6     # parameters → too many params smell

# ── Defect Prediction ──────────────────────────────────────────────────────
MODEL_PATH           = os.path.join(os.path.dirname(__file__), "models", "defect_model.pkl")
SCALER_PATH          = os.path.join(os.path.dirname(__file__), "models", "scaler.pkl")
RISK_THRESHOLDS      = {"LOW": 0.3, "MEDIUM": 0.55, "HIGH": 0.75}  # probabilities

# ── Severity Labels ────────────────────────────────────────────────────────
SEVERITY_ERROR   = "ERROR"
SEVERITY_WARNING = "WARNING"
SEVERITY_INFO    = "INFO"

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
REPORTS_DIR   = os.path.join(BASE_DIR, "reports")
UPLOADS_DIR   = os.path.join(BASE_DIR, "uploads")
MODELS_DIR    = os.path.join(BASE_DIR, "models")
STATIC_DIR    = os.path.join(BASE_DIR, "static")

for _d in [REPORTS_DIR, UPLOADS_DIR, MODELS_DIR]:
    os.makedirs(_d, exist_ok=True)
