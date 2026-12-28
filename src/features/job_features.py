"""Requirements, contract type, schedule and hiring volume."""
import numpy as np
import pandas as pd

from src.config import FULL_TIME_WEEKLY_HOURS
from src.data.schema import SCHEDULE_FLAGS

EDUCATION_LEVELS = {
    "No degree, certificate or diploma": 0,
    "Secondary (high) school graduation certificate": 1,
    "Other trades certificate or diploma": 2,
    "Registered Apprenticeship certificate": 2,
    "College, CEGEP or other non-university certificate or diploma from a program of 3 months to less than 1 year": 2,
    "College/CEGEP": 3,
    "College, CEGEP or other non-university certificate or diploma from a program of 1 year to 2 years": 3,
    "Bachelor's degree": 4,
    "Master's degree": 5,
    "Degree in medicine, dentistry, veterinary medicine or optometry": 6,
    "Earned doctorate degree": 7,
}
# Middle of each experience bracket, in years
EXPERIENCE_YEARS = {
    "No experience": 0.0, "1 to less than 7 months": 0.33,
    "7 months to less than 1 year": 0.8, "1 year to less than 2 years": 1.5,
    "2 years to less than 3 years": 2.5, "3 years to less than 5 years": 4.0,
    "5 years or more": 6.0,
}
UNSOCIAL_FLAGS = ["term_evening", "term_night", "term_weekend"]


def _nullable_equals(series: pd.Series, value: str) -> pd.Series:
    """1 / 0, staying blank when the source field is blank."""
    return series.astype("string").eq(value).astype("Int8")


def add_job_features(frame: pd.DataFrame) -> pd.DataFrame:
    frame["education_level"] = frame["education"].map(EDUCATION_LEVELS).astype("Int8")
    frame["experience_years"] = frame["experience"].map(EXPERIENCE_YEARS).astype("float64")
    entry = (frame["experience_years"] == 0) & (frame["education_level"] <= 1)
    known = frame["experience_years"].notna() & frame["education_level"].notna()
    frame["is_entry_level"] = entry.astype("Int8").where(known)

    frame["is_full_time"] = _nullable_equals(frame["employment_type"], "Full time")
    frame["is_permanent"] = _nullable_equals(frame["employment_term"], "Permanent employment")
    frame["is_seasonal"] = _nullable_equals(frame["employment_term"], "Seasonal employment")
    frame["term_duration_days"] = (frame["term_end_date"] - frame["term_start_date"]).dt.days.astype("Int32")
    frame["days_until_start"] = (frame["term_start_date"] - frame["first_posting_date"]).dt.days.astype("Int32")

    frame["weekly_hours_mid"] = (frame["weekly_hours_min"] + frame["weekly_hours_max"]) / 2
    frame["is_full_time_hours"] = (
        (frame["weekly_hours_mid"] >= FULL_TIME_WEEKLY_HOURS)
        .astype("Int8").where(frame["weekly_hours_mid"].notna()))

    # Flags that never vary are dropped by cleaning, so use whichever ones survived
    flags = [c for c in SCHEDULE_FLAGS if c in frame.columns and c != "term_tbd"]
    if flags:
        frame["schedule_option_count"] = frame[flags].astype("Int8").sum(axis=1, min_count=1)
    unsocial = [c for c in UNSOCIAL_FLAGS if c in frame.columns]
    if unsocial:
        frame["unsocial_hours_score"] = frame[unsocial].astype("Int8").sum(axis=1, min_count=1)

    language = frame["official_language"].astype("string")
    frame["requires_french"] = language.isin(["French", "Bilingual"]).astype("Int8").where(language.notna())
    frame["is_bilingual"] = _nullable_equals(language, "Bilingual")

    frame["log_vacancy_count"] = np.log1p(frame["vacancy_count"])
    frame["is_bulk_hiring"] = (frame["vacancy_count"] >= 10).astype("int8")

    detail = [c for c in ("education", "experience", "naics_industry", "employment_term",
                          "postal_code", "official_language") if c in frame.columns]
    frame["posting_completeness"] = frame[detail].notna().mean(axis=1)
    return frame
