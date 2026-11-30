"""Request validation at the API boundary."""

import pytest
from pydantic import ValidationError

from telecom_customer_churn.api.schema import Customer


def test_accepts_valid_payload(valid_customer):
    assert Customer(**valid_customer).region == "Cairo"


def test_rejects_unknown_region(valid_customer):
    with pytest.raises(ValidationError):
        Customer(**{**valid_customer, "region": "Atlantis"})


def test_rejects_out_of_range_age(valid_customer):
    with pytest.raises(ValidationError):
        Customer(**{**valid_customer, "age": 12})


def test_rejects_non_binary_autopay(valid_customer):
    with pytest.raises(ValidationError):
        Customer(**{**valid_customer, "autopay": 2})


def test_rejects_negative_usage(valid_customer):
    with pytest.raises(ValidationError):
        Customer(**{**valid_customer, "avg_daily_minutes": -5})
