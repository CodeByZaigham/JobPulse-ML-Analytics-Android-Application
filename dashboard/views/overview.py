"""What the project holds, how data flows through it and the headline results."""
import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, layout

snap = data.snapshot()
meta, totals = snap.metadata, snap.dashboard
combined = snap.metrics[None, None, "ensemble"]

layout.header("JobPulse",
              f"Canada Job Bank postings, {meta.data_from:%d %B %Y} to "
              f"{meta.data_through:%d %B %Y}, and one-day-ahead hiring demand forecasts.")

layout.metrics([
    ("Raw rows", f"{totals.raw_rows:,}"),
    ("Postings kept", f"{totals.postings:,}", "After removing duplicate content"),
    ("Vacancies", f"{totals.vacancies:,}", "A posting can advertise several openings"),
    ("Days covered", f"{totals.days:,}"),
    ("Test MAE", f"{combined.mae:.2f}",
     "Average miss of the combined forecast, in vacancies per market per day"),
])

st.subheader("From raw export to the app")
st.graphviz_chart("""
digraph {
  rankdir=LR; bgcolor="transparent";
  node [shape=box, style="rounded,filled", fillcolor="#e8f2fe", color="#257de0",
        fontname="Helvetica", fontsize=11, fontcolor="#191919"];
  edge [color="#8a8a8a"];
  export [label="Job Bank export\\n65 columns"];
  profile [label="Profile"]; clean [label="Clean"]; features [label="Engineer\\nfeatures"];
  eda [label="EDA"]; panel [label="Daily demand\\n24 markets"];
  models [label="Forecasting\\nmodels"]; api [label="FastAPI"];
  android [label="Android app\\n(next)", style="rounded,dashed", fontcolor="#8a8a8a"];
  streamlit [label="This dashboard"];
  export -> profile -> clean -> features -> eda;
  features -> panel -> models -> api -> android;
  eda -> streamlit; api -> streamlit;
}
""", width="stretch")

st.subheader("Vacancies advertised each day across Canada")
daily = data.national_daily()
charts.lines([
    {"x": daily.date, "y": daily.vacancies, "name": "Daily", "width": 1, "opacity": 0.4},
    {"x": daily.date, "y": daily.vacancies.rolling(7).mean(), "name": "7-day average",
     "color": charts.color(0)},
], y_title="Vacancies")
peak = daily.loc[daily.vacancies.idxmax()]
st.caption(f"The highest day was {peak.date:%d %B %Y} with {int(peak.vacancies):,} vacancies. "
           "Large hiring batches like this stay in the data and drive most of the squared error.")

st.subheader("Stages")
st.dataframe(pd.DataFrame([
    ("Data quality", "Missing values and distinct values for every raw column"),
    ("Cleaning", "Duplicate removal, salary periods, dates, places and hours"),
    ("Feature engineering", "Posting features and the daily demand panel"),
    ("Exploratory analysis", "Demand, salaries, contracts, schedules and relationships"),
    ("Models", "Four baselines, Random Forest, LSTM and the combined forecast"),
    ("Serving", f"Read-only API. Saved forecasts are for {meta.forecast_date:%d %B %Y}"),
], columns=["Stage", "What you can inspect"]), width="stretch", hide_index=True)
st.caption(f"Data snapshot `{meta.snapshot_id}`. Dates describe the exported data, "
           "not today's date.")
