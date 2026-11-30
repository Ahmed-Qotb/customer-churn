# Telecom Customer Churn — Hybrid Data Platform

A batch **and** streaming churn pipeline on one dataset. CSVs land in Postgres through
PySpark, dbt builds the customer-level feature mart, scikit-learn trains the model, and
FastAPI + Streamlit serve it. Airflow orchestrates the batch and ML jobs; Kafka and Spark
Structured Streaming drive the live path.

Everything below was executed and verified on Windows 11 with PowerShell.

---

## 1. Architecture

```
                    ┌───────────────────── batch (Airflow, daily) ─────────────────────┐
  activity_*.csv ──►│  extract ──► Spark transform ──► bronze.daily_activity            │
  customer_profiles │                    │                                             │
                    │                    └──► dbt: silver views ──► gold features      │
                    └──────────────────────────────────┬───────────────────────────────┘
                                                       │
                                          check_gold ──► train ──► artifacts/
                                                       │
  Kafka ──► Spark Structured Streaming ──► bronze.live_events ──► scoring worker
                                                       │
                                                       └──► ml.churn_predictions
                                                                     │
                                                          FastAPI ──► Streamlit
```

| Layer | Where | Written by | Grain |
|---|---|---|---|
| Source | `data/source/Telecom_Churn/data/source/` | instructor dataset | file |
| Landing | `data/bronze/` | `extract` | file copy |
| Bronze | schema `bronze` | Spark (batch + streaming) | customer · customer-day · event |
| Silver | schema `silver` | dbt views | customer · event |
| Gold | schema `gold` | dbt table | customer |
| ML | schema `ml` | scoring scripts | customer × snapshot |

---

## 2. Required tools

| Tool | Version used |
|---|---|
| Python | 3.12.7 (managed by `uv`) |
| uv | 0.12.x |
| Java (JDK) | 17 locally, 21 in the container |
| Docker Desktop | 29.x, WSL2 backend, `overlay2` driver |
| PostgreSQL | 17.12 (container) |
| Apache Airflow | 3.1.8 (container) |
| Apache Kafka | 3.9.1 (KRaft, container) |
| PySpark | 4.3.0 |
| dbt-postgres | 1.11 |
| scikit-learn | 1.9.1 |

Windows-only extras: JDK on `JAVA_HOME` and Hadoop `winutils` for local Spark runs
(both are only needed when running Spark **outside** Docker).

---

## 3. Repository layout

```
docker-compose.yml          postgres, airflow, kafka, setup-topics, producer,
                            spark-stream, scoring-worker, api, ui
Dockerfile                  one image for every Python service
requirements-docker.txt     container-only pins (Airflow lives here, not in pyproject)
infra/
  init.sql                  every schema and table, single file
  jars/                     PostgreSQL JDBC driver
  hadoop/bin/               winutils + hadoop.dll (Windows local Spark)

src/telecom_customer_churn/
  core/                     config · database · constants
  pipelines/batch/          extract · transform · load · pipeline
  pipelines/streaming/      transform · sink · pipeline
  kafka/                    topics · producer
  ml/                       load_gold · check_gold · train · predict · score · live_features
  repositories/             insights · live · customers · scoring · health
  services/                 scoring (live cycle)
  workers/                  scoring_worker
  api/                      main · schema · routes/{health,predict,insights,live}

dbt/telecom_churn/          project · profiles · staging views · gold mart
dags/                       01_batch_pipeline · 02_ml_training_pipeline
ui/                         streamlit_app · api_client · components
tests/                      55 fast tests + integration + spark
artifacts/                  churn_model.joblib · metrics.json
```

---

## 4. Dataset

- **120,000 customer profiles** (`customer_profiles.csv`), one row per customer, includes
  the `churned` label.
- **12 daily activity files** (`activity_2026-11-09.csv` … `2026-11-20.csv`), 85,000 events
  per day → **1,020,000 events**.
- Join key: `customer_id`.
- 15 customers have no activity at all; they are still scored (feature row is all zeros).
- Churn rate: **17.0%**.

### The label is weakly generated — worth knowing before reading the metrics

The generator builds `churned` from a logistic score whose coefficients are small:

```
-1.35 + 0.55·Monthly + 0.25·Basic + 0.40·(no autopay)
      + 0.18·(support ≥ 2) + 0.25·(late ≥ 1)
      - 0.014·tenure - 0.007·avg_usage
```

Three consequences:

1. No customer in the dataset has a true churn probability above **0.46**, so a 0.5
   threshold flags nobody. The decision threshold is set to **0.25** and stored in
   `artifacts/metrics.json`.
