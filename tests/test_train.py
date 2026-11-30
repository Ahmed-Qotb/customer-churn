"""Training produces a usable pipeline and the agreed metric set."""

from telecom_customer_churn.core.constants import FEATURES
from telecom_customer_churn.ml.train import make_model, top_importances, train

METRICS = {"accuracy", "precision", "recall", "f1"}


def test_pipeline_structure():
    model = make_model()
    assert set(model.named_steps) == {"preprocessing", "classifier"}


def test_training_returns_metrics(make_gold):
    frame = make_gold(rows=400)
    model, metrics = train(frame)

    assert set(metrics) == METRICS
    assert all(0.0 <= value <= 1.0 for value in metrics.values())
    assert len(model.predict(frame[FEATURES].head(3))) == 3


def test_predict_proba_is_available(make_gold):
    model, _ = train(make_gold(rows=400))
    probabilities = model.predict_proba(make_gold(rows=10)[FEATURES])[:, 1]
    assert len(probabilities) == 10
    assert probabilities.min() >= 0.0 and probabilities.max() <= 1.0


def test_top_importances_are_capped(make_gold):
    model, _ = train(make_gold(rows=400))
    importances = top_importances(model, limit=5)
    assert len(importances) <= 5
    assert all(value >= 0 for value in importances.values())
