"""The saved next-day estimates, exactly as the API serves them."""
import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, layout

snap = data.snapshot()
meta = snap.metadata
table = data.read_csv("ensemble/next_day.csv")

layout.header("Next-day forecasts",
              f"Estimates for {meta.forecast_date:%A %d %B %Y}, the day after the data ends. "
              "The export holds no actual counts for that day.")

view = st.segmented_control("View", list(data.VIEWS), default="province", required=True,
                            format_func=data.VIEWS.get)
subset = table[table.segment_type == view].sort_values("ensemble", ascending=False)
layout.metrics([
    ("Forecast vacancies, this view", f"{subset.ensemble.sum():,.0f}",
     "Sum of the market forecasts. Never add the two views together."),
    ("Largest market", subset.segment.iloc[0]),
    ("Its forecast", f"{subset.ensemble.iloc[0]:,.0f}"),
])
charts.bars(subset.segment, subset.ensemble, x_title="Combined forecast (vacancies)")
layout.table(subset.drop(columns=["segment_type", "date"])
             .rename(columns={"segment": "Market", **data.MODELS}).round(1),
             f"next_day_{view}.csv")

st.subheader("One market")
segment = st.selectbox("Market", subset.segment.tolist())
row = subset[subset.segment == segment].iloc[0]
every = data.read_csv("ensemble/test_metrics.csv")
score = every[(every.segment_type == view) & (every.segment == segment)].set_index("model")

panel = data.demand_counts()
recent = panel[(panel.segment_type == view) & (panel.segment == segment)].tail(
    st.slider("Days of history", 30, 180, 60, 10))
charts.lines([
    {"x": recent.date, "y": recent.vacancies, "name": "Actual",
     "color": charts.palette()["ink"]},
    {"x": [pd.Timestamp(meta.forecast_date)], "y": [row.ensemble], "name": "Forecast",
     "mode": "markers", "color": charts.model_color("ensemble")},
], y_title="Vacancies", height=380)
st.dataframe(pd.DataFrame({
    "Model": list(data.MODELS.values()),
    "Forecast": [round(row[key], 1) for key in data.MODELS],
    "Test MAE": [round(score.mae[key], 1) for key in data.MODELS],
}), width="stretch", hide_index=True)
st.caption("Test MAE is this model's average miss in this market over July to "
           "November 2026. It is a guide to the error, not a prediction interval.")
