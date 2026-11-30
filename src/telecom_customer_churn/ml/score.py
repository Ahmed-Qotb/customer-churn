"""Score one snapshot of customers and store the results.

This is the batch equivalent of the live scoring loop: it replaces "the worker
will reach every customer eventually" with "score them now". It stays useful
after streaming exists, for seeding a fresh customer base and for rescoring
everyone after a model retrain.
"""

import argparse
from datetime import date

from dotenv import load_dotenv

from telecom_customer_churn.core.config import ROOT
from telecom_customer_churn.core.database import run_query
from telecom_customer_churn.ml.load_gold import GOLD_TABLE, load_gold
from telecom_customer_churn.ml.predict import model_info, predict
from telecom_customer_churn.repositories.scoring import save_all


def latest_snapshot() -> date | None:
    rows = run_query(f"select max(snapshot_date) as snapshot_date from {GOLD_TABLE}")
    return rows[0]["snapshot_date"] if rows else None


def score(snapshot_date: date) -> int:
    """Score every customer in one snapshot and return the rows written."""
    frame = load_gold(snapshot_date)
    results = predict(frame)
    version = model_info()["model_version"]

    rows = [
        {
            "customer_id": int(customer_id),
            "snapshot_date": snapshot_date,
            "churn_probability": result["churn_probability"],
            "risk_level": result["risk_level"],
            "model_version": version,
        }
        for customer_id, result in zip(frame["customer_id"], results)
    ]
    return save_all(rows)


def main() -> None:
    load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        help="snapshot date YYYY-MM-DD (default: newest snapshot in gold)",
    )
    args = parser.parse_args()

    target = date.fromisoformat(args.date) if args.date else latest_snapshot()
    if target is None:
        raise SystemExit(f"{GOLD_TABLE} has no snapshots to score.")

    written = score(target)
    print(f"scored {written:,} customers for snapshot {target}")


if __name__ == "__main__":
    main()
