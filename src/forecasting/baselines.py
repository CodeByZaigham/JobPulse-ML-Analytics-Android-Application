"""One-step benchmarks. No fitted parameters or access to target-day counts."""
import pandas as pd

from src.features.prepare_demand import HISTORY

SAME_WEEKDAY = [f"vacancies_lag_{day}" for day in (7, 14, 21, 28)]


def predict(frame):
    return pd.DataFrame({
        "yesterday": frame["vacancies_lag_1"],
        "last_week": frame["vacancies_lag_7"],
        "mean_7d": frame[HISTORY[-7:]].mean(axis=1),
        "weekday_median": frame[SAME_WEEKDAY].median(axis=1),
    }, index=frame.index)
