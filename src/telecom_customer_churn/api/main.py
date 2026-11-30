"""FastAPI application: load local settings and register the route modules."""

from dotenv import load_dotenv

from telecom_customer_churn.core.config import ROOT

load_dotenv(ROOT / ".env")

from fastapi import FastAPI

from telecom_customer_churn.api.routes import health, insights, live, predict

app = FastAPI(title="Telecom Customer Churn API", version="0.1.0")

app.include_router(health.router)
app.include_router(predict.router)
app.include_router(insights.router)
app.include_router(live.router)
