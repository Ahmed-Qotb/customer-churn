"""Entry point for the batch job: extract, transform, load.

``--all`` performs the initial load; ``--date YYYY-MM-DD`` reprocesses a single
day and is what the scheduler will call once Airflow is wired up.
"""

import argparse
import os

from dotenv import load_dotenv
from pyspark.sql import SparkSession

from telecom_customer_churn.core.config import JDBC_JAR, ROOT
from telecom_customer_churn.pipelines.batch.extract import extract
from telecom_customer_churn.pipelines.batch.load import load
from telecom_customer_churn.pipelines.batch.transform import transform

# --- spark session ----------------------------------------------------------


def create_spark() -> SparkSession:
    return (
        SparkSession.builder.appName("telecom-churn-batch")
        .master(os.getenv("SPARK_MASTER", "local[*]"))
        # Driver classpath is enough in local mode, where executors share the
        # JVM. Registering the jar via spark.jars instead makes Spark copy it to
        # a temp folder that Windows then refuses to delete on shutdown.
        .config("spark.driver.extraClassPath", str(JDBC_JAR))
        .config("spark.ui.showConsoleProgress", "false")
        .getOrCreate()
    )


# --- run --------------------------------------------------------------------


def run(run_date: str | None = None) -> None:
    bronze_paths = extract(run_date)
    spark = create_spark()
    spark.sparkContext.setLogLevel("WARN")
    try:
        profiles, daily = transform(spark, bronze_paths)
        load(profiles, daily, run_date)
    finally:
        spark.stop()


# --- cli --------------------------------------------------------------------


def main() -> None:
    load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser()
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--date", help="YYYY-MM-DD for a single data interval")
    selection.add_argument("--all", action="store_true", help="Bootstrap all CSV dates")
    args = parser.parse_args()

    run(args.date if not args.all else None)


if __name__ == "__main__":
    main()
