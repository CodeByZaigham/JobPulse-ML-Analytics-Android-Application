"""Use only earlier counts and the target calendar. Enforce the shared split contract."""
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import DEMAND_FILE, PROCESSED_DIR, REPORTS_DIR, ROOT
from src.features.prepare_demand import (EXAMPLES_FILE, GROUP, HISTORY, LOOKBACK,
                                         TEST_START, VALIDATION_START)

KEYS = [*GROUP, "date"]
INPUTS = [*KEYS, *HISTORY]
REPORT = REPORTS_DIR / "forecasting"
MODEL_DIR = ROOT / "models" / "random_forest"
MODEL = MODEL_DIR / "model.joblib"
PREDICTIONS = PROCESSED_DIR / "forecasts"


def windows(panel, *, next_day=False):
    """Build lag windows independently from observed panel counts for audit/inference."""
    columns = [*KEYS, "vacancies"]
    data = panel[columns].sort_values(KEYS)
    if data.empty or data.isna().any().any() or data.duplicated(KEYS).any():
        raise ValueError("Need unique, complete segment dates and counts")
    if not np.isfinite(data.vacancies).all() or (data.vacancies < 0).any():
        raise ValueError("Invalid vacancy count")
    dates = pd.date_range(data.date.min(), data.date.max(), freq="D")
    if len(dates) < LOOKBACK + int(not next_day):
        raise ValueError("Insufficient daily history")
    pieces = []
    for (kind, segment), series in data.groupby(GROUP, observed=True):
        if not dates.equals(pd.DatetimeIndex(series.date).as_unit(dates.unit)):
            raise ValueError(f"Incomplete daily calendar for {kind} / {segment}")
        values = series.vacancies.to_numpy(dtype=float)
        if next_day:
            part = pd.DataFrame([values[-LOOKBACK:]], columns=HISTORY)
            part["date"] = dates[-1] + pd.Timedelta(days=1)
        else:
            blocks = np.lib.stride_tricks.sliding_window_view(values, LOOKBACK + 1)
            part = pd.DataFrame(blocks, columns=[*HISTORY, "vacancies"])
            part["date"] = dates[LOOKBACK:]
        part["segment_type"], part["segment"] = kind, segment
        pieces.append(part)
    return pd.concat(pieces, ignore_index=True)


def load_examples(*, include_test=False, examples_path: Path = EXAMPLES_FILE,
                  panel_path: Path = DEMAND_FILE):
    """Fail closed on mislabeled dates, stale inputs or crossing segment boundaries."""
    cutoff = pd.Timestamp(TEST_START)
    filters = None if include_test else [("date", "<", cutoff)]
    frame = pd.read_parquet(examples_path, columns=[*INPUTS, "vacancies", "split"],
                            filters=filters).sort_values(KEYS).reset_index(drop=True)
    panel = pd.read_parquet(panel_path, columns=[*KEYS, "vacancies"], filters=filters)
    expected = windows(panel)
    columns = [*INPUTS, "vacancies"]
    if not (frame[columns].shape == expected[columns].shape and
            frame[columns].eq(expected[columns]).all().all() and not frame.isna().any().any()):
        raise ValueError("Examples disagree with daily histories, dates or targets")
    split = np.select([frame.date < pd.Timestamp(VALIDATION_START), frame.date < cutoff],
                      ["train", "validation"], default="test")
    if not np.array_equal(frame.split, split) or len(set(split)) != (3 if include_test else 2):
        raise ValueError("Unexpected split dates. Restore the shared forecast cutoffs")
    return frame
