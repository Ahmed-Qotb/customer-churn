"""features of the data"""

# --- input groups -----------------------------------------------------------
CATEGORICAL = ["region", "plan_type", "contract_type"]

NUMERIC = [
    "age",
    "tenure_months",
    "monthly_fee",
    "autopay",
    "avg_daily_minutes",
    "avg_daily_data_gb",
    "support_calls",
    "late_payments",
    "days_since_last_activity",
    "active_days",
    "total_minutes",
    "total_data_gb",
]

# --- combined ----------------------------------------------
FEATURES = CATEGORICAL + NUMERIC

# --- scoring ----------------------------------------------------------------
# Anchored to the range this dataset actually produces. The generator caps a
# customer's true churn probability near 0.57 and the forest smooths the
# extremes, so a 0.5 cut-off would flag nobody. 0.25 sits just above the 0.17
# base rate; the bands follow the same scale.
POSITIVE_THRESHOLD = 0.25
HIGH_RISK = 0.35
MEDIUM_RISK = 0.22
