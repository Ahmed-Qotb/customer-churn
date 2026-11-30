"""Integration: needs the Postgres container running.

Uses a throwaway snapshot date so the real predictions are never touched.
"""

from datetime import date

import pytest

from telecom_customer_churn.core.database import run_query
from telecom_customer_churn.repositories import insights
from telecom_customer_churn.repositories.scoring import save_all

pytestmark = pytest.mark.integration

TEST_SNAPSHOT = date(1999, 1, 1)


@pytest.fixture(autouse=True)
def require_database():
    try:
        run_query("select 1")
    except Exception as error:  # noqa: BLE001
        pytest.skip(f"Postgres not reachable: {error}")
    yield
    run_query(
        "delete from ml.churn_predictions where snapshot_date = %s", (TEST_SNAPSHOT,)
    )


def _row(probability: float = 0.42, level: str = "High") -> dict:
    return {
        "customer_id": 1,
        "snapshot_date": TEST_SNAPSHOT,
        "churn_probability": probability,
        "risk_level": level,
        "model_version": "test",
    }


def test_save_then_read_back():
    assert save_all([_row()]) == 1

    stored = run_query(
        """
        select churn_probability, risk_level, source
        from ml.churn_predictions
        where snapshot_date = %s
        """,
        (TEST_SNAPSHOT,),
    )
    assert stored[0]["churn_probability"] == pytest.approx(0.42)
    assert stored[0]["risk_level"] == "High"
    assert stored[0]["source"] == "batch"


def test_rerun_updates_instead_of_duplicating():
    save_all([_row()])
    save_all([_row(probability=0.91)])

    stored = run_query(
        "select count(*) as rows from ml.churn_predictions where snapshot_date = %s",
        (TEST_SNAPSHOT,),
    )
    assert stored[0]["rows"] == 1


def test_empty_batch_writes_nothing():
    assert save_all([]) == 0


def test_current_reads_ignore_historical_snapshot():
    save_all([_row()])

    risk = insights.get_customer_risk(1)
    assert risk is None or risk["snapshot_date"] != TEST_SNAPSHOT
