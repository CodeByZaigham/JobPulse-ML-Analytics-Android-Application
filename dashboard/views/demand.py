"""Slice daily demand by market, period and measure."""
import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, layout

INTERVALS = {"Daily": "D", "Weekly": "W-MON", "Monthly": "MS"}
LIMIT = 6


def slot_colors(view: str, chosen: list[str]) -> dict:
    """Give each selected market a colour that it keeps while it stays selected."""
    slots = st.session_state.setdefault(f"slots-{view}", {})
    for name in [n for n in slots if n not in chosen]:
        del slots[name]
    for name in chosen:
        if name not in slots:
            slots[name] = min(set(range(LIMIT)) - set(slots.values()))
    return {name: charts.color(slots[name]) for name in chosen}


panel = data.demand_counts()
layout.header("Demand explorer", "Daily postings and vacancies for the 24 forecast markets.")

a, b, c = st.columns([1, 2, 1])
view = a.selectbox("View", list(data.VIEWS), format_func=data.VIEWS.get)
names = (panel[panel.segment_type == view].groupby("segment").vacancies.sum()
         .sort_values(ascending=False).index.tolist())
chosen = b.multiselect("Markets", names, default=names[:3], max_selections=LIMIT,
                       key=f"markets-{view}")
measure = c.selectbox("Measure", ["vacancies", "postings"], format_func=str.title)

a, b, c = st.columns([1, 2, 1])
interval = a.selectbox("Interval", list(INTERVALS))
first, last = panel.date.min().date(), panel.date.max().date()
start, end = b.slider("Dates", first, last, (first, last), format="DD MMM YYYY")
smooth = c.toggle("7-day average", value=True, disabled=interval != "Daily",
                  help="Turn off to see each day, including single-day hiring spikes")
log = c.toggle("Log scale", value=False, help="Makes normal days readable next to spikes")

if not chosen:
    st.info("Choose at least one market.")
    st.stop()

subset = panel[(panel.segment_type == view) & panel.segment.isin(chosen)
               & panel.date.between(pd.Timestamp(start), pd.Timestamp(end))]
daily = subset.pivot(index="date", columns="segment", values=measure)
if interval == "Daily":
    shown = daily.rolling(7, min_periods=1).mean() if smooth else daily
else:
    shown = daily.resample(INTERVALS[interval], label="left", closed="left").sum()

tones = slot_colors(view, chosen)
charts.lines([{"x": shown.index, "y": shown[name], "name": name, "color": tones[name]}
              for name in chosen], y_title=measure.title(), log=log, height=420)
if interval != "Daily":
    st.caption("The first and last periods may be incomplete.")

summary = pd.DataFrame({
    "Market": chosen,
    "Total": [daily[n].sum() for n in chosen],
    "Daily average": [round(daily[n].mean(), 1) for n in chosen],
    "Daily median": [daily[n].median() for n in chosen],
    "Highest day": [int(daily[n].max()) for n in chosen],
    "Date of highest": [daily[n].idxmax().date() for n in chosen],
})
st.dataframe(summary, width="stretch", hide_index=True, column_config={
    name: st.column_config.NumberColumn(format="localized")
    for name in ("Total", "Daily average", "Daily median", "Highest day")})
st.download_button("Download the plotted series (CSV)", shown.to_csv(),
                   file_name=f"{measure}_{view}_{interval.lower()}.csv", mime="text/csv")
