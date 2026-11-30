"""SQL for the live event queue."""

from telecom_customer_churn.core.database import run_query


def pending_customers(limit: int = 50) -> list[int]:
    """Customers with at least one unscored event, oldest first."""
    rows = run_query(
        """
        select distinct customer_id
        from bronze.live_events
        where scored = false
        order by customer_id
        limit %s
        """,
        (limit,),
    )
    return [row["customer_id"] for row in rows]


def totals(customer_ids: list[int]) -> dict[int, dict]:
    """Unscored activity per customer, used to nudge the stored features."""
    if not customer_ids:
        return {}

    rows = run_query(
        """
        select customer_id,
               sum(usage_minutes) as live_minutes,
               sum(data_gb)       as live_data,
               sum(support_call)  as live_support,
               sum(late_payment)  as live_late,
               count(distinct activity_date) as live_days
        from bronze.live_events
        where customer_id = any(%s)
          and scored = false
        group by customer_id
        """,
        (customer_ids,),
    )
    return {row["customer_id"]: row for row in rows}


def mark_scored(customer_ids: list[int]) -> None:
    if not customer_ids:
        return
    run_query(
        """
        update bronze.live_events
        set scored = true
        where customer_id = any(%s)
          and scored = false
        """,
        (customer_ids,),
    )


def stats() -> dict:
    """Queue and progress numbers for the streaming dashboard."""
    rows = run_query("""
        select count(*)                                              as events,
               count(*) filter (where scored)                        as scored,
               count(*) filter (where not scored)                    as pending,
               count(distinct customer_id)                           as customers,
               max(created_at)                                       as last_event_at
        from bronze.live_events
        """)
    live = run_query(
        "select count(*) as live_predictions from ml.churn_predictions where source = 'live'"
    )
    summary = dict(rows[0])
    summary["live_predictions"] = live[0]["live_predictions"]
    return summary


def recent_events(limit: int, customer_id: int | None = None) -> list[dict]:
    """Newest events first, optionally for one customer."""
    filters = ""
    params: list = []
    if customer_id is not None:
        filters = "where customer_id = %s"
        params.append(customer_id)
    params.append(limit)

    return run_query(
        f"""
        select event_id, customer_id, activity_date, usage_minutes, data_gb,
               support_call, late_payment, created_at
        from bronze.live_events
        {filters}
        order by created_at desc, event_id desc
        limit %s
        """,
        tuple(params),
    )
