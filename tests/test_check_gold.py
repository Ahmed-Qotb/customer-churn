"""Gold readiness checks."""

import pandas as pd
import pytest

from telecom_customer_churn.ml.check_gold import check_gold


def test_valid_frame_passes(make_gold):
    summary = check_gold(make_gold())
    assert summary["rows"] == 1200
    assert summary["snapshot_date"] == "2026-11-20"


def test_too_few_rows(make_gold):
    with pytest.raises(ValueError, match="at least"):
        check_gold(make_gold(rows=50))


def test_duplicate_customers(make_gold):
    frame = make_gold()
    frame.loc[1, "customer_id"] = frame.loc[0, "customer_id"]
    with pytest.raises(ValueError, match="unique"):
        check_gold(frame)


def test_single_class(make_gold):
    frame = make_gold()
    frame["churned"] = 0
    with pytest.raises(ValueError, match="0 and 1"):
        check_gold(frame)


def test_null_feature(make_gold):
    frame = make_gold()
    frame.loc[0, "age"] = None
    with pytest.raises(ValueError, match="null feature"):
        check_gold(frame)


def test_multiple_snapshots(make_gold):
    frame = make_gold()
    frame.loc[0, "snapshot_date"] = pd.Timestamp("2026-11-21")
    with pytest.raises(ValueError, match="snapshot"):
        check_gold(frame)


def test_missing_column(make_gold):
    frame = make_gold().drop(columns=["tenure_months"])
    with pytest.raises(ValueError, match="missing columns"):
        check_gold(frame)
