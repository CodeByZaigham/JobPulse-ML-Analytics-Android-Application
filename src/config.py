"""Central configuration: paths, thresholds and constants used by every stage.

Keeping these in one place means cleaning, feature engineering and EDA agree
on a single definition of "plausible salary", "full-time hours" and so on.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
INTERIM_DIR = ROOT / "data" / "interim"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"

CLEAN_FILE = INTERIM_DIR / "jobs_clean.parquet"
FEATURES_FILE = PROCESSED_DIR / "jobs_features.parquet"
DEMAND_FILE = PROCESSED_DIR / "demand_daily.parquet"

CHUNK_SIZE = 100_000

# Text values that all mean "no information"
MISSING_TOKENS = {"", "NA", "N/A", "nan", "NaN", "None", "null", "*No data"}

# A salary figure is plausible for a pay period only inside this range (CAD)
SALARY_PLAUSIBLE_RANGE = {
    "hour": (10, 500),
    "day": (60, 5_000),
    "week": (250, 10_000),
    "biweekly": (500, 20_000),
    "month": (1_500, 40_000),
    "year": (15_000, 1_500_000),
}
# Multiplier that turns one pay period into a full-time year
ANNUAL_FACTOR = {"hour": 2080, "day": 260, "week": 52, "biweekly": 26, "month": 12, "year": 1}
FULL_TIME_ANNUAL_HOURS = 2080

# Weekly working hours outside this range are treated as data entry errors
WEEKLY_HOURS_RANGE = (1, 84)
FULL_TIME_WEEKLY_HOURS = 30

# Flag (do not delete) annual salaries outside this band
SALARY_OUTLIER_BAND = (20_000, 400_000)

RANDOM_STATE = 42
