"""Where the jobs are, which occupations hire, when postings appear and on what terms."""
import matplotlib.dates
import matplotlib.pyplot as plt
import pandas as pd

from src.data.schema import SCHEDULE_FLAGS
from src.eda.style import BLUE, horizontal_bars, save

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _geography(frame, figures, tables):
    province = (frame.groupby("province", observed=True)
                .agg(postings=("snapshot_id", "size"), vacancies=("vacancy_count", "sum"))
                .sort_values("postings", ascending=False))
    province["vacancies_per_posting"] = province["vacancies"] / province["postings"]
    province.round(2).to_csv(tables / "demand_by_province.csv")
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 5.5), sharey=True)
    horizontal_bars(left, province.index, province["postings"], title="Postings by province")
    horizontal_bars(right, province.index, province["vacancies"], title="Vacancies by province")
    right.invert_yaxis()  # shared axis was flipped twice by the two calls
    fig.tight_layout()
    save(fig, figures, "08_demand_by_province")

    cities = frame["city"].value_counts().head(15)
    cities.rename("postings").to_csv(tables / "top_cities.csv")
    fig, ax = plt.subplots(figsize=(9, 6))
    horizontal_bars(ax, cities.index, cities.values, title="15 cities with the most postings")
    save(fig, figures, "09_top_cities")
    return province, cities


def _occupations(frame, figures, tables):
    occupations = (frame.groupby("noc21_name", observed=True)
                   .agg(postings=("snapshot_id", "size"), vacancies=("vacancy_count", "sum"),
                        median_salary=("annual_salary_mid", "median"))
                   .sort_values("vacancies", ascending=False))
    occupations.round(0).to_csv(tables / "demand_by_occupation.csv")
    top = occupations.head(15)
    fig, ax = plt.subplots(figsize=(10, 6.5))
    horizontal_bars(ax, top.index, top["vacancies"], title="15 occupations with the most vacancies")
    save(fig, figures, "10_top_occupations")
    return occupations


def _timeline(frame, figures, tables):
    daily = frame.groupby("first_posting_date").size().rename("postings")
    daily = daily.reindex(pd.date_range(daily.index.min(), daily.index.max()), fill_value=0)
    daily.rename_axis("date").to_csv(tables / "daily_postings.csv")
    weekday = frame["posting_day_of_week"].value_counts().reindex(range(7), fill_value=0)
    fig, (left, right) = plt.subplots(1, 2, figsize=(13, 4.2), width_ratios=[2.4, 1])
    left.plot(daily.index, daily.values, color=BLUE, linewidth=2)
    left.set_title("Postings per day")
    left.set_ylim(bottom=0)
    left.grid(axis="y")
    locator = matplotlib.dates.AutoDateLocator()
    left.xaxis.set_major_locator(locator)
    left.xaxis.set_major_formatter(matplotlib.dates.ConciseDateFormatter(locator))
    right.bar(WEEKDAYS, weekday.values, color=BLUE, width=0.72)
    right.set_title("By weekday")
    right.grid(axis="y")
    fig.tight_layout()
    save(fig, figures, "11_postings_over_time")
    return daily


def _contracts(frame, figures, tables):
    fig, axes = plt.subplots(2, 1, figsize=(9, 5.5))
    for ax, column, title in ((axes[0], "employment_type", "Employment type"),
                              (axes[1], "employment_term", "Employment term")):
        share = frame[column].value_counts(normalize=True) * 100
        share = share[share > 0]
        share.rename("percent").round(2).to_csv(tables / f"share_{column}.csv")
        horizontal_bars(ax, share.index, share.values, fmt="{:.1f}%",
                        title=f"{title} (share of postings that state it)")
    fig.tight_layout()
    save(fig, figures, "12_employment_terms")


def _schedules(frame, figures, tables):
    flags = [c for c in SCHEDULE_FLAGS if c in frame.columns]
    share = (frame[flags].astype("Float64").mean() * 100).dropna().astype(float).sort_values(ascending=False)
    share.rename("percent_yes").round(2).to_csv(tables / "schedule_flags.csv")
    if share.empty:
        return
    fig, ax = plt.subplots(figsize=(9, 5))
    horizontal_bars(ax, [s.replace("term_", "") for s in share.index], share.values, fmt="{:.1f}%",
                    title="Schedule conditions (share of postings that report them)")
    save(fig, figures, "13_schedule_conditions")


def run(frame: pd.DataFrame, figures, tables) -> dict:
    province, cities = _geography(frame, figures, tables)
    occupations = _occupations(frame, figures, tables)
    daily = _timeline(frame, figures, tables)
    _contracts(frame, figures, tables)
    _schedules(frame, figures, tables)
    return {
        "busiest_province": (province.index[0], float(province["postings"].iloc[0] / len(frame))),
        "top_city": (str(cities.index[0]), int(cities.iloc[0])),
        "top_occupation_by_vacancies": (str(occupations.index[0]), int(occupations["vacancies"].iloc[0])),
        "top_3_province_share": float(province["postings"].head(3).sum() / len(frame)),
        "full_time_share": float(frame["is_full_time"].astype("Float64").mean()),
        "weekend_posting_share": float(frame["is_weekend_posting"].mean()),
        "mean_daily_postings": float(daily.mean()),
        "days_covered": int(len(daily)),
    }
