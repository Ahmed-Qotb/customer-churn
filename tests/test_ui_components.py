"""Pure presentation helpers behind the dashboard."""

import pytest

from telecom_customer_churn.core.constants import FEATURES
from ui.components import (
    as_percentage,
    build_customer_payload,
    counts_from_summary,
    ordered_counts,
    risk_badge,
)


def test_badge_mentions_the_level():
    assert "High" in risk_badge("High")


def test_unknown_level_still_renders():
    assert "Unknown" in risk_badge("Unknown")


def test_percentage_format():
    assert as_percentage(0.1712) == "17.1%"


def test_counts_lookup():
    summary = {"risk_counts": [{"risk_level": "High", "customers": 3}]}
    assert counts_from_summary(summary)["High"] == 3


def test_ordered_counts_fills_missing_bands():
    summary = {"risk_counts": [{"risk_level": "High", "customers": 3}]}
    assert ordered_counts(summary) == [("Low", 0), ("Medium", 0), ("High", 3)]


def test_payload_follows_contract_order(valid_customer):
    shuffled = dict(reversed(list(valid_customer.items())))
    assert list(build_customer_payload(shuffled)) == FEATURES


def test_payload_drops_unknown_fields(valid_customer):
    payload = build_customer_payload({**valid_customer, "unexpected": 1})
    assert "unexpected" not in payload


def test_payload_rejects_missing_feature(valid_customer):
    incomplete = {k: v for k, v in valid_customer.items() if k != "age"}
    with pytest.raises(ValueError, match="age"):
        build_customer_payload(incomplete)
