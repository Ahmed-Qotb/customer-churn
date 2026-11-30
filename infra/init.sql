-- ===========================================================================
-- Telecom churn · database schema
--
-- Applied once, when the Postgres volume is first created. Editing this file
-- later does not change a running database; that needs a migration or a
-- volume reset plus a reload.
-- ===========================================================================

-- == schemas ================================================================
CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS ml;

-- == bronze · permanent tables ==============================================
-- Customer profiles arrive as delivered. Activity arrives already folded to
-- one row per customer per day, so the event stream never lands here.

CREATE TABLE IF NOT EXISTS bronze.customer_profiles (
  customer_id   INTEGER PRIMARY KEY,
  age           INTEGER NOT NULL,
  region        TEXT NOT NULL,
  plan_type     TEXT NOT NULL,
  contract_type TEXT NOT NULL,
  tenure_months INTEGER NOT NULL,
  monthly_fee   DOUBLE PRECISION NOT NULL,
  autopay       INTEGER NOT NULL,
  churned       INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS bronze.daily_activity (
  customer_id   INTEGER NOT NULL
    REFERENCES bronze.customer_profiles (customer_id),
  activity_date DATE NOT NULL,
  usage_minutes DOUBLE PRECISION NOT NULL,
  data_gb       DOUBLE PRECISION NOT NULL,
  support_calls INTEGER NOT NULL,
  late_payments INTEGER NOT NULL,
  event_count   BIGINT NOT NULL,
  PRIMARY KEY (customer_id, activity_date)
);

CREATE INDEX IF NOT EXISTS ix_daily_activity_date
  ON bronze.daily_activity (activity_date);

-- == bronze · staging =======================================================
-- Thrown away and rewritten by every Spark run. Intentionally unconstrained:
-- the merge into the permanent tables is what enforces the keys.

CREATE TABLE IF NOT EXISTS bronze.customer_profiles_stage (
  customer_id   INTEGER,
  age           INTEGER,
  region        TEXT,
  plan_type     TEXT,
  contract_type TEXT,
  tenure_months INTEGER,
  monthly_fee   DOUBLE PRECISION,
  autopay       INTEGER,
  churned       INTEGER
);

CREATE TABLE IF NOT EXISTS bronze.daily_activity_stage (
  customer_id   INTEGER,
  activity_date DATE,
  usage_minutes DOUBLE PRECISION,
  data_gb       DOUBLE PRECISION,
  support_calls INTEGER,
  late_payments INTEGER,
  event_count   BIGINT
);

-- == bronze · live events ==================================================
-- Landing table for the Kafka stream. `scored` doubles as the worker's queue:
-- the worker picks up unscored customers and flips the flag when done.

CREATE TABLE IF NOT EXISTS bronze.live_events (
  event_id      TEXT PRIMARY KEY,
  customer_id   INTEGER NOT NULL,
  activity_date DATE NOT NULL,
  usage_minutes DOUBLE PRECISION NOT NULL DEFAULT 0,
  data_gb       DOUBLE PRECISION NOT NULL DEFAULT 0,
  support_call  INTEGER NOT NULL DEFAULT 0,
  late_payment  INTEGER NOT NULL DEFAULT 0,
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  scored        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS ix_live_events_scored
  ON bronze.live_events (scored, customer_id);

CREATE INDEX IF NOT EXISTS ix_live_events_customer
  ON bronze.live_events (customer_id);

-- == ml · predictions =======================================================
-- One row per customer per snapshot date. The composite key is what lets a
-- daily run add a new date, a re-run replace that date, and the live scorer
-- (later) write its own date without colliding with either.

CREATE TABLE IF NOT EXISTS ml.churn_predictions (
  customer_id       INTEGER NOT NULL
    REFERENCES bronze.customer_profiles (customer_id),
  snapshot_date     DATE NOT NULL,
  churn_probability DOUBLE PRECISION NOT NULL,
  risk_level        TEXT NOT NULL,
  model_version     TEXT NOT NULL,
  source            TEXT NOT NULL DEFAULT 'batch',
  scored_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (customer_id, snapshot_date)
);

CREATE INDEX IF NOT EXISTS ix_churn_predictions_date
  ON ml.churn_predictions (snapshot_date DESC);

CREATE INDEX IF NOT EXISTS ix_churn_predictions_risk
  ON ml.churn_predictions (snapshot_date, risk_level);
