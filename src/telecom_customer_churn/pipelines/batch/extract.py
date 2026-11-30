"""Copy the selected source CSVs into the bronze landing zone."""

import shutil
from datetime import date
from pathlib import Path

from telecom_customer_churn.core.config import ACTIVITY_GLOB, BRONZE_DIR, SOURCE_DIR

# --- file handling ----------------------------------------------------------


def copy_to_bronze(paths: list[Path]) -> list[str]:
    """Copy each file into bronze, replacing any previous copy."""
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for source in paths:
        if not source.exists():
            raise FileNotFoundError(f"Missing source file: {source}")
        target = BRONZE_DIR / source.name
        shutil.copyfile(source, target)
        saved.append(str(target))
    return saved


# --- entry point ------------------------------------------------------------


def extract(run_date: str | None = None) -> list[str]:
    """Return bronze paths for one day, or for every activity file."""
    profile_file = SOURCE_DIR / "customer_profiles.csv"
    if run_date:
        date.fromisoformat(run_date)
        files = [SOURCE_DIR / f"activity_{run_date}.csv"]
    else:
        files = sorted(SOURCE_DIR.glob(ACTIVITY_GLOB.name))
    if not files:
        raise FileNotFoundError(
            f"No activity files matched {ACTIVITY_GLOB.name} in {SOURCE_DIR}"
        )
    return copy_to_bronze([profile_file, *files])
