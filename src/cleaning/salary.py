"""Salary amounts and pay periods.

The export contains rows such as "$74,600 hourly" or "$17 annually": the amount is
right and the pay period is wrong. When an amount cannot belong to its stated
period it is re-labelled only if the answer is unambiguous (an hourly rate or an
annual salary); everything else is marked unresolved instead of guessed.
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


def _infer_unit(amount: pd.Series) -> pd.Series:
    unit = pd.Series(pd.NA, index=amount.index, dtype="object")
    unit[amount.between(10, 100, inclusive="left")] = "hour"
    unit[amount.between(*SALARY_PLAUSIBLE_RANGE["year"])] = "year"
    return unit


def _fits(amount: pd.Series, unit: pd.Series) -> pd.Series:
    low = unit.map({k: v[0] for k, v in SALARY_PLAUSIBLE_RANGE.items()}).astype("float64")
    high = unit.map({k: v[1] for k, v in SALARY_PLAUSIBLE_RANGE.items()}).astype("float64")
    return (amount >= low) & (amount <= high)


def clean_salary(frame: pd.DataFrame) -> pd.DataFrame:
    low, high = _to_number(frame["salary_min"]), _to_number(frame["salary_max"])
    low, high = low.fillna(high), high.fillna(low)
    low, high = np.minimum(low, high), np.maximum(low, high)

    stated = frame["salary_per"].str.lower().map(UNIT_NAMES)
    consistent = _fits(low, stated) & _fits(high, stated)

    unit = stated.where(consistent)
    inferred = _infer_unit(low)
    inferred = inferred.where(_fits(high, inferred))
    unit = unit.fillna(inferred)

    status = pd.Series("ok", index=frame.index, dtype="object")
    status[~consistent & unit.notna() & stated.notna()] = "period_corrected"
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
