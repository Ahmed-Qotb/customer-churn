"""Shared pytest setup: project paths and reusable fixtures."""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# On this machine Spark picks a VirtualBox adapter as the driver address, and
# Python workers then time out connecting back. Loopback is the safe choice.
os.environ.setdefault("SPARK_LOCAL_IP", "127.0.0.1")
os.environ.setdefault("PYSPARK_PYTHON", sys.executable)


@pytest.fixture
def valid_customer() -> dict:
    """A payload that satisfies every field of the Customer schema."""
    return {
        "region": "Cairo",
        "plan_type": "Plus",
        "contract_type": "Monthly",
        "age": 35,
        "tenure_months": 12,
        "monthly_fee": 250.0,
        "autopay": 1,
        "avg_daily_minutes": 55.0,
        "avg_daily_data_gb": 1.5,
        "support_calls": 1,
        "late_payments": 0,
        "days_since_last_activity": 2,
        "active_days": 7,
        "total_minutes": 400.0,
        "total_data_gb": 10.0,
    }


@pytest.fixture
def make_gold():
    """Factory for a synthetic gold frame that passes check_gold."""

    def _make(rows: int = 1200, **overrides) -> pd.DataFrame:
        rng = np.random.default_rng(0)
        data = {
            "customer_id": np.arange(1, rows + 1),
            "snapshot_date": pd.Timestamp("2026-11-20"),
            "region": rng.choice(["Cairo", "Alex", "Delta", "UpperEgypt"], rows),
            "plan_type": rng.choice(["Basic", "Plus", "Premium"], rows),
            "contract_type": rng.choice(["Monthly", "Annual"], rows),
            "age": rng.integers(18, 76, rows),
            "tenure_months": rng.integers(1, 73, rows),
            "monthly_fee": rng.uniform(130, 490, rows),
            "autopay": rng.integers(0, 2, rows),
            "avg_daily_minutes": rng.uniform(10, 120, rows),
            "avg_daily_data_gb": rng.uniform(0.1, 4.0, rows),
            "support_calls": rng.integers(0, 5, rows),
            "late_payments": rng.integers(0, 3, rows),
            "days_since_last_activity": rng.integers(0, 30, rows),
            "active_days": rng.integers(1, 13, rows),
            "total_minutes": rng.uniform(100, 1500, rows),
            "total_data_gb": rng.uniform(1, 50, rows),
            "churned": rng.integers(0, 2, rows),
        }
        data.update(overrides)
        return pd.DataFrame(data)

    return _make


@pytest.fixture(scope="session")
def spark():
    """One local Spark session for the whole run.

    Session scope matters: Spark cannot reliably restart its JVM gateway after a
    stop, so a per-module fixture breaks the second module that needs it.
    """
    try:
        from pyspark.sql import SparkSession

        session = (
            SparkSession.builder.master("local[1]")
            .appName("telecom-churn-tests")
            .config("spark.driver.host", "127.0.0.1")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "1")
            .getOrCreate()
        )
    except Exception as error:  # noqa: BLE001
        pytest.skip(f"Spark unavailable: {error}")

    yield session
    session.stop()
