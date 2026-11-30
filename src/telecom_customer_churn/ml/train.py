"""Train the churn model and persist it with its metrics.

The saved artifact is one sklearn Pipeline: the encoder and the forest travel
together, so scoring code never has to reproduce the preprocessing.
"""

import json
from datetime import UTC, datetime

import joblib
import pandas as pd
import sklearn
from dotenv import load_dotenv
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from telecom_customer_churn.core.config import METRICS_PATH, MODEL_PATH, ROOT
from telecom_customer_churn.core.constants import (
    CATEGORICAL,
    FEATURES,
    POSITIVE_THRESHOLD,
)
from telecom_customer_churn.ml.check_gold import check_gold
from telecom_customer_churn.ml.load_gold import load_gold

TEST_SIZE = 0.2
RANDOM_STATE = 42

# --- model ------------------------------------------------------------------


def make_model() -> Pipeline:
    """Categoricals get one-hot encoded; numerics pass through untouched.

    The forest does not need scaling, which is why there is no StandardScaler.
    Unknown categories at scoring time become all-zero columns instead of an
    error, so a new region will not crash the pipeline.
    """
    preprocessing = ColumnTransformer(
        [("category", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL)],
        remainder="passthrough",
    )
    return Pipeline(
        [
            ("preprocessing", preprocessing),
            (
                "classifier",
                RandomForestClassifier(
                    n_estimators=50,
                    max_depth=12,
                    min_samples_leaf=10,
                    random_state=RANDOM_STATE,
                    n_jobs=-1,
                ),
            ),
        ]
    )


# --- training ---------------------------------------------------------------


def train(frame: pd.DataFrame) -> tuple[Pipeline, dict]:
    """Fit on a stratified holdout and report the four headline metrics."""
    features = frame[FEATURES].copy()
    target = frame["churned"]

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        target,
        test_size=TEST_SIZE,
        random_state=RANDOM_STATE,
        stratify=target,
    )

    model = make_model()
    model.fit(x_train, y_train)

    # model.predict() would apply sklearn's default 0.5 cut-off. This dataset
    # never reaches it, so the decision rule is applied explicitly.
    probabilities = model.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= POSITIVE_THRESHOLD).astype(int)

    metrics = {
        "accuracy": round(accuracy_score(y_test, predictions), 4),
        "precision": round(precision_score(y_test, predictions, zero_division=0), 4),
        "recall": round(recall_score(y_test, predictions, zero_division=0), 4),
        "f1": round(f1_score(y_test, predictions, zero_division=0), 4),
    }
    return model, metrics


# --- explainability ---------------------------------------------------------


def top_importances(model: Pipeline, limit: int = 10) -> dict[str, float]:
    """Name the strongest splits, with the one-hot prefixes stripped.

    Importances belong to encoded columns, so a category such as region shows up
    once per value rather than once per column.
    """
    names = model.named_steps["preprocessing"].get_feature_names_out()
    values = model.named_steps["classifier"].feature_importances_
    ranked = sorted(zip(names, values), key=lambda pair: pair[1], reverse=True)
    return {
        str(name).split("__")[-1]: round(float(value), 4)
        for name, value in ranked[:limit]
    }


# --- entry point ------------------------------------------------------------


def main() -> None:
    load_dotenv(ROOT / ".env")
    frame = load_gold()
    summary = check_gold(frame)
    model, metrics = train(frame)

    version = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    # Write then rename: a crash mid-dump cannot leave a corrupt model behind.
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary = MODEL_PATH.with_suffix(".tmp")
    joblib.dump(model, temporary)
    temporary.replace(MODEL_PATH)

    METRICS_PATH.write_text(
        json.dumps(
            {
                "model": "RandomForestClassifier",
                "model_version": version,
                "trained_at": datetime.now(UTC).isoformat(),
                "sklearn_version": sklearn.__version__,
                "training_rows": summary["rows"],
                "snapshot_date": summary["snapshot_date"],
                "churn_rate": summary["churn_rate"],
                "decision_threshold": POSITIVE_THRESHOLD,
                "features": FEATURES,
                "metrics": metrics,
                "top_importances": top_importances(model),
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"model   : {MODEL_PATH}")
    print(f"metrics : {METRICS_PATH}")
    print(f"version : {version}")
    for name, value in metrics.items():
        print(f"  {name:<10} {value:.4f}")


if __name__ == "__main__":
    main()