2. Support calls, late payments and usage were generated from one global distribution
   regardless of the customer, so they carry almost no signal.
3. Reconstructing the generating formula gives an **oracle AUC of 0.6287** — the ceiling
   for any model on this data. The trained forest reaches **0.6246**, within 0.4% of it.

---

## 5. Setup

### 5.1 Install (local development)

```powershell
uv sync
Copy-Item .env.example .env      # then edit if needed
```

`.env` holds the Postgres credentials used by every local command and by dbt.

### 5.2 Windows: make local Spark work

```powershell
setx JAVA_HOME "C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot"
setx HADOOP_HOME "F:\llmops mats\assignments\Telecom Customer Churn\infra\hadoop"
```

Open a new terminal afterwards, or set them per session:

```powershell
$env:JAVA_HOME="C:\Program Files\Microsoft\jdk-17.0.21.103-hotspot"
$env:HADOOP_HOME=(Resolve-Path "infra\hadoop").Path
$env:PATH="$env:HADOOP_HOME\bin;$env:PATH"
```

### 5.3 Database

```powershell
docker compose up -d postgres
```

`infra/init.sql` runs once, when the volume is created. It creates the four schemas,
the bronze tables, the staging tables, `bronze.live_events` and `ml.churn_predictions`.

> Editing `infra/init.sql` later does **not** change a running database. Apply it by hand
> or reset the volume.

---

## 6. Batch workflow

### 6.1 Local run

```powershell
uv run python -m telecom_customer_churn.pipelines.batch.pipeline --all
```

Expected output:

```
source dir : ...\data\source\Telecom_Churn\data\source
truncating bronze ...
loading    -> bronze.customer_profiles ...
              120,000 rows
loading    -> bronze.daily_activity ...
              731,311 rows
bronze ready: 731,311 daily customer aggregates
```

Then build the marts:

```powershell
uv run dotenv -f .env run -- dbt build --project-dir dbt/telecom_churn --profiles-dir dbt/telecom_churn
```

Expected: `PASS=20 WARN=0 ERROR=0`.

Reprocess a single day instead of everything:

```powershell
uv run python -m telecom_customer_churn.pipelines.batch.pipeline --date 2026-11-20
```

That produces 61,012 aggregates for that day and leaves the other days untouched
(the merge is an upsert on `(customer_id, activity_date)`).

### 6.2 What ends up in the database

```powershell
docker exec churn-postgres psql -U churn -d churn -c "select count(*) from bronze.daily_activity;"
docker exec churn-postgres psql -U churn -d churn -c "select snapshot_date, count(*) from gold.customer_churn_features group by 1;"
```

---

## 7. ML training

```powershell
uv run python -m telecom_customer_churn.ml.check_gold
uv run python -m telecom_customer_churn.ml.train
```

`check_gold` refuses to train on an empty table, a single class, duplicate customers,
null features, or more than one snapshot.

`train` writes `artifacts/churn_model.joblib` (the full scikit-learn pipeline:
encoder + forest) and `artifacts/metrics.json`.

Verified result at threshold 0.25:

```
accuracy  0.7786
precision 0.2797
recall    0.1922
f1        0.2278
```

---

## 8. Scoring

Batch scoring of one snapshot:

```powershell
uv run python -m telecom_customer_churn.ml.score                       # newest snapshot in gold
uv run python -m telecom_customer_churn.ml.score --date 2026-11-20     # explicit snapshot
```

Expected: `scored 120,000 customers for snapshot 2026-11-20`.
Re-running is idempotent — the upsert keeps 120,000 rows.

---

## 9. Streaming

```powershell
docker compose up -d kafka
docker compose run --rm setup-topics
docker compose --profile live up -d producer spark-stream scoring-worker
```

- `setup-topics` creates `telecom.activity.raw` (2 partitions).
- `producer` replays the newest activity CSV into Kafka.
- `spark-stream` parses and validates the JSON, then writes `bronze.live_events`.
- `scoring-worker` polls every 4 seconds, scores up to 50 customers, and upserts
  `ml.churn_predictions` with `source='live'`.

Verify:

```powershell
(Invoke-WebRequest "http://127.0.0.1:8000/live/stats" -UseBasicParsing).Content
docker exec churn-postgres psql -U churn -d churn -c "select count(*) from bronze.live_events;"
```

Replaying a file twice does **not** duplicate rows: `event_id` is the primary key and the
insert is `ON CONFLICT DO NOTHING`. To feed genuinely new records, generate another day:

