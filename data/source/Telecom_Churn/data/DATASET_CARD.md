# Synthetic Telecom Customer Churn Dataset

- **Purpose:** training/demo for Route Academy hybrid data pipeline.
- **Source:** generated programmatically from `scripts/generate_data.py`, seed 42.
- **No personal or financial information from real users** (all rows synthetic).
- **Observation window:** 2026-11-09 to 2026-11-20 (12 days).
- **Size:** 120,000 customer profiles + 1,020,000 raw activity events (85,000/day).
- **Target:** `churned` (0/1) in the profile file only; simulated after the full observation window. Not a real-world label.
- **Join key:** `customer_id` across profiles and activities.

## Profile schema

| Name | Type | Meaning |
|---|---|---|
| customer_id | int | Synthetic identifier |
| age | int | Customer age |
| region | text | Cairo/Alex/Delta/UpperEgypt |
| plan_type | text | Basic/Plus/Premium |
| contract_type | text | Monthly/Annual |
| tenure_months | int | Subscription lifetime |
| monthly_fee | number | Monthly plan cost (synthetic units) |
| autopay | 0/1 | Automatic payment flag |
| churned | 0/1 | Simulated future churn label |

## Activity schema

| Name | Type | Meaning |
|---|---|---|
| event_id | text | Globally unique simulated activity event ID |
| customer_id | int | FK-like join field to profile |
| activity_date | ISO date | Historical event date |
| usage_minutes | double | Activity usage time |
| data_gb | double | Data consumption |
| support_call | 0/1 | Customer called support |
| late_payment | 0/1 | Payment was late |

**Simulation limitations:** activity events are randomly generated, not sampled from real telecommunications processes. Churn labels are derived probabilistically from subscription and aggregate activity information. The dataset is useful for learning ETL, batching, streaming and model serving—not for estimating real churn rates.

## Preview the source data

You can inspect the CSVs in an editor, or from a Unix-like terminal:

```bash
head -n 5 data/source/customer_profiles.csv
head -n 5 data/source/activity_2026-11-20.csv
```

**Student task:** The provided starter ZIP does *not* include `scripts/validate_dataset.py` (nor any working application modules). After you implement your validator, run it from your repository root:

```bash
python -m scripts.validate_dataset
```

If you choose to use uv, run your Python module through your uv-managed environment. The validator must check schemas and IDs rather than assume a specific fixed-size sample.
