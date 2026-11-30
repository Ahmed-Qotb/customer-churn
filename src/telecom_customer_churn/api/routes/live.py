"""Streaming progress and the records themselves."""

from fastapi import APIRouter

from telecom_customer_churn.api.schema import LiveEvent, LiveStats
from telecom_customer_churn.repositories.live import recent_events, stats

router = APIRouter(tags=["live"])


@router.get("/live/stats", response_model=LiveStats)
def live_stats() -> LiveStats:
    return stats()


@router.get("/live/events", response_model=list[LiveEvent])
def live_events(limit: int = 20, customer_id: int | None = None) -> list[LiveEvent]:
    return recent_events(max(1, min(limit, 200)), customer_id)
