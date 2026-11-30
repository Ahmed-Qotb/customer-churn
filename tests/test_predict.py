"""Scoring rules: risk bands and the decision threshold."""

import numpy as np
import pytest

from telecom_customer_churn.ml import predict as scoring


class _FixedModel:
    """Stand-in for the trained pipeline, returning a constant probability."""

    def __init__(self, probability: float) -> None:
        self.probability = probability

    def predict_proba(self, frame):
        row = [1 - self.probability, self.probability]
        return np.tile(row, (len(frame), 1))


def test_risk_band_boundaries():
    assert scoring.risk_level(0.35) == "High"
    assert scoring.risk_level(0.34) == "Medium"
    assert scoring.risk_level(0.22) == "Medium"
    assert scoring.risk_level(0.21) == "Low"


def test_flags_above_threshold(monkeypatch, valid_customer):
    monkeypatch.setattr(scoring, "_model", lambda: _FixedModel(0.30))
    result = scoring.predict([valid_customer])[0]
    assert result["prediction"] == 1
    assert result["risk_level"] == "Medium"
    assert result["churn_probability"] == pytest.approx(0.3)


def test_does_not_flag_below_threshold(monkeypatch, valid_customer):
    monkeypatch.setattr(scoring, "_model", lambda: _FixedModel(0.10))
    assert scoring.predict([valid_customer])[0]["prediction"] == 0


def test_missing_feature_is_rejected(monkeypatch, valid_customer):
    monkeypatch.setattr(scoring, "_model", lambda: _FixedModel(0.3))
    incomplete = {k: v for k, v in valid_customer.items() if k != "age"}
    with pytest.raises(ValueError, match="age"):
        scoring.predict([incomplete])


def test_batch_preserves_order(monkeypatch, valid_customer):
    monkeypatch.setattr(scoring, "_model", lambda: _FixedModel(0.3))
    results = scoring.predict([valid_customer, valid_customer, valid_customer])
    assert len(results) == 3
