"""Verify the gold table is fit to train on before any model sees it.

Catches the failure modes that otherwise surface as a quietly bad model: an
empty table, missing columns, one class only, or nulls in a feature.
"""

import pandas as pd
from dotenv import load_dotenv

from telecom_customer_churn.core.config import ROOT
from telecom_customer_churn.core.constants import FEATURES
from telecom_customer_churn.ml.load_gold import GOLD_TABLE, load_gold

REQUIRED_COLUMNS = ["customer_id", *FEATURES, "churned", "snapshot_date"]

MIN_ROWS = 1_000
MIN_CHURN_RATE = 0.02
MAX_CHURN_RATE = 0.60

# --- checks -----------------------------------------------------------------


def _check_columns(frame: pd.DataFrame) -> list[str]:
    return [column for column in REQUIRED_COLUMNS if column not in frame.columns]


def _check_missing(frame: pd.DataFrame) -> dict[str, int]:
    nulls = frame[FEATURES].isna().sum()
    return {name: int(count) for name, count in nulls.items() if count}


def check_gold(frame: pd.DataFrame) -> dict:
    """Raise on anything that would make training meaningless, else summarise."""
    problems: list[str] = []

    missing = _check_columns(frame)
    if missing:
        problems.append(f"missing columns: {', '.join(missing)}")
        raise ValueError(f"{GOLD_TABLE} is not usable: {'; '.join(problems)}")

    if len(frame) < MIN_ROWS:
        problems.append(f"only {len(frame):,} rows, need at least {MIN_ROWS:,}")

    if not frame["customer_id"].is_unique:
        problems.append("customer_id is not unique")

    nulls = _check_missing(frame)
    if nulls:
        detail = ", ".join(f"{name}={count}" for name, count in nulls.items())
        problems.append(f"null feature values: {detail}")

    classes = set(frame["churned"].unique())
    if classes != {0, 1}:
        problems.append(f"target must contain exactly 0 and 1, found {sorted(classes)}")

    churn_rate = float(frame["churned"].mean())
    if not MIN_CHURN_RATE <= churn_rate <= MAX_CHURN_RATE:
        problems.append(f"churn rate {churn_rate:.1%} looks wrong")

    snapshots = int(frame["snapshot_date"].nunique())
    if snapshots != 1:
        problems.append(
            f"{snapshots} snapshot dates in gold; training expects exactly one"
        )

    if problems:
        raise ValueError(f"{GOLD_TABLE} is not usable:\n  - " + "\n  - ".join(problems))

    return {
        "rows": len(frame),
        "customers": int(frame["customer_id"].nunique()),
        "churned": int(frame["churned"].sum()),
        "churn_rate": round(churn_rate, 4),
        # Normalise date and Timestamp alike, so metrics.json stays clean.
        "snapshot_date": pd.Timestamp(frame["snapshot_date"].iloc[0])
        .date()
        .isoformat(),
        "features": len(FEATURES),
    }


# --- entry point ------------------------------------------------------------


def main() -> None:
    load_dotenv(ROOT / ".env")
    summary = check_gold(load_gold())
    print(f"gold ready: {summary['rows']:,} customers")
    print(f"  churn rate  : {summary['churn_rate']:.2%}")
    print(f"  snapshot    : {summary['snapshot_date']}")
    print(f"  features    : {summary['features']}")


if __name__ == "__main__":
    main()
