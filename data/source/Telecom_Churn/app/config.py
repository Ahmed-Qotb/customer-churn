"""Small shared config: file paths, SQL connection, model feature names."""

import os
from pathlib import Path

ROOT = Path(os.getenv("PROJECT_DIR", Path(__file__).resolve().parents[1]))
MODEL_PATH = ROOT / "artifacts" / "churn_model.joblib"
METRICS_PATH = ROOT / "artifacts" / "metrics.json"

CATEGORICAL = ["region", "plan_type", "contract_type"]
NUMERIC = [
    "age",
    "tenure_months",
    "monthly_fee",
    "autopay",
    "avg_daily_minutes",
    "avg_daily_data_gb",
    "support_calls_30d",
    "late_payments_30d",
    "days_since_last_activity",
]
FEATURES = CATEGORICAL + NUMERIC


def connect_db():
    import psycopg2

    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname=os.getenv("POSTGRES_DB", "telco"),
        user=os.getenv("POSTGRES_USER", "demo"),
        password=os.getenv("POSTGRES_PASSWORD", "demo"),
    )
