"""What cleaning changed, the rules it follows, and the rules applied to your input."""
from datetime import date

import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, layout
from src.cleaning.pipeline import clean_chunk
from src.config import (ANNUAL_FACTOR, MISSING_TOKENS, SALARY_OUTLIER_BAND,
                        SALARY_PLAUSIBLE_RANGE, WEEKLY_HOURS_RANGE)
from src.data.loader import standardise_columns

summary = data.read_json("reports/cleaning/cleaning_summary.json")
audit = data.read_csv("cleaning/monthly_audit.csv")

layout.header("Cleaning", "Preprocessing of the full export (src/cleaning/).")
layout.metrics([
    ("Rows in", f"{summary['rows_in']:,}"),
    ("Duplicates removed",
     f"{summary['removed_duplicate_ids'] + summary['removed_duplicate_content']:,}",
     "Same snapshot ID, or every other raw field identical"),
    ("Rows kept", f"{summary['rows_out']:,}"),
    ("Rows without an ID", f"{summary['missing_snapshot_ids']:,}",
     "Kept: a blank ID is not treated as a duplicate"),
    ("Columns out", summary["columns_out"]),
])

monthly, salary, rules, try_it = st.tabs(
    ["Month by month", "Salary outcomes", "Rules", "Clean one posting"])

with monthly:
    st.markdown("**Raw rows and retained postings**")
    charts.lines([{"x": audit.month, "y": audit.raw, "name": "Raw rows"},
                  {"x": audit.month, "y": audit.postings, "name": "Retained postings"}],
                 y_title="Rows")
    left, right = st.columns(2)
    with left:
        st.markdown("**Duplicate content removed**")
        charts.columns(audit.month, [("Removed", audit.removed_content, None)])
    with right:
        st.markdown("**Rows with a blank snapshot ID**")
        charts.columns(audit.month, [("Blank ID", audit.missing_ids, None)])
    layout.table_view(audit, "monthly_audit.csv")

with salary:
    meanings = {"ok": "Stated period kept", "missing": "No amount given",
                "period_corrected": "Period replaced", "period_inferred": "Period filled in",
                "unresolved": "Period unclear, not annualised"}
    status = pd.Series(summary["salary_status"]).sort_values(ascending=False)
    charts.bars([meanings.get(name, name) for name in status.index], status.values,
                x_title="Postings")
    st.caption("Unresolved and missing salaries still count towards postings and vacancies.")

with rules:
    st.markdown("**Plausible pay per period.** A stated period is kept when both amounts fit. "
                "Otherwise hourly or annual pay is inferred only if exactly one period fits.")
    st.dataframe(pd.DataFrame(
        [(period, low, high, ANNUAL_FACTOR[period])
         for period, (low, high) in SALARY_PLAUSIBLE_RANGE.items()],
        columns=["Period", "Lowest (CAD)", "Highest (CAD)", "Multiplier to a year"]),
        width="stretch", hide_index=True)
    low, high = SALARY_OUTLIER_BAND
    st.markdown(f"""
- Annual pay outside **${low:,} to ${high:,}** is flagged as an outlier and kept.
- Weekly hours outside **{WEEKLY_HOURS_RANGE[0]} to {WEEKLY_HOURS_RANGE[1]}** are treated as
  typing errors.
- These spellings all mean *no information*: {", ".join(f"`{t or '(blank)'}`" for t in sorted(MISSING_TOKENS))}.
- NOC codes get back the leading zeros that spreadsheets remove.
""")
    st.markdown("**Columns dropped because they never vary**")
    st.write(", ".join(f"`{name}`" for name in summary["dropped_constant_or_empty_columns"]))

with try_it:
    st.write("Type a posting the way it might appear in the export. It goes through the same "
             "`clean_chunk` function as the real data.")
    with st.form("posting"):
        a, b, c = st.columns(3)
        title = a.text_input("Job title", "  Line   COOK ")
        province = b.text_input("Province", "quebec")
        city = c.text_input("City", "LAVAL")
        postal = a.text_input("Postal code", "h7a 1b2")
        noc = b.text_input("NOC 2021 code", "63200")
        posted = c.date_input("First posting date", date(2026, 3, 2))
        vacancies = a.text_input("Vacancy count", "2")
        period = b.selectbox("Salary period", ["Hour", "Day", "Week", "Bi-weekly", "Month",
                                               "Year", "NA"], index=5)
        minimum = c.text_input("Salary minimum", "18")
        maximum = a.text_input("Salary maximum", "21")
        hours_period = b.selectbox("Hours period", ["Week", "Bi-weekly", "Month", "Year", "NA"],
                                   index=1)
        hours = c.text_input("Hours", "70")
        submitted = st.form_submit_button("Clean this posting", type="primary")
    if submitted:
        raw = {"WIC Job Location Snapshot ID": "1", "Job Title": title,
               "Province/Territory": province, "City": city,
               "Work Location Postal Code": postal, "NOC21 Code": noc,
               "First Posting Date": posted.isoformat(), "Vacancy Count": vacancies,
               "Salary Per": period, "Salary Minimum": minimum, "Salary Maximum": maximum,
               "Hours Per": hours_period, "Hours Minimum": hours, "Hours Maximum": hours}
        cleaned = clean_chunk(standardise_columns(pd.DataFrame([raw]))).iloc[0]
        fields = ["job_title", "province", "city", "postal_code", "postal_province_mismatch",
                  "noc21_code", "first_posting_date", "vacancy_count", "salary_per",
                  "salary_status", "annual_salary_min", "annual_salary_max",
                  "annual_salary_mid", "hourly_salary_mid", "salary_outlier",
                  "weekly_hours_min", "weekly_hours_max"]

        def text(value):
            if pd.isna(value):
                return "(unknown)"
            if isinstance(value, pd.Timestamp):
                return f"{value:%Y-%m-%d}"
            return f"{value:,.2f}" if isinstance(value, float) else str(value)

        st.dataframe(pd.DataFrame({"Field": fields,
                                   "After cleaning": [text(cleaned[f]) for f in fields]}),
                     width="stretch", hide_index=True)
