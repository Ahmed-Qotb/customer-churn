"""Read the gold feature table into a DataFrame.

This is the only place training and scoring pull data from, so the column
casting happens once instead of in every caller.
"""

from datetime import date

import pandas as pd

from telecom_customer_churn.core.constants import NUMERIC
from telecom_customer_churn.core.database import run_query

GOLD_TABLE = "gold.customer_churn_features"


def load_gold(snapshot_date: date | str | None = None) -> pd.DataFrame:
    """Return the feature table ordered by customer, with numerics as float.

    Optionally restricted to one snapshot, which is what scoring and the DAG
    will use once gold holds more than one date.
    """
    query = f"select * from {GOLD_TABLE}"
    params = None
    if snapshot_date is not None:
        query += " where snapshot_date = %s"
        params = (snapshot_date,)
    query += " order by customer_id"

    rows = run_query(query, params)
    if not rows:
        raise RuntimeError(
            f"{GOLD_TABLE} is empty - run the batch pipeline and dbt first."
        )

    frame = pd.DataFrame(rows)
    for column in NUMERIC:
        frame[column] = frame[column].astype(float)
    frame["churned"] = frame["churned"].astype(int)
    return frame
