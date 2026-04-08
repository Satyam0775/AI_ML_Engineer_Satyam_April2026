"""
config/settings.py
Central configuration and thresholds for the war room system.
"""

import os
from pathlib import Path

# ── Project root ─────────────────────────────────────────
ROOT_DIR = Path(__file__).resolve().parent.parent

# ── Data paths ───────────────────────────────────────────
DATA_DIR = ROOT_DIR / "data"
METRICS_CSV = DATA_DIR / "metrics.csv"
FEEDBACK_JSON = DATA_DIR / "feedback.json"
RELEASE_NOTES = DATA_DIR / "release_notes.txt"

# ── Output paths ─────────────────────────────────────────
OUTPUT_DIR = ROOT_DIR / "outputs"
FINAL_OUTPUT_FILE = OUTPUT_DIR / "final_output.json"

# ── Log paths ────────────────────────────────────────────
LOG_DIR = ROOT_DIR / "logs"
LOG_FILE = LOG_DIR / "run_logs.txt"

# ── Optional API keys ────────────────────────────────────
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# ── PM thresholds ────────────────────────────────────────
PM_THRESHOLDS = {
    "signup_conversion_min": 0.28,
    "d1_retention_min": 0.58,
    "d7_retention_min": 0.25,
    "feature_adoption_min": 0.40,
    "payment_success_min": 0.97,
    "churn_max": 0.025,
}

# ── Anomaly thresholds ───────────────────────────────────
ANOMALY_THRESHOLDS = {
    "crash_rate_critical": 0.02,
    "api_latency_critical_ms": 500,
    "support_ticket_spike": 1.5,
    "zscore_threshold": 2.0,
}

# ── Risk weights (🔥 MUST MATCH risk_agent.py) ───────────
RISK_WEIGHTS = {
    "crash_rate": 0.30,
    "payment_failure": 0.25,
    "api_latency": 0.20,   # ✅ IMPORTANT (fixes your previous error)
    "user_sentiment": 0.15,
    "churn_trend": 0.10,
}

# ── Decision thresholds ─────────────────────────────────
DECISION_THRESHOLDS = {
    "proceed_min_score": 0.65,
    "pause_min_score": 0.40,
}