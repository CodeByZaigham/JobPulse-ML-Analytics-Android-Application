"""Express every hours figure as hours per week."""
import numpy as np
import pandas as pd

from src.config import WEEKLY_HOURS_RANGE

WEEKS_PER_PERIOD = {"week": 1, "bi-weekly": 2, "month": 52 / 12, "year": 52}


def clean_hours(frame: pd.DataFrame) -> pd.DataFrame:
    # External postings often give hours without a period; they are weekly figures
    divisor = frame["hours_per"].str.lower().map(WEEKS_PER_PERIOD).fillna(1).astype("float64")
    low = pd.to_numeric(frame["hours_min"], errors="coerce").astype("float64") / divisor
    high = pd.to_numeric(frame["hours_max"], errors="coerce").astype("float64") / divisor
    low, high = low.fillna(high), high.fillna(low)
    low, high = np.minimum(low, high), np.maximum(low, high)

    frame["weekly_hours_min"] = low.where(low.between(*WEEKLY_HOURS_RANGE))
    frame["weekly_hours_max"] = high.where(high.between(*WEEKLY_HOURS_RANGE))
    return frame.drop(columns=["hours_min", "hours_max", "hours_per"])
