"""Every path the project needs, resolved from one place.

Keeping them here means a Spark job, an Airflow task and the Streamlit app all
point at the same directories. ``PROJECT_DIR`` overrides the root so the same
code works on a laptop and inside a container.
"""

import os
from pathlib import Path

# --- project root -----------------------------------------------------------
ROOT = Path(os.getenv("PROJECT_DIR", Path(__file__).resolve().parents[3]))

# --- source data ------------------------------------------------------------
DATA_DIR = ROOT / "data"
SOURCE_DIR = DATA_DIR / "source" / "Telecom_Churn" / "data" / "source"

PROFILES_CSV = SOURCE_DIR / "customer_profiles.csv"
ACTIVITY_GLOB = SOURCE_DIR / "activity_*.csv"

# --- pipeline layers --------------------------------------------------------
BRONZE_DIR = DATA_DIR / "bronze"  # CSV landing zone
SILVER_DIR = DATA_DIR / "silver"  # Parquet output of the batch transform

# --- model artifacts --------------------------------------------------------
ARTIFACTS_DIR = ROOT / "artifacts"
MODEL_PATH = ARTIFACTS_DIR / "churn_model.joblib"
METRICS_PATH = ARTIFACTS_DIR / "metrics.json"

# --- infrastructure ---------------------------------------------------------
INFRA_DIR = ROOT / "infra"
JDBC_JAR = INFRA_DIR / "jars" / "postgresql-42.7.4.jar"
