"""The feature contract must never drift toward the label or the keys."""

from telecom_customer_churn.core.constants import CATEGORICAL, FEATURES, NUMERIC

LEAKY = {"churned", "customer_id", "snapshot_date"}


def test_features_is_categorical_plus_numeric():
    assert FEATURES == [*CATEGORICAL, *NUMERIC]


def test_no_leakage_columns_in_features():
    assert not LEAKY & set(FEATURES)


def test_no_duplicate_features():
    assert len(FEATURES) == len(set(FEATURES))


def test_scoring_thresholds_are_ordered():
    from telecom_customer_churn.core.constants import (
        HIGH_RISK,
        MEDIUM_RISK,
        POSITIVE_THRESHOLD,
    )

    assert 0 < MEDIUM_RISK < POSITIVE_THRESHOLD <= HIGH_RISK < 1
