"""Liveness of the two things the API cannot work without: model and database.

Reports each dependency separately, so a failing call says what is down rather
than a generic 500.
"""

from fastapi import APIRouter, HTTPException, Response

from telecom_customer_churn.api.schema import Health
from telecom_customer_churn.core.config import MODEL_PATH
from telecom_customer_churn.ml.predict import model_info
from telecom_customer_churn.repositories.health import ping

router = APIRouter(tags=["health"])


def _database_status() -> tuple[bool, str | None]:
    try:
        ping()
        return True, None
    except Exception as error:  # noqa: BLE001 - the message is the payload
        return False, str(error)


@router.get("/health", response_model=Health)
def health(response: Response) -> Health:
    database_up, detail = _database_status()
    model_ready = MODEL_PATH.exists()
    healthy = database_up and model_ready

    if not healthy:
        # 503 so a monitor treats a degraded service as a failure, not a success.
        response.status_code = 503

    return Health(
        status="ok" if healthy else "degraded",
        model_status="ready" if model_ready else "missing",
        database_status="up" if database_up else "down",
        model_version=model_info()["model_version"] if model_ready else None,
        detail=detail,
    )


@router.get("/model/info")
def info() -> dict:
    try:
        return model_info()
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
