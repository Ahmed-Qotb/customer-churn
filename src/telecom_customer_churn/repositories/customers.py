"""Gold feature lookups for a specific set of customers."""

from telecom_customer_churn.core.database import run_query


def features_for(customer_ids: list[int]) -> dict[int, dict]:
    """Return the newest gold row per requested customer."""
    if not customer_ids:
        return {}

    rows = run_query(
        """
        select distinct on (customer_id) *
        from gold.customer_churn_features
        where customer_id = any(%s)
        order by customer_id, snapshot_date desc
        """,
        (customer_ids,),
    )
    return {row["customer_id"]: row for row in rows}
