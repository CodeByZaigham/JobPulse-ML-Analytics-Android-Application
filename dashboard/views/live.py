"""Run the published models now, on real history or on a changed copy of it."""
import numpy as np
import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, layout, models

KEYS = ["segment_type", "segment"]
NAMES = {key: data.MODELS[key] for key in ("rf_plus", "lstm_plus", "ensemble")}

layout.header("Run the models",
              "The two updated Random Forest and LSTM components run here, on this machine. "
              "Each forecast only sees days before the one it predicts.")
loaded, meta = models.published()
panel = data.demand_counts()
saved = data.test_rows()

first = (pd.Timestamp(meta["refit_through"]) + pd.Timedelta(days=1)).date()
after_data = (panel.date.max() + pd.Timedelta(days=1)).date()
target = pd.Timestamp(st.date_input("Day to forecast", after_data, min_value=first,
                                    max_value=after_data))
history = panel[panel.date < target]
result = models.next_day(history, loaded, meta)

observed = panel[panel.date == target].set_index(KEYS).vacancies
result = result.join(observed.rename("actual"), on=KEYS)
if target.date() == after_data:
    reference = data.read_csv("ensemble/next_day.csv")
    st.info("This day is after the data ends, so there is no actual count to compare with.")
else:
    reference = saved[saved.date == target]
    error = (result.ensemble - result.actual).abs()
    layout.metrics([
        ("Average miss that day", f"{error.mean():.1f}"),
        ("Median miss", f"{error.median():.1f}"),
        ("Actual vacancies (occupation view)",
         f"{int(result[result.segment_type == 'occupation'].actual.sum()):,}"),
        ("Forecast vacancies (occupation view)",
         f"{result[result.segment_type == 'occupation'].ensemble.sum():,.0f}"),
    ])

merged = result.merge(reference[[*KEYS, "ensemble"]], on=KEYS, suffixes=("", "_saved"))
gap = np.abs(merged.ensemble - merged.ensemble_saved).max()
if len(merged) == len(result) and gap < 0.01:
    st.success(f"These {len(result)} live forecasts match the saved values the API serves "
               f"(largest difference {gap:.5f} vacancies).")
else:
    st.error(f"Live forecasts differ from the saved values by up to {gap:.3f} vacancies.")

shown = result[[*KEYS, *NAMES, "actual"]].replace({"segment_type": {
    "province": "Province", "occupation": "Occupation"}}).rename(
    columns={"segment_type": "View", "segment": "Market", "actual": "Actual", **NAMES})
if shown.Actual.isna().all():
    shown = shown.drop(columns="Actual")
layout.table(shown.round(1), f"live_forecast_{target:%Y-%m-%d}.csv")

st.subheader("What if recent demand had been different?")
st.write("Scale the last few days of one market and rerun the models. This shows how "
         "sensitive the forecast is to its inputs. It is not a prediction of what a policy "
         "or event would cause.")
a, b = st.columns(2)
view = a.selectbox("View", list(data.VIEWS), format_func=data.VIEWS.get)
names = sorted(history.loc[history.segment_type == view, "segment"].unique())
segment = b.selectbox("Market", names, index=names.index("Ontario") if "Ontario" in names else 0)
a, b = st.columns(2)
days = a.slider("Days to change, counting back from the day before", 1, 30, 7)
factor = b.slider("Multiply postings and vacancies by", 0.0, 3.0, 1.5, 0.1)

changed = history.copy()
mask = ((changed.segment_type == view) & (changed.segment == segment)
        & (changed.date >= target - pd.Timedelta(days=days)))
for column in ("postings", "vacancies"):
    changed.loc[mask, column] = (changed.loc[mask, column] * factor).round().astype("int64")
scenario = models.next_day(changed, loaded, meta)


def pick(frame):
    return frame[(frame.segment_type == view) & (frame.segment == segment)].iloc[0]


base_row, new_row = pick(result), pick(scenario)
window = (history.segment_type == view) & (history.segment == segment)
before, after = history[window].tail(30), changed[window].tail(30)
charts.lines([
    {"x": before.date, "y": before.vacancies, "name": "Observed",
     "color": charts.palette()["ink"]},
    {"x": after.date, "y": after.vacancies, "name": "Changed", "dash": "dot",
     "color": charts.color(1)},
], y_title="Vacancies")
st.dataframe(pd.DataFrame({
    "Model": list(NAMES.values()),
    "Observed history": [round(float(base_row[k]), 1) for k in NAMES],
    "Changed history": [round(float(new_row[k]), 1) for k in NAMES],
}), width="stretch", hide_index=True)
st.metric("Change in the combined forecast",
          f"{new_row.ensemble - base_row.ensemble:+,.1f}", border=True)
if view == "occupation":
    st.caption("Occupation postings also make up the national posting count, so this change "
               "can move other markets slightly.")
