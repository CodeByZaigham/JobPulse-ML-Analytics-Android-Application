"""Profile of the raw export before anything was changed."""
import streamlit as st

from jobpulse_ui import charts, data, layout

profile = data.read_csv("data_quality/column_profile.csv")
sources = data.read_csv("data_quality/missingness_by_source.csv")
totals = data.read_json("reports/cleaning/cleaning_summary.json")

layout.header("Data quality",
              "Every raw column, profiled before cleaning (src/quality/profile.py).")
layout.metrics([
    ("Rows", f"{totals['rows_in']:,}"),
    ("Columns", f"{len(profile)}"),
    ("Complete columns", int((profile.missing_pct == 0).sum())),
    ("Over half empty", int((profile.missing_pct > 50).sum())),
    ("Constant or empty", int(profile.constant_or_empty.sum()),
     "One distinct value at most, so they carry no information"),
])

overview, by_source, columns = st.tabs(["Missing values", "By posting source", "All columns"])

with overview:
    threshold = st.slider("Show columns missing at least (%)", 0, 100, 10, 5)
    shown = profile[profile.missing_pct >= threshold].sort_values("missing_pct", ascending=False)
    if shown.empty:
        st.info("No column is missing that much.")
    else:
        charts.bars(shown.column, shown.missing_pct, fmt=".1f", suffix="%",
                    x_title="Rows with no value (%)")

with by_source:
    st.write("External postings are gathered from other job sites and often leave out "
             "requirements and schedules. A blank field means unknown, not *no*.")
    gap = sources.assign(gap=(sources.missing_pct_external - sources.missing_pct_internal).abs())
    count = st.slider("Columns with the largest difference", 5, 30, 12)
    top = gap.nlargest(count, "gap")
    charts.columns(top.column, [("Internal postings", top.missing_pct_internal, None),
                                ("External postings", top.missing_pct_external, None)],
                   y_title="Missing (%)", fmt=".1f", height=420)
    layout.table_view(sources, "missingness_by_source.csv")

with columns:
    search = st.text_input("Find a column", placeholder="salary")
    matches = profile[profile.column.str.contains(search.strip().lower(), regex=False)]
    layout.table(matches, "column_profile.csv", column_config={
        "missing_pct": st.column_config.ProgressColumn("missing %", min_value=0, max_value=100,
                                                       format="%.2f"),
        "missing_count": st.column_config.NumberColumn(format="localized"),
        "distinct_values": st.column_config.NumberColumn(format="localized")})
