"""Posting dates, employment term dates and daily work hours."""
import numpy as np
import pandas as pd


def _to_date(series: pd.Series) -> pd.Series:
    parsed = pd.to_datetime(series, errors="coerce", format="mixed")
    # Years far outside the collection period are typing mistakes
    return parsed.where(parsed.dt.year.between(2015, 2040)).astype("datetime64[ns]")


def clean_dates(frame: pd.DataFrame) -> pd.DataFrame:
    for column in ("first_posting_date", "term_start_date", "term_end_date"):
        frame[column] = _to_date(frame[column])
    reversed_term = frame["term_end_date"] < frame["term_start_date"]
    frame.loc[reversed_term, "term_end_date"] = pd.NaT
    return frame


def clean_work_times(frame: pd.DataFrame) -> pd.DataFrame:
    """Length of the working day in hours; overnight shifts wrap past midnight."""
    def as_hours(series):
        parts = series.str.extract(r"^(\d{1,2}):(\d{2})").astype(float)
        return parts[0] + parts[1] / 60

    start, end = as_hours(frame["work_from_time"]), as_hours(frame["work_to_time"])
    length = np.mod(end - start, 24)
    frame["shift_length_hours"] = length.where(length > 0).astype("float64")
    return frame