```powershell
docker compose run --rm --no-deps -w /opt/project/data/source/Telecom_Churn `
  -e PROJECT_DIR=/opt/project/data/source/Telecom_Churn airflow `
  python -m scripts.generate_data --date 2026-12-01
docker compose --profile live up -d --force-recreate producer
```

---

## 10. API

```powershell
uv run uvicorn telecom_customer_churn.api.main:app --port 8000
```

Or via Docker: `docker compose up -d api`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | model + database status (503 when degraded) |
| GET | `/model/info` | metrics.json contents |
| POST | `/predict` | score one customer |
| POST | `/predict/batch` | score 1–50 customers |
| GET | `/customers/{id}/risk` | stored risk for one customer |
| GET | `/predictions/recent?limit=` | riskiest customers in the newest snapshot |
| GET | `/analytics/summary` | risk band counts |
| GET | `/live/stats` | event queue and scoring progress |
| GET | `/live/events?limit=&customer_id=` | newest streamed records |

Interactive docs: `http://127.0.0.1:8000/docs`.

Verified calls:

```powershell
(Invoke-WebRequest "http://127.0.0.1:8000/health" -UseBasicParsing).Content
(Invoke-WebRequest "http://127.0.0.1:8000/analytics/summary" -UseBasicParsing).Content
(Invoke-WebRequest "http://127.0.0.1:8000/live/stats" -UseBasicParsing).Content
```

---

## 11. UI

```powershell
uv run streamlit run ui/streamlit_app.py
```

Or via Docker: `docker compose up -d ui` → `http://127.0.0.1:8501`.

Five tabs:

- **Overview** — totals, risk bands, model card (refreshes every 15 s)
- **Live** — events received / scored / waiting, progress bar, and the newest records
  with a row slider and a customer filter (refreshes every 5 s)
- **Customer lookup** — stored prediction for one customer
- **What-if** — all 15 features in a form → probability and band
- **Predictions** — highest-risk customers

---

## 12. Airflow

```powershell
docker compose up -d
```

UI: `http://127.0.0.1:8080`. Both DAGs start paused.

| DAG | Schedule | Steps |
|---|---|---|
| `telecom_batch_pipeline` | `@daily` | generate day → spark-submit → dbt run + test |
| `telecom_ml_training_pipeline` | manual | check gold → train and save |

Trigger and inspect from the CLI:

```powershell
docker exec telecom-churn-airflow-1 airflow dags unpause telecom_batch_pipeline
docker exec telecom-churn-airflow-1 airflow dags trigger telecom_batch_pipeline
docker exec telecom-churn-airflow-1 airflow tasks states-for-dag-run telecom_batch_pipeline "<run_id>"
```

Verified run: `prepare_source → spark_etl → dbt_gold` all `success`, adding
60,837 aggregates for the new day and rebuilding gold at that snapshot.

---

## 13. Tests and lint

```powershell
uv run pytest -q -m "not integration and not spark"   # 55 tests, no services needed
uv run pytest -q                                       # 60 tests, needs Postgres + Java
uv run ruff check src ui tests dags
uv run black --check src ui tests dags
```

CI runs the same three steps on Ubuntu with Java 21, excluding integration tests
(there is no Postgres service in CI).

---

## 14. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `java` not found | no JDK | install JDK 17, set `JAVA_HOME` |
| `HADOOP_HOME and hadoop.home.dir are unset` | winutils missing | set `HADOOP_HOME` to `infra/hadoop` |
| `Python worker failed to connect back` | Spark bound to a virtual adapter | `SPARK_LOCAL_IP=127.0.0.1` |
| `ClassNotFoundException: org.postgresql.Driver` | jar added after the JVM started | pass `--jars` and `--driver-class-path` to `spark-submit` |
| Every container: `bad message` | corrupted containerd snapshotter store | disable it in Docker Desktop (falls back to `overlay2`) |
| `schema "bronze" already exists` | init script re-run | harmless `NOTICE` |
| dbt changes not applied | init scripts only run on an empty volume | apply SQL manually or reset the volume |

---

## 15. Known limitations

- Airflow runs with SQLite metadata and the sequential executor — fine for a demo, not
  for concurrent production use.
- The API has no authentication.
- One snapshot per gold build; the mart is rebuilt, not appended.
- Live scoring merges new events onto stored gold features, so a live score mixes a
  historical window with recent activity. It is a demo simplification, not a
  strictly correct as-of computation.
- Metrics are capped by the synthetic label (oracle AUC 0.6287), not by the pipeline.
