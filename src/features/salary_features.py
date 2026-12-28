"""Features built from the cleaned salary columns.

Every column created here is derived from the salary itself. If a model predicts
salary, these must be left out of the inputs (see SALARY_DERIVED).
"""
import numpy as np
import pandas as pd

BAND_EDGES = [0, 35_000, 50_000, 70_000, 100_000, np.inf]
BAND_LABELS = ["under_35k", "35k_to_50k", "50k_to_70k", "70k_to_100k", "100k_plus"]
MIN_GROUP_SIZE = 10

SALARY_DERIVED = [
    "salary_min", "salary_max", "annual_salary_min", "annual_salary_max",
    "annual_salary_mid", "hourly_salary_mid", "salary_outlier", "salary_detail",
    "has_salary_range", "salary_range_width", "salary_range_pct", "log_annual_salary",
    "salary_band", "salary_vs_noc_median", "salary_vs_province_median",
    "salary_pct_rank_in_noc", "weekly_pay_estimate",
]


def _group_median(frame: pd.DataFrame, by: str) -> pd.Series:
    """Median annual salary of the row's group; blank when the group is too small to trust."""
    groups = frame.groupby(by, observed=True)["annual_salary_mid"]
    return groups.transform("median").where(groups.transform("count") >= MIN_GROUP_SIZE)


def add_salary_features(frame: pd.DataFrame) -> pd.DataFrame:
    low, high = frame["annual_salary_min"], frame["annual_salary_max"]
    middle = frame["annual_salary_mid"]

    frame["has_salary_range"] = (high > low).astype("int8")
    frame["salary_range_width"] = high - low
    frame["salary_range_pct"] = (high - low) / middle
    frame["log_annual_salary"] = np.log1p(middle)
    frame["salary_band"] = pd.cut(middle, BAND_EDGES, labels=BAND_LABELS, right=False)

    weekly_hours = (frame["weekly_hours_min"] + frame["weekly_hours_max"]) / 2
    frame["weekly_pay_estimate"] = frame["hourly_salary_mid"] * weekly_hours
    return frame


def salary_comparisons(frame: pd.DataFrame) -> pd.DataFrame:
    """Compare each posting with all salaries in its group across the export."""
    middle = frame["annual_salary_mid"]
    result = pd.DataFrame(index=frame.index)
    result["salary_vs_noc_median"] = middle / _group_median(frame, "noc21_code")
    result["salary_vs_province_median"] = middle / _group_median(frame, "province")
    groups = frame.groupby("noc21_code", observed=True)["annual_salary_mid"]
    result["salary_pct_rank_in_noc"] = groups.rank(pct=True).where(
        groups.transform("count") >= MIN_GROUP_SIZE)

    return result
