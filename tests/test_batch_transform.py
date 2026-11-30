"""Integration: needs Java and the Hadoop winutils binaries.

Skipped automatically when Spark cannot start, so the fast suite stays green.
"""

import pytest

pytestmark = pytest.mark.spark


def test_daily_aggregation(spark, tmp_path):
    from telecom_customer_churn.pipelines.batch.transform import transform

    profiles = tmp_path / "customer_profiles.csv"
    profiles.write_text(
        "customer_id,age,region,plan_type,contract_type,"
        "tenure_months,monthly_fee,autopay,churned\n"
        "1,30,Cairo,Plus,Monthly,12,250,1,0\n",
        encoding="utf-8",
    )

    activity = tmp_path / "activity_2026-11-09.csv"
    activity.write_text(
        "event_id,customer_id,activity_date,usage_minutes,data_gb,"
        "support_call,late_payment\n"
        "e1,1,2026-11-09,10.5,1.0,0,0\n"
        "e2,1,2026-11-09,20.5,2.0,1,0\n"
        "e3,1,2026-11-10,5.0,0.5,0,1\n",
        encoding="utf-8",
    )

    profiles_frame, daily_frame = transform(spark, [str(profiles), str(activity)])
    rows = {row.activity_date.isoformat(): row for row in daily_frame.collect()}

    assert profiles_frame.count() == 1
    assert len(rows) == 2

    first_day = rows["2026-11-09"]
    assert first_day.usage_minutes == pytest.approx(31.0)
    assert first_day.data_gb == pytest.approx(3.0)
    assert first_day.support_calls == 1
    assert first_day.event_count == 2

    assert rows["2026-11-10"].late_payments == 1
