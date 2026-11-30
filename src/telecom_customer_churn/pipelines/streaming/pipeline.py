"""Streaming entry point: Kafka -> Spark -> bronze.live_events.

Run it with the Kafka connector on the classpath, for example:

    spark-submit --master local[2] \
      --packages org.apache.spark:spark-sql-kafka-0-10_2.13:4.3.0 \
      src/telecom_customer_churn/pipelines/streaming/pipeline.py
"""

import os

from pyspark.sql import SparkSession

from telecom_customer_churn.core.config import ROOT
from telecom_customer_churn.kafka.topics import TOPIC
from telecom_customer_churn.pipelines.streaming.sink import save_microbatch
from telecom_customer_churn.pipelines.streaming.transform import transform

CHECKPOINT = ROOT / "data" / "checkpoints" / "live_events"


def main() -> None:
    spark = (
        SparkSession.builder.appName("telecom-churn-streaming")
        .master(os.getenv("SPARK_MASTER", "local[2]"))
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")

    raw = (
        spark.readStream.format("kafka")
        .option(
            "kafka.bootstrap.servers",
            os.getenv("KAFKA_BOOTSTRAP", "localhost:9094"),
        )
        .option("subscribe", TOPIC)
        .option("startingOffsets", "earliest")
        .option("maxOffsetsPerTrigger", 500)
        .load()
    )

    query = (
        transform(raw)
        .writeStream.foreachBatch(save_microbatch)
        .option("checkpointLocation", str(CHECKPOINT))
        .trigger(processingTime="5 seconds")
        .start()
    )

    print("streaming started, waiting for events...")
    query.awaitTermination()


if __name__ == "__main__":
    main()
