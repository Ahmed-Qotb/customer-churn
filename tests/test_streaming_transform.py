"""Integration: needs Java. Parsing is tested without a Kafka broker."""

import json

import pytest

pytestmark = pytest.mark.spark


def test_valid_event_is_parsed(spark):
    from telecom_customer_churn.pipelines.streaming.transform import transform

    payload = json.dumps(
        {
            "event_id": "e1",
            "customer_id": 7,
            "activity_date": "2026-11-20",
            "usage_minutes": 12.5,
            "data_gb": 0.4,
            "support_call": 1,
            "late_payment": 0,
        }
    )
    raw = spark.createDataFrame([(payload,)], ["value"])

    row = transform(raw).collect()[0]

    assert row.event_id == "e1"
    assert row.customer_id == 7
    assert row.activity_date.isoformat() == "2026-11-20"
    assert row.support_call == 1


def test_invalid_events_are_dropped(spark):
    from telecom_customer_churn.pipelines.streaming.transform import transform

    bad_rows = [
        json.dumps({"event_id": None, "customer_id": 1}),
        json.dumps({"event_id": "e2", "customer_id": 0}),
        json.dumps({"event_id": "e3", "customer_id": 1, "usage_minutes": -1}),
        json.dumps({"event_id": "e4", "customer_id": 1, "activity_date": "not-a-date"}),
        "not json at all",
    ]
    raw = spark.createDataFrame([(value,) for value in bad_rows], ["value"])

    assert transform(raw).count() == 0
