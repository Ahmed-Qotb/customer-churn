"""Kafka topic definition and creation.

Kept separate from the producer so both the one-shot setup container and the
Spark job agree on the topic name.
"""

import os
import time

from confluent_kafka.admin import AdminClient, NewTopic

TOPIC = "telecom.activity.raw"


def bootstrap() -> str:
    return os.getenv("KAFKA_BOOTSTRAP", "localhost:9094")


def ensure_topic(bootstrap_servers: str | None = None, attempts: int = 45) -> None:
    """Create the topic, waiting for the broker to come up first."""
    admin = AdminClient({"bootstrap.servers": bootstrap_servers or bootstrap()})

    for _ in range(attempts):
        try:
            admin.list_topics(timeout=3)
            break
        except Exception:  # noqa: BLE001 - broker not up yet
            time.sleep(2)
    else:
        raise RuntimeError("Kafka did not become ready")

    try:
        admin.create_topics([NewTopic(TOPIC, num_partitions=2, replication_factor=1)])[
            TOPIC
        ].result(15)
        print(f"created topic {TOPIC}")
    except Exception as error:
        if "TOPIC_ALREADY_EXISTS" not in str(error):
            raise
        print(f"topic {TOPIC} already exists")


if __name__ == "__main__":
    ensure_topic()
