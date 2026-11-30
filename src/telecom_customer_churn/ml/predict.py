"""Score customers with the trained model.

One function is shared by everything that needs a prediction - the API, the
dashboard and any batch job - so the risk bands are defined in exactly one place.
"""

import json
from functools import lru_cache

import joblib
import pandas as pd

from telecom_customer_churn.core.config import METRICS_PATH, MODEL_PATH
from telecom_customer_churn.core.constants import (
    FEATURES,
    HIGH_RISK,
    MEDIUM_RISK,
    NUMERIC,
    POSITIVE_THRESHOLD,
)

# --- model loading ----------------------------------------------------------


@lru_cache(maxsize=2)
def _load_model(modified_ns: int) -> object:
    """Cache on the file timestamp, so a retrain is picked up without a restart."""
    return joblib.load(MODEL_PATH)


def _model():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"No trained model at {MODEL_PATH} - run the training step first."
        )
    return _load_model(MODEL_PATH.stat().st_mtime_ns)


# --- scoring ----------------------------------------------------------------


def risk_level(probability: float) -> str:
    if probability >= HIGH_RISK:
        return "High"
    if probability >= MEDIUM_RISK:
        return "Medium"
    return "Low"


def predict(records) -> list[dict]:
    """Score one or many customers.

    ``records`` can be a list of dicts or a DataFrame; it only has to carry the
    feature columns in any order.
    """
    model = _model()
    frame = pd.DataFrame(records)

    missing = [column for column in FEATURES if column not in frame.columns]
    if missing:
        raise ValueError(f"missing features: {', '.join(missing)}")

    frame = frame[FEATURES].copy()
    for column in NUMERIC:
        frame[column] = frame[column].astype(float)

    probabilities = model.predict_proba(frame)[:, 1]

    results = []
    for probability in probabilities:
        value = float(probability)
        results.append(
            {
                "prediction": int(value >= POSITIVE_THRESHOLD),
                "churn_probability": round(value, 4),
                "risk_level": risk_level(value),
            }
        )
    return results


def model_info() -> dict:
    """Metadata written by the training run."""
    if not METRICS_PATH.exists():
        raise FileNotFoundError(f"No metrics at {METRICS_PATH}")
    return json.loads(METRICS_PATH.read_text(encoding="utf-8"))
