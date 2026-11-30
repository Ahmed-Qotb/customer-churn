"""HTTP contract: validation, status codes and repository wiring."""

from fastapi.testclient import TestClient

from telecom_customer_churn.api.main import app
from telecom_customer_churn.api.routes import health as health_route
from telecom_customer_churn.api.routes import insights as insights_route
from telecom_customer_churn.api.routes import live as live_route

client = TestClient(app)


# --- predict ----------------------------------------------------------------


def test_predict_rejects_invalid_age(valid_customer):
    response = client.post("/predict", json={**valid_customer, "age": 12})
    assert response.status_code == 422


def test_batch_rejects_more_than_fifty(valid_customer):
    response = client.post("/predict/batch", json=[valid_customer] * 51)
    assert response.status_code == 422


def test_batch_rejects_empty_list():
    assert client.post("/predict/batch", json=[]).status_code == 422


def test_predict_one(monkeypatch, valid_customer):
    monkeypatch.setattr(
        "telecom_customer_churn.ml.predict.predict",
        lambda rows: [
            {"prediction": 1, "churn_probability": 0.82, "risk_level": "High"}
        ],
    )
    response = client.post("/predict", json=valid_customer)
    assert response.status_code == 200
    assert response.json()["risk_level"] == "High"


def test_predict_batch_returns_all(monkeypatch, valid_customer):
    monkeypatch.setattr(
        "telecom_customer_churn.ml.predict.predict",
        lambda rows: [{"prediction": 0, "churn_probability": 0.1, "risk_level": "Low"}]
        * len(rows),
    )
    response = client.post("/predict/batch", json=[valid_customer, valid_customer])
    body = response.json()
    assert response.status_code == 200
    assert body["count"] == 2
    assert len(body["results"]) == 2


# --- insights ---------------------------------------------------------------


def test_customer_risk_returns_row(monkeypatch):
    monkeypatch.setattr(
        insights_route,
        "get_customer_risk",
        lambda customer_id: {
            "customer_id": customer_id,
            "snapshot_date": "2026-11-20",
            "churn_probability": 0.42,
            "risk_level": "High",
            "model_version": "v1",
            "scored_at": "2026-11-30T10:00:00Z",
        },
    )
    response = client.get("/customers/42/risk")
    assert response.status_code == 200
    assert response.json()["customer_id"] == 42


def test_customer_risk_missing(monkeypatch):
    monkeypatch.setattr(insights_route, "get_customer_risk", lambda _: None)
    assert client.get("/customers/42/risk").status_code == 404


def test_recent_clamps_limit(monkeypatch):
    seen = {}

    def fake(limit):
        seen["limit"] = limit
        return []

    monkeypatch.setattr(insights_route, "get_recent", fake)
    client.get("/predictions/recent?limit=1000")
    assert seen["limit"] == 100
    client.get("/predictions/recent?limit=0")
    assert seen["limit"] == 1


def test_summary_shape(monkeypatch):
    monkeypatch.setattr(
        insights_route,
        "get_summary",
        lambda: {"snapshot_date": None, "total_scored": 0, "risk_counts": []},
    )
    body = client.get("/analytics/summary").json()
    assert body["total_scored"] == 0


# --- health -----------------------------------------------------------------


def test_health_degraded_when_database_down(monkeypatch):
    def boom():
        raise RuntimeError("connection refused")

    monkeypatch.setattr(health_route, "ping", boom)
    response = client.get("/health")
    assert response.status_code == 503
    body = response.json()
    assert body["database_status"] == "down"
    assert "connection refused" in body["detail"]


def test_health_reports_missing_model(monkeypatch, tmp_path):
    monkeypatch.setattr(health_route, "ping", lambda: None)
    monkeypatch.setattr(health_route, "MODEL_PATH", tmp_path / "missing.joblib")
    response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["model_status"] == "missing"


# --- live -------------------------------------------------------------------


def test_live_stats(monkeypatch):
    monkeypatch.setattr(
        live_route,
        "stats",
        lambda: {
            "events": 10,
            "scored": 4,
            "pending": 6,
            "customers": 8,
            "live_predictions": 4,
            "last_event_at": "2026-11-30T10:00:00Z",
        },
    )
    body = client.get("/live/stats").json()
    assert body["pending"] == 6
    assert body["live_predictions"] == 4


def test_live_events_clamps_limit(monkeypatch):
    seen = {}

    def fake(limit, customer_id=None):
        seen["limit"] = limit
        seen["customer_id"] = customer_id
        return []

    monkeypatch.setattr(live_route, "recent_events", fake)

    client.get("/live/events?limit=1000")
    assert seen["limit"] == 200

    client.get("/live/events?limit=0")
    assert seen["limit"] == 1

    client.get("/live/events?limit=5&customer_id=42")
    assert seen["customer_id"] == 42
