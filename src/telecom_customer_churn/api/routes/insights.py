"""Read-only views over the stored predictions that the dashboard consumes."""

from fastapi import APIRouter, HTTPException

from telecom_customer_churn.api.schema import AnalyticsSummary, CustomerRisk
from telecom_customer_churn.repositories.insights import (
    get_customer_risk,
    get_recent,
    get_summary,
)

router = APIRouter(tags=["insights"])


@router.get("/customers/{customer_id}/risk", response_model=CustomerRisk)
def customer_risk(customer_id: int) -> CustomerRisk:
    result = get_customer_risk(customer_id)
    if result is None:
        raise HTTPException(
            status_code=404, detail="No prediction for this customer yet"
        )
    return result


@router.get("/predictions/recent", response_model=list[CustomerRisk])
def recent(limit: int = 20) -> list[CustomerRisk]:
    return get_recent(max(1, min(limit, 100)))


@router.get("/analytics/summary", response_model=AnalyticsSummary)
def summary() -> AnalyticsSummary:
    return get_summary()
