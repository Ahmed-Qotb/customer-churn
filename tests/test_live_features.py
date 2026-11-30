"""Folding live activity into a customer's stored gold features."""

from telecom_customer_churn.core.constants import CATEGORICAL, NUMERIC
from telecom_customer_churn.ml.live_features import build_live_features


def _profile(**overrides) -> dict:
    base = {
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
    base.update(overrides)
    return base


def test_without_live_activity_the_totals_are_unchanged():
    row = build_live_features(_profile())

    assert row["total_minutes"] == 500.0
    assert row["active_days"] == 10
    assert row["days_since_last_activity"] == 5


def test_live_activity_is_added_on_top():
    row = build_live_features(
        _profile(),
        {
            "live_minutes": 100.0,
            "live_data": 3.0,
            "live_support": 2,
            "live_late": 1,
            "live_days": 2,
        },
    )

    assert row["total_minutes"] == 600.0
    assert row["active_days"] == 12
    assert row["avg_daily_minutes"] == 50.0
    assert row["total_data_gb"] == 18.0
    assert row["support_calls"] == 3
    assert row["late_payments"] == 1


def test_an_event_resets_days_since_activity():
    row = build_live_features(_profile(), {"live_minutes": 10.0})
    assert row["days_since_last_activity"] == 0


def test_types_match_the_model_contract():
    row = build_live_features(_profile(), {"live_minutes": 10.0})

    assert all(isinstance(row[name], float) for name in NUMERIC)
    assert all(isinstance(row[name], str) for name in CATEGORICAL)
