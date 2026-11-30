"""Request and response models for the API.

The categoricals are strict literals on purpose: the encoder would tolerate an
unknown value, but the API should reject a typo loudly instead of scoring it as
a silent all-zero category.
"""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

# --- requests ---------------------------------------------------------------


class Customer(BaseModel):
    region: Literal["Cairo", "Alex", "Delta", "UpperEgypt"]
    plan_type: Literal["Basic", "Plus", "Premium"]
    contract_type: Literal["Monthly", "Annual"]
    age: int = Field(ge=18, le=100)
    tenure_months: int = Field(ge=0, le=120)
    monthly_fee: float = Field(gt=0)
    autopay: int = Field(ge=0, le=1)
    avg_daily_minutes: float = Field(ge=0)
    avg_daily_data_gb: float = Field(ge=0)
    support_calls: int = Field(ge=0)
    late_payments: int = Field(ge=0)
    days_since_last_activity: int = Field(ge=0)
    active_days: int = Field(ge=0)
    total_minutes: float = Field(ge=0)
    total_data_gb: float = Field(ge=0)


# --- responses --------------------------------------------------------------


class Prediction(BaseModel):
    prediction: int
    churn_probability: float
    risk_level: str


class BatchPrediction(BaseModel):
    count: int
    results: list[Prediction]


class CustomerRisk(BaseModel):
    customer_id: int
    snapshot_date: date
    churn_probability: float
    risk_level: str
    model_version: str
    scored_at: datetime


class RiskCount(BaseModel):
    risk_level: str
    customers: int


class AnalyticsSummary(BaseModel):
    snapshot_date: date | None
    total_scored: int
    risk_counts: list[RiskCount]


class Health(BaseModel):
    status: Literal["ok", "degraded"]
    model_status: Literal["ready", "missing"]
    database_status: Literal["up", "down"]
    model_version: str | None = None
    detail: str | None = None


class LiveStats(BaseModel):
    events: int
    scored: int
    pending: int
    customers: int
    live_predictions: int
    last_event_at: datetime | None


class LiveEvent(BaseModel):
    event_id: str
    customer_id: int
    activity_date: date
    usage_minutes: float
    data_gb: float
    support_call: int
    late_payment: int
    created_at: datetime
