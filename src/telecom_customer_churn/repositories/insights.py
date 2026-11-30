"""SQL for reading stored predictions.

Mirrors ``api/routes/insights.py``: three endpoints, three queries.
"""

from telecom_customer_churn.core.database import run_query

# Every read shows the newest scored snapshot; older dates stay for history.
_LATEST_SNAPSHOT = "(select max(snapshot_date) from ml.churn_predictions)"


def get_customer_risk(customer_id: int) -> dict | None:
    """One customer's risk for the current snapshot, or None if unscored."""
    rows = run_query(
        f"""
        select customer_id, snapshot_date, churn_probability, risk_level,
               model_version, scored_at
        from ml.churn_predictions
        where customer_id = %s
          and snapshot_date = {_LATEST_SNAPSHOT}
        """,
        (customer_id,),
    )
    return rows[0] if rows else None


def get_recent(limit: int) -> list[dict]:
    """The riskiest rows from the current snapshot."""
    return run_query(
        f"""
        select customer_id, snapshot_date, churn_probability, risk_level,
               model_version, scored_at
        from ml.churn_predictions
        where snapshot_date = {_LATEST_SNAPSHOT}
        order by scored_at desc, churn_probability desc
        limit %s
        """,
        (limit,),
    )


def get_summary() -> dict:
    """Risk band counts for the current snapshot, plus the totals."""
    rows = run_query(f"""
        select snapshot_date, risk_level, count(*) as customers
        from ml.churn_predictions
        where snapshot_date = {_LATEST_SNAPSHOT}
        group by snapshot_date, risk_level
        order by risk_level
        """)
    if not rows:
        return {"snapshot_date": None, "total_scored": 0, "risk_counts": []}

    return {
        "snapshot_date": rows[0]["snapshot_date"],
        "total_scored": sum(row["customers"] for row in rows),
        "risk_counts": [
            {"risk_level": row["risk_level"], "customers": row["customers"]}
            for row in rows
        ],
    }
