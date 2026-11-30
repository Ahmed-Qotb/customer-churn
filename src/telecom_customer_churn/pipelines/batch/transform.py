"""Collapse raw activity events into one row per customer per day.

Profiles pass through untouched. Activity is aggregated here on purpose: the
feature mart only ever needs daily totals, and this grouping is the one piece
of the job that genuinely benefits from a distributed engine.
"""

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import (
    DateType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

# --- input schemas ----------------------------------------------------------
# Declared instead of inferred, so a shifted or retyped column fails the run
# rather than silently becoming null.

PROFILES_SCHEMA = StructType(
    [
        StructField("customer_id", IntegerType()),
        StructField("age", IntegerType()),
        StructField("region", StringType()),
        StructField("plan_type", StringType()),
        StructField("contract_type", StringType()),
        StructField("tenure_months", IntegerType()),
        StructField("monthly_fee", DoubleType()),
        StructField("autopay", IntegerType()),
        StructField("churned", IntegerType()),
    ]
)

EVENTS_SCHEMA = StructType(
    [
        StructField("event_id", StringType()),
        StructField("customer_id", IntegerType()),
        StructField("activity_date", DateType()),
        StructField("usage_minutes", DoubleType()),
        StructField("data_gb", DoubleType()),
        StructField("support_call", IntegerType()),
        StructField("late_payment", IntegerType()),
    ]
)


# --- cleaning ---------------------------------------------------------------


def _clean_profiles(spark: SparkSession, path: str) -> DataFrame:
    return (
        spark.read.schema(PROFILES_SCHEMA)
        .option("header", True)
        .csv(path)
        .dropna()
        .filter((F.col("customer_id") > 0) & F.col("churned").isin(0, 1))
        .dropDuplicates(["customer_id"])
    )


def _clean_events(spark: SparkSession, paths: list[str]) -> DataFrame:
    return (
        spark.read.schema(EVENTS_SCHEMA)
        .option("header", True)
        .csv(paths)
        .dropna()
        .filter((F.col("usage_minutes") >= 0) & (F.col("data_gb") >= 0))
        .filter(F.col("customer_id") > 0)
        .dropDuplicates(["event_id"])
    )


# --- aggregation ------------------------------------------------------------


def _daily_totals(events: DataFrame) -> DataFrame:
    """Fold many events per customer-day into one row of sums."""
    return events.groupBy("customer_id", "activity_date").agg(
        F.round(F.sum("usage_minutes"), 2).alias("usage_minutes"),
        F.round(F.sum("data_gb"), 3).alias("data_gb"),
        F.sum("support_call").cast("int").alias("support_calls"),
        F.sum("late_payment").cast("int").alias("late_payments"),
        F.count("*").alias("event_count"),
    )


# --- entry point ------------------------------------------------------------


def transform(
    spark: SparkSession, bronze_paths: list[str]
) -> tuple[DataFrame, DataFrame]:
    profiles = _clean_profiles(spark, bronze_paths[0])
    events = _clean_events(spark, bronze_paths[1:])
    return profiles, _daily_totals(events)
