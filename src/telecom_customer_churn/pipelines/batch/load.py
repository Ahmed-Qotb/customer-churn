"""Persist the transformed frames to Parquet and Postgres."""

import os

from pyspark.sql import DataFrame

from telecom_customer_churn.core.config import SILVER_DIR
from telecom_customer_churn.core.database import transaction

PROFILES_STAGE = "bronze.customer_profiles_stage"
ACTIVITY_STAGE = "bronze.daily_activity_stage"

# --- stage tables -----------------------------------------------------------


def jdbc_save(df: DataFrame, table: str) -> None:
    """Replace a stage table with the current frame.

    ``coalesce`` keeps the writer from opening a JDBC connection per partition.
    """
    url = (
        f"jdbc:postgresql://{os.getenv('POSTGRES_HOST', 'localhost')}:"
        f"{os.getenv('POSTGRES_PORT', '5432')}/{os.getenv('POSTGRES_DB', 'churn')}"
    )
    (
        df.coalesce(4)
        .write.format("jdbc")
        .option("url", url)
        .option("dbtable", table)
        .option("user", os.getenv("POSTGRES_USER", "churn"))
        .option("password", os.getenv("POSTGRES_PASSWORD", ""))
        .option("driver", "org.postgresql.Driver")
        .option("batchsize", "10000")
        .mode("overwrite")
        .save()
    )


# --- merge ------------------------------------------------------------------


def merge_staging_tables() -> None:
    """Move staged rows into bronze, updating matches instead of duplicating.

    The conflict targets mirror the primary keys in ``infra/init.sql``, which is
    what lets a daily run, a retry and a full reload share one code path.
    """
    with transaction() as cursor:
        cursor.execute("""
            INSERT INTO bronze.customer_profiles (
              customer_id, age, region, plan_type, contract_type,
              tenure_months, monthly_fee, autopay, churned
            )
            SELECT customer_id, age, region, plan_type, contract_type,
                   tenure_months, monthly_fee, autopay, churned
            FROM bronze.customer_profiles_stage
            ON CONFLICT (customer_id) DO UPDATE SET
              age = EXCLUDED.age,
              region = EXCLUDED.region,
              plan_type = EXCLUDED.plan_type,
              contract_type = EXCLUDED.contract_type,
              tenure_months = EXCLUDED.tenure_months,
              monthly_fee = EXCLUDED.monthly_fee,
              autopay = EXCLUDED.autopay,
              churned = EXCLUDED.churned
            """)
        cursor.execute("""
            INSERT INTO bronze.daily_activity (
              customer_id, activity_date, usage_minutes, data_gb,
              support_calls, late_payments, event_count
            )
            SELECT customer_id, activity_date, usage_minutes, data_gb,
                   support_calls, late_payments, event_count
            FROM bronze.daily_activity_stage
            ON CONFLICT (customer_id, activity_date) DO UPDATE SET
              usage_minutes = EXCLUDED.usage_minutes,
              data_gb = EXCLUDED.data_gb,
              support_calls = EXCLUDED.support_calls,
              late_payments = EXCLUDED.late_payments,
              event_count = EXCLUDED.event_count
            """)


# --- entry point ------------------------------------------------------------


def load(profiles: DataFrame, daily: DataFrame, run_date: str | None = None) -> None:
    key = run_date or "all"

    # A replayed day rewrites its own partition; nothing accumulates on disk.
    profiles.write.mode("overwrite").parquet(str(SILVER_DIR / "customer_profiles"))
    daily.write.mode("overwrite").parquet(str(SILVER_DIR / f"activity_{key}"))

    jdbc_save(profiles, PROFILES_STAGE)
    jdbc_save(daily, ACTIVITY_STAGE)
    merge_staging_tables()

    print(f"bronze ready: {daily.count():,} daily customer aggregates")
