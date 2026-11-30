# Telecom Churn — Data Generator + Datasets

This package contains the **original, unchanged** `scripts/generate_data.py` from the instructor's reference codebase, plus the 13 supplied synthetic source CSVs from Assignment 05 V2.

## Contents
- `scripts/generate_data.py` — original generator code
- `app/config.py` — original supporting configuration (needed for `ROOT`)
- `data/source/customer_profiles.csv` — 120,000 simulated customer profiles
- `data/source/activity_YYYY-MM-DD.csv` — 12 days, 85,000 events per day
- `data/DATASET_CARD.md` — schemas and generation assumptions

## Requirements
Python 3.11+ and NumPy (`pip install numpy`).

From the **Telecom_Churn** folder, use module invocation:

```bash
python -m scripts.generate_data --help
python -m scripts.generate_data --date 2026-11-21
```

The `--date` command generates one *additional* day's activity, with default 85,000 rows, and requires an existing `customer_profiles.csv`. Existing activity files are not overwritten.

To create a fresh set from scratch, move existing source CSVs to a different directory first, then run:

```bash
python -m scripts.generate_data --customers 120000 --days 12 --events-per-day 85000
```

Note: the generator is designed for education and creates synthetic customers and events only.
