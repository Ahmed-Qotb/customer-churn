"""The scoring cycle: queue -> features -> model -> queue cleared."""

import pytest

from telecom_customer_churn.services import scoring


@pytest.fixture
def profile() -> dict:
    return {
        "customer_id": 1,
        "snapshot_date": "2026-11-20",
        "region": "Cairo",
        "plan_type": "Plus",
        "contract_type": "Monthly",
        "age": 30,
        "tenure_months": 12,
        "monthly_fee": 250.0,
        "autopay": 1,
        "avg_daily_minutes": 50.0,
        "avg_daily_data_gb": 1.5,
        "support_calls": 1,
        "late_payments": 0,
        "days_since_last_activity": 5,
        "active_days": 10,
        "total_minutes": 500.0,
        "total_data_gb": 15.0,
        "churned": 0,
    }


def test_empty_queue_does_nothing(monkeypatch):
    monkeypatch.setattr(scoring.live, "pending_customers", lambda limit: [])
    assert scoring.score_pending() == 0


def test_scores_pending_customers_and_clears_them(monkeypatch, profile):
    monkeypatch.setattr(scoring.live, "pending_customers", lambda limit: [1])
    monkeypatch.setattr(scoring.customers, "features_for", lambda ids: {1: profile})
    monkeypatch.setattr(scoring.live, "totals", lambda ids: {1: {"live_minutes": 25.0}})
    monkeypatch.setattr(
        scoring,
        "predict",
        lambda records: [
            {"prediction": 1, "churn_probability": 0.4, "risk_level": "High"}
        ],
    )
    monkeypatch.setattr(scoring, "model_info", lambda: {"model_version": "test"})

    saved = {}
    monkeypatch.setattr(
        scoring,
        "save_all",
        lambda rows, source="batch": saved.update(rows=rows, source=source)
        or len(rows),
    )

    cleared = {}
    monkeypatch.setattr(
        scoring.live, "mark_scored", lambda ids: cleared.update(ids=ids)
    )

    assert scoring.score_pending() == 1
    assert saved["source"] == "live"
    assert saved["rows"][0]["customer_id"] == 1
    assert cleared["ids"] == [1]


def test_unknown_customers_do_not_stall_the_queue(monkeypatch):
    monkeypatch.setattr(scoring.live, "pending_customers", lambda limit: [7])
    monkeypatch.setattr(scoring.customers, "features_for", lambda ids: {})
    monkeypatch.setattr(scoring.live, "totals", lambda ids: {})

    cleared = {}
    monkeypatch.setattr(
        scoring.live, "mark_scored", lambda ids: cleared.update(ids=ids)
    )

    assert scoring.score_pending() == 0
    assert cleared["ids"] == [7]
