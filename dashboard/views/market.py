"""Where the jobs are, who hires, and on what terms."""
import streamlit as st

from jobpulse_ui import charts, data, layout

provinces = data.read_csv("eda/tables/demand_by_province.csv")
occupations = data.read_csv("eda/tables/demand_by_occupation.csv")
cities = data.read_csv("eda/tables/top_cities.csv")

layout.header("Job market", "Descriptive analysis of demand (src/eda/market_analysis.py).")

place, job, when, terms = st.tabs(
    ["Places", "Occupations", "Weekdays", "Contracts and schedules"])

with place:
    measure = st.segmented_control("Measure", ["vacancies", "postings"], default="vacancies",
                                   format_func=str.title, required=True)
    ranked = provinces.sort_values(measure, ascending=False)
    st.markdown(f"**{measure.title()} by province and territory**")
    charts.bars(ranked.province, ranked[measure])
    share = ranked[measure].head(3).sum() / ranked[measure].sum()
    st.caption(f"The three largest hold {share:.1%} of {measure}. Postings without a province "
               "are left out here.")
    layout.table_view(ranked, "demand_by_province.csv")
    st.markdown("**15 cities with the most postings**")
    charts.bars(cities.city, cities.postings)

with job:
    left, right = st.columns(2)
    order = left.selectbox("Rank by", ["vacancies", "postings", "median_salary"],
                           format_func=lambda v: v.replace("_", " ").title())
    count = right.slider("Number of occupations", 5, 40, 15)
    top = occupations.dropna(subset=[order]).nlargest(count, order)
    if order == "median_salary":
        st.caption("Occupations with very few postings can top a salary ranking. "
                   "Check the posting count in the table.")
        charts.bars(top.noc21_name, top[order], prefix="$")
    else:
        charts.bars(top.noc21_name, top[order])
    search = st.text_input("Find an occupation", placeholder="nurse")
    matches = occupations[occupations.noc21_name.str.contains(search.strip(), case=False,
                                                              regex=False)]
    layout.table(matches, "demand_by_occupation.csv", column_config={
        "postings": st.column_config.NumberColumn(format="localized"),
        "vacancies": st.column_config.NumberColumn(format="localized"),
        "median_salary": st.column_config.NumberColumn("median salary (CAD)",
                                                       format="localized")})

with when:
    daily = data.national_daily()
    weekday = daily.groupby(daily.date.dt.day_of_week)[["postings", "vacancies"]].mean()
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    left, right = st.columns(2)
    with left:
        st.markdown("**Average postings per day**")
        charts.columns(names, [("Postings", weekday.postings, None)])
    with right:
        st.markdown("**Average vacancies per day**")
        charts.columns(names, [("Vacancies", weekday.vacancies, None)])

with terms:
    left, right = st.columns(2)
    for column, name, label in ((left, "employment_type", "Employment type"),
                                (right, "employment_term", "Employment term")):
        share = data.read_csv(f"eda/tables/share_{name}.csv")
        with column:
            st.markdown(f"**{label}**")
            charts.bars(share[name], share.percent, fmt=".1f", suffix="%", height=240)
    st.caption("Shares are of the postings that state the field.")
    flags = data.read_csv("eda/tables/schedule_flags.csv", index_col=0).reset_index()
    flags.columns = ["condition", "percent"]
    st.markdown("**Schedule conditions**")
    charts.bars(flags.condition.str.replace("term_", "").str.title(), flags.percent,
                fmt=".1f", suffix="%")
