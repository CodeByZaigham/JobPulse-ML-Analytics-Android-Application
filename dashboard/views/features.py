"""Engineered columns and the inputs the forecasting models receive."""
import pandas as pd
import streamlit as st

from jobpulse_ui import ROOT, charts, data, layout
from src.features.prepare_demand import HISTORY
from src.forecasting.data import windows

summary = data.read_json("reports/features/feature_summary.json")
examples = data.read_json("reports/features/demand_examples.json")

layout.header("Feature engineering", "Posting features and forecast inputs (src/features/).")
layout.metrics([
    ("Postings", f"{summary['rows']:,}"),
    ("Columns after features", summary["columns"]),
    ("Engineered features", summary["engineered_features"]),
    ("Demand panel rows", f"{summary['demand_panel_rows']:,}", "Days x 24 markets"),
    ("Forecast examples", f"{examples['examples']:,}"),
])

inputs, catalogue, engineered = st.tabs(
    ["What a model sees", "Feature catalogue", "Engineered columns"])

with inputs:
    st.markdown("**Chronological split.** Dates never move between the three parts.")
    st.dataframe(pd.DataFrame([{"Split": name.title(), **values}
                               for name, values in examples["splits"].items()]),
                 width="stretch", hide_index=True)
    st.markdown("**One example.** To forecast a day, a model gets the 30 days before it "
                "and the calendar of that day, never anything from the day itself.")
    panel = data.demand_counts()
    left, middle, right = st.columns(3)
    view = left.selectbox("View", list(data.VIEWS), format_func=data.VIEWS.get)
    names = sorted(panel.loc[panel.segment_type == view, "segment"].unique())
    market = middle.selectbox("Market", names,
                              index=names.index("Ontario") if "Ontario" in names else 0)
    first, last = panel.date.min() + pd.Timedelta(days=30), panel.date.max()
    target = pd.Timestamp(right.date_input("Day to forecast", last.date(),
                                           min_value=first.date(), max_value=last.date()))
    series = panel[(panel.segment_type == view) & (panel.segment == market)
                   & (panel.date <= target)].tail(31)
    example = windows(series).iloc[-1]
    history = [example[name] for name in HISTORY]
    charts.columns(series.date.iloc[:-1], [("Vacancies", history, None)], y_title="Vacancies")
    layout.metrics([
        ("Mean of last 7 days", f"{pd.Series(history[-7:]).mean():,.1f}"),
        ("Mean of last 14 days", f"{pd.Series(history[-14:]).mean():,.1f}"),
        ("Std. dev. of last 7 days", f"{pd.Series(history[-7:]).std():,.1f}"),
        (f"Target, {target:%a %d %b %Y}", f"{int(example.vacancies):,}"),
    ])

with catalogue:
    layout.markdown_report(ROOT / "docs" / "feature_catalogue.md")

with engineered:
    excluded = set(summary["salary_derived_columns_exclude_when_predicting_salary"])
    layout.table(pd.DataFrame({
        "Feature": summary["engineered_feature_names"],
        "Derived from salary": [name in excluded for name in summary["engineered_feature_names"]],
    }), "engineered_features.csv")
    st.caption("Salary-derived columns must be left out of any model that predicts salary.")
