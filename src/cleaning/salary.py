"""Salary amounts and pay periods.

Keep a plausible reported period. If it is absent or inconsistent, infer only
hourly or annual pay, and only when no other period fits the full range.
"""
import numpy as np
import pandas as pd

from src.config import (ANNUAL_FACTOR, FULL_TIME_ANNUAL_HOURS,
                        SALARY_OUTLIER_BAND, SALARY_PLAUSIBLE_RANGE)

UNIT_NAMES = {"hour": "hour", "day": "day", "week": "week",
              "bi-weekly": "biweekly", "biweekly": "biweekly",
              "month": "month", "year": "year"}


def _to_number(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.str.replace(r"[$,\s]", "", regex=True),
                         errors="coerce").astype("float64")


def _resolve_unit(low: pd.Series, high: pd.Series, stated: pd.Series) -> pd.Series:
    # Check every period, including those we never infer. For example, $90
    # fits both daily and hourly pay when the source gives no period.
    fits = pd.DataFrame({
        period: (low >= minimum) & (high <= maximum)
        for period, (minimum, maximum) in SALARY_PLAUSIBLE_RANGE.items()
    })
    unique = fits.sum(axis=1).eq(1)
    unit = pd.Series(pd.NA, index=low.index, dtype="object")
    for period in fits:
        allowed = stated.eq(period)
        if period in ("hour", "year"):
            allowed = allowed | unique
        unit.loc[fits[period] & allowed] = period
    return unit


def clean_salary(frame: pd.DataFrame) -> pd.DataFrame:
    low, high = _to_number(frame["salary_min"]), _to_number(frame["salary_max"])
    low, high = low.fillna(high), high.fillna(low)
    low, high = np.minimum(low, high), np.maximum(low, high)

    stated = frame["salary_per"].str.lower().map(UNIT_NAMES)
    unit = _resolve_unit(low, high, stated)

    status = pd.Series("ok", index=frame.index, dtype="object")
    status[unit.notna() & stated.notna() & unit.ne(stated)] = "period_corrected"
    status[stated.isna() & unit.notna()] = "period_inferred"
    status[unit.isna() & low.notna()] = "unresolved"
    status[low.isna()] = "missing"

    factor = unit.map(ANNUAL_FACTOR).astype("float64")
    frame["salary_min"], frame["salary_max"] = low, high
    frame["salary_per"] = unit
    frame["salary_status"] = status
    frame["annual_salary_min"] = low * factor
    frame["annual_salary_max"] = high * factor
    frame["annual_salary_mid"] = (frame["annual_salary_min"] + frame["annual_salary_max"]) / 2
    frame["hourly_salary_mid"] = frame["annual_salary_mid"] / FULL_TIME_ANNUAL_HOURS
    outside = ~frame["annual_salary_mid"].between(*SALARY_OUTLIER_BAND)
    frame["salary_outlier"] = (outside & frame["annual_salary_mid"].notna()).astype("boolean")
    return frame
