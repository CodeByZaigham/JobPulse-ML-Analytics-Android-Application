"""Cached readers for the saved reports and the two bundled aggregate files.

The market data goes through the same validated snapshot that FastAPI serves,
so the dashboard and the Android app always show the same numbers.
"""
import json

import pandas as pd
import streamlit as st

from jobpulse_ui import ROOT

REPORTS = ROOT / "reports"
BUNDLED = ROOT / "data" / "processed" / "forecasts" / "ensemble"

VIEWS = {"province": "Provinces and territories", "occupation": "Occupation groups"}
BASELINES = {"yesterday": "Yesterday", "last_week": "Same day last week",
             "mean_7d": "7-day mean", "weekday_median": "4-week weekday median"}
MODELS = {"random_forest": "Random Forest", "lstm": "LSTM",
          "rf_plus": "Random Forest with posting history",
          "lstm_plus": "LSTM pair with posting history", "ensemble": "Combined forecast"}
MODEL_LABELS = {**BASELINES, **MODELS}


@st.cache_resource(show_spinner="Checking the bundled data...")
def snapshot():
    from backend.app.repository import load_snapshot

    return load_snapshot(ROOT)


@st.cache_data
def read_csv(path: str, **kwargs) -> pd.DataFrame:
    """Read a CSV given relative to reports/. The combined model is called `ensemble`."""
    frame = pd.read_csv(REPORTS / path, encoding="utf-8-sig", **kwargs)
    if "model" in frame.columns:
        frame["model"] = frame["model"].replace({"selected": "ensemble"})
    return frame.rename(columns={"selected": "ensemble"})


@st.cache_data
def read_json(path: str):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


@st.cache_data
def demand_counts() -> pd.DataFrame:
    """Daily postings and vacancies for all 24 markets."""
    frame = pd.read_parquet(BUNDLED / "demand_counts.parquet")
    for column in ("segment_type", "segment"):
        frame[column] = frame[column].astype(str)
    return frame[["date", "segment_type", "segment", "postings", "vacancies"]]


@st.cache_data
def national_daily() -> pd.DataFrame:
    """Canada totals. Only the occupation view, which includes unclassified ads."""
    frame = demand_counts()
    frame = frame[frame.segment_type == "occupation"]
    return frame.groupby("date", as_index=False)[["postings", "vacancies"]].sum()


@st.cache_data
def test_rows() -> pd.DataFrame:
    """Observed counts and all five model forecasts for every test market-day."""
    frame = pd.read_parquet(BUNDLED / "test.parquet").rename(columns={"selected": "ensemble"})
    for column in ("segment_type", "segment"):
        frame[column] = frame[column].astype(str)
    return frame
