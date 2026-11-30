"""Parse and validate the Kafka payload with Spark.

The JSON matches the batch CSV schema, so both paths produce the same columns
and the same kinds of values.
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

EVENT_SCHEMA = StructType(
    [
        StructField("event_id", StringType()),
        StructField("customer_id", IntegerType()),
        StructField("activity_date", StringType()),
        StructField("usage_minutes", DoubleType()),
        StructField("data_gb", DoubleType()),
        StructField("support_call", IntegerType()),
        StructField("late_payment", IntegerType()),
    ]
)

COLUMNS = [
    "event_id",
    "customer_id",
    "activity_date",
    "usage_minutes",
    "data_gb",
    "support_call",
    "late_payment",
]


def transform(raw: DataFrame) -> DataFrame:
    """Decode the JSON value and drop anything that is not a valid event."""
    parsed = raw.select(
        F.from_json(F.col("value").cast("string"), EVENT_SCHEMA).alias("event")
    )

    return (
        parsed.select("event.*")
        .filter(F.col("event_id").isNotNull())
        .filter(F.col("customer_id") > 0)
        .filter((F.col("usage_minutes") >= 0) & (F.col("data_gb") >= 0))
        .withColumn("activity_date", F.try_to_date("activity_date"))
        .filter(F.col("activity_date").isNotNull())
        .select(*COLUMNS)
    )
