"""Postgres access for everything that is not Spark.

Spark reaches Postgres over JDBC with its own driver. This module is for the
Python side: bookkeeping, validation scripts and the app.

``run_query`` runs exactly one statement. Anything that needs several statements
in a single transaction should use ``transaction()``.
"""

import os
from contextlib import closing, contextmanager

import psycopg
from psycopg.rows import dict_row

# --- connection -------------------------------------------------------------


def connect_db() -> psycopg.Connection:
    """Open a connection configured from the environment, returning dict rows."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "churn"),
        user=os.getenv("POSTGRES_USER", "churn"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        row_factory=dict_row,
    )


# --- transactions -----------------------------------------------------------


@contextmanager
def transaction():
    """Yield a cursor that commits on success and rolls back on error."""
    with (
        closing(connect_db()) as connection,
        connection,
        connection.cursor() as cursor,
    ):
        yield cursor


# --- queries ----------------------------------------------------------------


def run_query(query: str, params: tuple | None = None) -> list[dict]:
    """Run one statement and return its rows as dicts.

    Statements without a result set come back as an empty list.
    """
    with transaction() as cursor:
        cursor.execute(query, params)
        if cursor.description is None:
            return []
        return [dict(row) for row in cursor.fetchall()]
