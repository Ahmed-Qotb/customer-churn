"""DAG 2: manual retraining.

Independent of the daily batch DAG: it reads whatever the gold table currently
holds. Scheduled `None` on purpose - training happens when a human asks for it.
"""

import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, task

ROOT = Path(os.getenv("PROJECT_DIR", "/opt/project"))


@dag(
    dag_id="telecom_ml_training_pipeline",
    description="Validate gold, then train, evaluate and save the churn model.",
    start_date=datetime(2026, 11, 9, tzinfo=UTC),
    schedule=None,
    catchup=False,
    default_args={"retries": 1, "retry_delay": timedelta(seconds=15)},
    tags=["ml", "training"],
)
def ml_training_pipeline():

    @task
    def check_gold() -> None:
        """Refuse to train on an empty, single-class or null-ridden table."""
        subprocess.run(
            [sys.executable, "-m", "telecom_customer_churn.ml.check_gold"],
            check=True,
            cwd=ROOT,
        )

    @task
    def train_and_save() -> None:
        """Fit the pipeline, write the artifact and the metrics file."""
        subprocess.run(
            [sys.executable, "-m", "telecom_customer_churn.ml.train"],
            check=True,
            cwd=ROOT,
        )

    check_gold() >> train_and_save()


ml_training_pipeline()
