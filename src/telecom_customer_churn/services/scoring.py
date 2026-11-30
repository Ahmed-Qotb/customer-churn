"""One live scoring cycle: queued events -> predictions -> queue cleared."""

from datetime import date

from telecom_customer_churn.ml.live_features import build_live_features
from telecom_customer_churn.ml.predict import model_info, predict
from telecom_customer_churn.repositories import customers, live
from telecom_customer_churn.repositories.scoring import save_all

BATCH_SIZE = 50


def score_pending(batch_size: int = BATCH_SIZE) -> int:
    """Score up to ``batch_size`` customers that have unscored events."""
    customer_ids = live.pending_customers(batch_size)
    if not customer_ids:
        return 0

    profiles = customers.features_for(customer_ids)
    totals = live.totals(customer_ids)

    records, scored_ids = [], []
    for customer_id in customer_ids:
        profile = profiles.get(customer_id)
        if profile is None:
            continue
        records.append(build_live_features(profile, totals.get(customer_id)))
        scored_ids.append(customer_id)

    if records:
        results = predict(records)
        version = model_info()["model_version"]
        today = date.today()

        rows = [
            {
                "customer_id": customer_id,
                "snapshot_date": today,
                "churn_probability": result["churn_probability"],
                "risk_level": result["risk_level"],
                "model_version": version,
            }
            for customer_id, result in zip(scored_ids, results)
        ]
        save_all(rows, source="live")

    # Clear the whole page, so a customer missing from gold cannot stall the queue.
    live.mark_scored(customer_ids)
    return len(records)
