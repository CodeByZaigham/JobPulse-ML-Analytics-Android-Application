"""How advertised pay differs by place, occupation and requirements."""
import streamlit as st

from jobpulse_ui import ROOT, charts, data, layout

DIMENSIONS = {"Province": "province", "Occupation group": "noc_broad_name",
              "TEER level": "noc_teer", "Education": "education", "Experience": "experience"}

numeric = data.read_csv("eda/tables/numeric_summary.csv", index_col=0)
pay = numeric.loc["annual_salary_mid"]

layout.header("Salaries", "Annual full-time equivalent pay in CAD. Hourly rates assume "
                          "2,080 hours a year (src/eda/salary_analysis.py).")
layout.metrics([
    ("Postings with salary", f"{pay['count']:,.0f}"),
    ("Median", f"${pay['50%']:,.0f}"),
    ("Middle half", f"${pay['25%'] / 1000:.0f}k–{pay['75%'] / 1000:.0f}k",
     f"25th percentile ${pay['25%']:,.0f}, 75th percentile ${pay['75%']:,.0f}"),
    ("99th percentile", f"${pay['99%']:,.0f}"),
    ("Skewness", f"{pay['skew']:.1f}", "Strongly right skewed, so medians are used"),
])

groups, combined, spread, tests = st.tabs(
    ["By group", "Province x occupation", "Distribution", "Statistical tests"])

with groups:
    label = st.segmented_control("Compare by", list(DIMENSIONS), default="Province",
                                 required=True)
    column = DIMENSIONS[label]
    frame = data.read_csv(f"eda/tables/salary_by_{column}.csv")
    names = frame[column].astype(str)
    if column == "noc_teer":
        names = "TEER " + names
        st.caption("TEER 0 is management and TEER 5 needs no formal education.")
    charts.ranges(names, frame.p25, frame["median"], frame.p75,
                  x_title="Median (dot) and middle half (bar), CAD")
    layout.table_view(frame, f"salary_by_{column}.csv")

with combined:
    grid = data.read_csv("eda/tables/median_salary_province_by_occupation.csv", index_col=0)
    charts.heatmap(grid.values, grid.columns, grid.index, fmt=",.0f", text=False, height=560)
    st.caption("Median annual salary. Darker is higher. Hover a cell for the figure.")
    layout.table_view(grid, "median_salary_province_by_occupation.csv", hide_index=False)

with spread:
    st.image(str(ROOT / "reports/eda/figures/02_salary_distribution.png"))
    st.markdown("**Numeric columns**")
    layout.table(numeric, "numeric_summary.csv", hide_index=False)

with tests:
    results = data.read_csv("eda/tables/statistical_tests.csv")
    st.write("Salary is skewed, so rank-based tests are used. With millions of rows nearly any "
             "difference has a tiny p-value, so read the **effect size**.")
    charts.bars(results.factor, results.effect_size, fmt=".3f", x_title="Effect size",
                height=260)
    layout.table(results, "statistical_tests.csv")
    st.caption("These describe associations. They do not show what causes pay differences.")
