"""Write each micro-batch into bronze.live_events."""

from pyspark.sql import DataFrame

from telecom_customer_churn.core.database import transaction

INSERT = """
    insert into bronze.live_events (
      event_id, customer_id, activity_date,
      usage_minutes, data_gb, support_call, late_payment
    ) values (%s, %s, %s, %s, %s, %s, %s)
    on conflict (event_id) do nothing
"""


def save_microbatch(batch: DataFrame, batch_id: int) -> None:
    """Idempotent on event_id, so a replayed batch cannot duplicate rows."""
    records = [
        (
            row.event_id,
            row.customer_id,
            row.activity_date,
            row.usage_minutes,
            row.data_gb,
            row.support_call,
            row.late_payment,
        )
        for row in batch.collect()
    ]
    if not records:
        return

    with transaction() as cursor:
        cursor.executemany(INSERT, records)

    print(f"micro-batch {batch_id}: stored {len(records)} events")
