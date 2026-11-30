"""Fold fresh activity into a customer's stored gold features.

This is the same idea as the batch mart, but applied to a handful of customers
at a time: the historical totals are kept and the new events are added on top.
"""

from telecom_customer_churn.core.constants import CATEGORICAL, NUMERIC


def build_live_features(profile: dict, totals: dict | None = None) -> dict:
    """Return a complete feature row for one customer.

    ``totals`` holds the unscored activity sums; when it is empty the stored
    features are returned unchanged (only normalised to the model's dtypes).
    """
    row = dict(profile)
    totals = totals or {}

    live_minutes = float(totals.get("live_minutes") or 0.0)
    live_data = float(totals.get("live_data") or 0.0)
    live_support = int(totals.get("live_support") or 0)
    live_late = int(totals.get("live_late") or 0)
    live_days = int(totals.get("live_days") or 0)

    active_days = int(row["active_days"]) + live_days
    total_minutes = float(row["total_minutes"]) + live_minutes
    total_data = float(row["total_data_gb"]) + live_data

    row["active_days"] = active_days
    row["total_minutes"] = total_minutes
    row["total_data_gb"] = total_data
    row["avg_daily_minutes"] = total_minutes / max(active_days, 1)
    row["avg_daily_data_gb"] = total_data / max(active_days, 1)
    row["support_calls"] = int(row["support_calls"]) + live_support
    row["late_payments"] = int(row["late_payments"]) + live_late

    # An event just arrived, so the customer is active as of now.
    if live_minutes or live_data or live_support or live_late:
        row["days_since_last_activity"] = 0

    for name in NUMERIC:
        row[name] = float(row[name])
    for name in CATEGORICAL:
        row[name] = str(row[name])

    return row
