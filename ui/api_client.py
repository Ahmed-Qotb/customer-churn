"""HTTP client for the churn API.

The dashboard deliberately goes through the API rather than the database: it
exercises the same contract a browser would, and it needs no database
credentials when everything moves into containers.
"""

import httpx


class ApiClient:
    def __init__(self, base_url: str, timeout: float = 7.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    # --- GET ---------------------------------------------------------------

    def _get(self, path: str, **params):
        response = httpx.get(
            f"{self.base_url}{path}", params=params, timeout=self.timeout
        )
        response.raise_for_status()
        return response.json()

    def health(self) -> dict:
        # 503 still carries a useful body, so no raise_for_status here.
        response = httpx.get(f"{self.base_url}/health", timeout=self.timeout)
        return response.json()

    def summary(self) -> dict:
        return self._get("/analytics/summary")

    def model_info(self) -> dict:
        return self._get("/model/info")

    def recent(self, limit: int = 20) -> list[dict]:
        return self._get("/predictions/recent", limit=limit)

    def customer_risk(self, customer_id: int) -> dict | None:
        response = httpx.get(
            f"{self.base_url}/customers/{customer_id}/risk", timeout=self.timeout
        )
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()

    def live_stats(self) -> dict:
        return self._get("/live/stats")

    def live_events(
        self, limit: int = 10, customer_id: int | None = None
    ) -> list[dict]:
        params = {"limit": limit}
        if customer_id is not None:
            params["customer_id"] = customer_id
        return self._get("/live/events", **params)

    # --- POST --------------------------------------------------------------

    def predict(self, payload: dict) -> dict:
        response = httpx.post(
            f"{self.base_url}/predict", json=payload, timeout=self.timeout
        )
        response.raise_for_status()
        return response.json()
