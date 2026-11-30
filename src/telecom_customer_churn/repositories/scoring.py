"""Write path for scores produced by the batch scorer."""

from telecom_customer_churn.core.database import transaction


def save_all(rows: list[dict], source: str = "batch") -> int:
    """Upsert a batch of predictions in one transaction.

    Goes through a temp table so 120,000 rows arrive in a single COPY instead of
    one round trip each.
    """
    if not rows:
        return 0

    with transaction() as cursor:
        cursor.execute("""
            create temp table _predictions_stage (
              customer_id       integer,
              snapshot_date     date,
              churn_probability double precision,
              risk_level        text,
              model_version     text,
              source            text
            ) on commit drop
            """)

        with cursor.copy("copy _predictions_stage from stdin") as copy:
            for row in rows:
                copy.write_row(
                    (
                        row["customer_id"],
                        row["snapshot_date"],
                        row["churn_probability"],
                        row["risk_level"],
                        row["model_version"],
                        source,
                    )
                )

        cursor.execute("""
            insert into ml.churn_predictions (
              customer_id, snapshot_date, churn_probability,
              risk_level, model_version, source
            )
            select customer_id, snapshot_date, churn_probability,
                   risk_level, model_version, source
            from _predictions_stage
            on conflict (customer_id, snapshot_date) do update set
              churn_probability = excluded.churn_probability,
              risk_level = excluded.risk_level,
              model_version = excluded.model_version,
              source = excluded.source,
              scored_at = now()
            """)
        return cursor.rowcount
