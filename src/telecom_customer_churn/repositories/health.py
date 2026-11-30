"""Connectivity check behind the API health endpoint."""

from telecom_customer_churn.core.database import run_query


def ping() -> None:
    """Raise if the database cannot answer a trivial query."""
    run_query("select 1")
