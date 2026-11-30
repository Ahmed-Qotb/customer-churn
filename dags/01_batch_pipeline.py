"""DAG 1: daily generate -> Spark ETL -> dbt gold.

The date drives everything downstream: the generator writes that day's activity
file, Spark loads only that file, and dbt pins the snapshot to the same date.
"""

import json
import os
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from airflow.sdk import dag, get_current_context, task

ROOT = Path(os.getenv("PROJECT_DIR", "/opt/project"))
GENERATOR = ROOT / "data" / "source" / "Telecom_Churn"

DBT_ARGS = [
    "--project-dir",
    "dbt/telecom_churn",
    "--profiles-dir",
    "dbt/telecom_churn",
]


def _logical_date(context):
    """Airflow 3 dropped ``logical_date`` from the task context.

    It now lives on the DAG run, and ``run_after`` is the fallback for older
    objects.
    """
    dag_run = context["dag_run"]
    logical_date = getattr(dag_run, "logical_date", None)
    if logical_date is None:
        logical_date = dag_run.run_after
    return logical_date


@dag(
    dag_id="telecom_batch_pipeline",
    description="Daily source generation, Spark ETL into bronze, dbt gold build.",
    start_date=datetime(2026, 11, 9, tzinfo=UTC),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(seconds=20)},
    params={"run_date": ""},
    tags=["batch", "spark", "dbt"],
)
def batch_pipeline():

    @task
    def prepare_source() -> str:
        """Generate one day of activity for the interval being processed."""
        context = get_current_context()
        run_date = (
            context["params"]["run_date"] or _logical_date(context).date().isoformat()
        )
        # The generator resolves its output from its own PROJECT_DIR, which is
        # the bundled dataset folder, not the repository root.
        env = {**os.environ, "PROJECT_DIR": str(GENERATOR)}
        subprocess.run(
            [sys.executable, "-m", "scripts.generate_data", "--date", run_date],
            check=True,
            cwd=GENERATOR,
            env=env,
        )
        return run_date

    @task
    def spark_etl(run_date: str) -> str:
        """Load that single day into bronze through the batch pipeline."""
        subprocess.run(
            [
                "spark-submit",
                "--master",
                "local[2]",
                "--driver-memory",
                "2g",
                # The JDBC driver must be on the classpath before the JVM starts;
                # a SparkSession config is applied too late for spark-submit.
                "--jars",
                "infra/jars/postgresql-42.7.4.jar",
                "--driver-class-path",
                "infra/jars/postgresql-42.7.4.jar",
                "src/telecom_customer_churn/pipelines/batch/pipeline.py",
                "--date",
                run_date,
            ],
            check=True,
            cwd=ROOT,
        )
        return run_date

    @task
    def dbt_gold(run_date: str) -> None:
        """Rebuild silver views and the gold mart for the same snapshot."""
        subprocess.run(
            [
                "dbt",
                "run",
                *DBT_ARGS,
                "--vars",
                json.dumps({"snapshot_date": run_date}),
            ],
            check=True,
            cwd=ROOT,
        )
        subprocess.run(["dbt", "test", *DBT_ARGS], check=True, cwd=ROOT)

    dbt_gold(spark_etl(prepare_source()))


batch_pipeline()
