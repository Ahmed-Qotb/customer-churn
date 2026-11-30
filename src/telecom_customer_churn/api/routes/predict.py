"""On-demand scoring: one customer, or a small batch."""

from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import Field

from telecom_customer_churn.api.schema import BatchPrediction, Customer, Prediction
from telecom_customer_churn.ml import predict as scoring

router = APIRouter(tags=["predict"])

MAX_BATCH = 50


@router.post("/predict", response_model=Prediction)
def predict_one(customer: Customer) -> Prediction:
    try:
        return scoring.predict([customer.model_dump()])[0]
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@router.post("/predict/batch", response_model=BatchPrediction)
def predict_batch(
    customers: Annotated[list[Customer], Field(min_length=1, max_length=MAX_BATCH)],
) -> BatchPrediction:
    try:
        results = scoring.predict([customer.model_dump() for customer in customers])
    except FileNotFoundError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    return {"count": len(results), "results": results}
