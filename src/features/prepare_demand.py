"""Prepare chronological, one-day-ahead vacancy examples without fitting a model."""
import argparse
import json

import numpy as np
import pandas as pd

from src.config import DEMAND_FILE, PROCESSED_DIR, REPORTS_DIR
from src.features.demand_panel import WINDOWS

GROUP = ["segment_type", "segment"]
LOOKBACK = 30
VALIDATION_START = "2026-02-01"
TEST_START = "2026-07-01"
HISTORY = [f"vacancies_lag_{i}" for i in range(LOOKBACK, 0, -1)]
EXAMPLES_FILE = PROCESSED_DIR / "demand_examples.parquet"


def prepare(panel, validation_start=VALIDATION_START, test_start=TEST_START):
    """Predict vacancies on date D with actual counts through D-1 at each step."""
    keys = [*GROUP, "date"]
    # Explicit allowlist. Even a modified panel containing future data is safe.
    data = panel[[*keys, "vacancies"]].sort_values(keys).reset_index(drop=True)
    if data.empty or data.isna().any().any() or data.duplicated(keys).any():
        raise ValueError("Expected a non-empty panel with unique keys and no missing values")
    if not np.isfinite(data["vacancies"]).all() or (data["vacancies"] < 0).any():
        raise ValueError("Vacancies must be finite and non-negative")
    dates = data["date"]
    calendar = pd.date_range(dates.min(), dates.max(), freq="D")
    groups = data.groupby(GROUP, observed=True)
    if not dates.isin(calendar).all() or not groups.size().eq(len(calendar)).all():
        raise ValueError("All segments must have the same complete daily calendar")
    if data.groupby("date")["vacancies"].sum().eq(0).any():
        raise ValueError("All segments have zero vacancies on a day. Check source coverage")

    # Preserve chronological order from oldest to newest within each example.
    for lag, column in enumerate(reversed(HISTORY), 1):
        data[column] = groups["vacancies"].shift(lag)
    data = data.dropna(subset=HISTORY).reset_index(drop=True)
    for window in WINDOWS:
        recent = data[HISTORY[-window:]]
        data[f"vacancies_mean_{window}"] = recent.mean(axis=1)
        data[f"vacancies_std_{window}"] = recent.std(axis=1)
    data["day_of_week"] = data["date"].dt.day_of_week
    data["month"] = data["date"].dt.month
    data["split"] = "train"
    data.loc[data["date"] >= pd.Timestamp(validation_start), "split"] = "validation"
    data.loc[data["date"] >= pd.Timestamp(test_start), "split"] = "test"
    if set(data["split"]) != {"train", "validation", "test"}:
        raise ValueError("Choose ordered split dates leaving examples in every split")
    return data


def run(validation_start=VALIDATION_START, test_start=TEST_START):
    examples = prepare(pd.read_parquet(DEMAND_FILE), validation_start, test_start)
    examples.to_parquet(EXAMPLES_FILE, index=False)
    summary = {
        "target": "vacancies",
        "horizon_days": 1,
        "history_oldest_first": HISTORY,
        "other_inputs": [c for c in examples if c not in
                         [*GROUP, "date", "split", "vacancies", *HISTORY]],
        "group_keys": GROUP,
        "segments": len(examples[GROUP].drop_duplicates()),
        "examples": len(examples),
        "splits": {name: {"first": str(dates.min().date()), "last": str(dates.max().date()),
                          "days": dates.nunique(), "rows": len(dates)}
                   for name, dates in examples.groupby("split", sort=False)["date"]},
    }
    path = REPORTS_DIR / "features" / "demand_examples.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"Wrote {len(examples):,} examples to {EXAMPLES_FILE}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--validation-start", default=VALIDATION_START)
    parser.add_argument("--test-start", default=TEST_START)
    args = parser.parse_args()
    run(args.validation_start, args.test_start)
