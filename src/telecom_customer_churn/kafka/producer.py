"""Replay activity events from the source CSVs into Kafka.

Deliberately not random: these are real rows from the dataset, so streaming and
batch share one schema and the model sees the values it was trained on.
"""

import argparse
import csv
import json
import time

from confluent_kafka import Producer

from telecom_customer_churn.core.config import SOURCE_DIR
from telecom_customer_churn.kafka.topics import TOPIC, bootstrap


def read_events(days: int | None = None) -> list[dict]:
    files = sorted(SOURCE_DIR.glob("activity_*.csv"))
    if days:
        files = files[-days:]

    events = []
    for path in files:
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                events.append(
                    {
                        "event_id": row["event_id"],
                        "customer_id": int(row["customer_id"]),
                        "activity_date": row["activity_date"],
                        "usage_minutes": float(row["usage_minutes"]),
                        "data_gb": float(row["data_gb"]),
                        "support_call": int(row["support_call"]),
                        "late_payment": int(row["late_payment"]),
                    }
                )
    return events


def publish(events: list[dict], rate: float, loop: bool) -> None:
    producer = Producer({"bootstrap.servers": bootstrap()})
    delay = 1 / rate if rate > 0 else 0

    sent = 0
    try:
        while True:
            for event in events:
                producer.produce(
                    TOPIC,
                    key=str(event["customer_id"]),
                    value=json.dumps(event),
                )
                producer.poll(0)
                sent += 1
                if sent % 500 == 0:
                    producer.flush(5)
                    print(f"sent {sent:,} events")
                if delay:
                    time.sleep(delay)
            if not loop:
                break
    except KeyboardInterrupt:
        print("producer stopped")
    finally:
        producer.flush(10)
        print(f"finished after {sent:,} events")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rate", type=float, default=50, help="events per second")
    parser.add_argument(
        "--days", type=int, default=1, help="use only the last N activity files"
    )
    parser.add_argument("--loop", action="store_true", help="keep replaying forever")
    args = parser.parse_args()

    events = read_events(args.days)
    print(f"replaying {len(events):,} events at {args.rate}/s")
    publish(events, args.rate, args.loop)


if __name__ == "__main__":
    main()
