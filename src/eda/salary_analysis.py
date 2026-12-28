"""How pay differs by place, occupation, requirements and contract."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src.eda.style import BLUE, INK, SEQUENTIAL, horizontal_bars, save, shorten
from src.features.job_features import EDUCATION_LEVELS, EXPERIENCE_YEARS

MIN_N = 10
SALARY = "annual_salary_mid"
# The official education names are too long, and too alike, to read on an axis
EDUCATION_SHORT = dict(zip(EDUCATION_LEVELS, [
    "No certificate or diploma", "High school", "Other trades certificate",
    "Registered apprenticeship", "College, under 1 year", "College / CEGEP",
    "College, 1 to 2 years", "Bachelor's", "Master's", "Medicine / dentistry / vet", "Doctorate",
]))


def group_table(frame, by) -> pd.DataFrame:
    """Median and quartiles of annual salary per group, ignoring very small groups."""
    grouped = frame[[by, SALARY]].dropna(subset=[SALARY]).groupby(by, observed=True)[SALARY]
    table = pd.DataFrame({"postings": grouped.size(), "p25": grouped.quantile(.25),
                          "median": grouped.median(), "p75": grouped.quantile(.75)})
    return table[table["postings"] >= MIN_N].sort_values("median", ascending=False)


def _median_bars(ax, table, title):
    labels = [f"{shorten(i, 36)} (n={n:,})" for i, n in zip(table.index, table["postings"])]
    horizontal_bars(ax, labels, table["median"], fmt="${:,.0f}", title=title,
                    xlabel="Median annual salary (CAD, full-time equivalent)")


def _distribution(frame, figures):
    salary = frame[SALARY].dropna()
    cap = salary.quantile(.99)
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.2))
    left.hist(salary.clip(upper=cap), bins=50, color=BLUE, edgecolor="white", linewidth=0.5)
    left.axvline(salary.median(), color=INK, linewidth=1, linestyle="--")
    left.annotate(f"median ${salary.median():,.0f}", (salary.median(), left.get_ylim()[1] * .92),
                  xytext=(6, 0), textcoords="offset points", color=INK, fontsize=9)
    left.set_title("Annual salary is right-skewed")
    left.set_xlabel("CAD (values above the 99th percentile piled into the last bar)")
    left.set_ylabel("Postings")
    left.xaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k")
    right.hist(np.log10(salary), bins=50, color=BLUE, edgecolor="white", linewidth=0.5)
    right.set_title("The same values on a log scale")
    right.set_xlabel("log10(annual salary)")
    for ax in (left, right):
        ax.grid(axis="y")
    fig.tight_layout()
    save(fig, figures, "02_salary_distribution")


def _single_chart(frame, figures, tables, column, title, name):
    table = group_table(frame, column)
    table.round(0).to_csv(tables / f"salary_by_{column}.csv")
    if table.empty:
        return table
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(table) + 1.4))
    _median_bars(ax, table, title)
    save(fig, figures, name)
    return table


def _teer_boxes(frame, figures, tables):
    table = group_table(frame, "noc_teer").sort_index()
    table.round(0).to_csv(tables / "salary_by_noc_teer.csv")
    if table.empty:
        return
    data = [frame.loc[frame["noc_teer"] == level, SALARY].dropna().to_numpy() for level in table.index]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    boxes = ax.boxplot(data, showfliers=False, patch_artist=True, widths=0.6,
                       tick_labels=[f"TEER {i}\nn={n:,}" for i, n in zip(table.index, table["postings"])])
    for box in boxes["boxes"]:
        box.set(facecolor=BLUE, alpha=0.35, edgecolor=BLUE)
    for line in boxes["medians"]:
        line.set(color=INK, linewidth=1.5)
    ax.set_title("Pay by TEER level (0 = management, 5 = no formal education)")
    ax.set_ylabel("Annual salary (CAD), outliers hidden")
    ax.yaxis.set_major_formatter(lambda v, _: f"${v/1000:,.0f}k")
    ax.grid(axis="y")
    save(fig, figures, "05_salary_by_teer")


def _requirements(frame, figures, tables):
    """Education and experience in their natural order, not sorted by pay."""
    parts = []
    for column, order in (("education", EDUCATION_LEVELS), ("experience", EXPERIENCE_YEARS)):
        table = group_table(frame, column)
        table = table.loc[sorted(table.index, key=lambda label: order.get(label, np.inf))]
        table.round(0).to_csv(tables / f"salary_by_{column}.csv")
        if column == "education":
            table = table.rename(index=EDUCATION_SHORT)
        parts.append((column, table))
    if any(t.empty for _, t in parts):
        return
    fig, axes = plt.subplots(2, 1, figsize=(9, 8), height_ratios=[len(t) for _, t in parts])
    for ax, (column, table) in zip(axes, parts):
        _median_bars(ax, table, f"Median salary by required {column} (lowest to highest)")
    fig.tight_layout()
    save(fig, figures, "06_salary_by_requirements")


def _province_by_occupation(frame, figures, tables):
    data = frame.loc[frame["noc_broad_name"] != "Not classified",
                     ["province", "noc_broad_name", SALARY]]
    groups = data.groupby(["province", "noc_broad_name"], observed=True)[SALARY]
    medians = groups.median().where(groups.count() >= MIN_N).unstack()
    medians = medians.dropna(how="all").dropna(axis=1, how="all")
    medians.round(0).to_csv(tables / "median_salary_province_by_occupation.csv")
    if medians.empty:
        return
    fig, ax = plt.subplots(figsize=(11, 0.45 * len(medians) + 3))
    values = medians.to_numpy(dtype=float)
    top = np.nanpercentile(values, 95)
    image = ax.imshow(values, cmap=SEQUENTIAL, aspect="auto", vmax=top)
    ax.set_xticks(range(medians.shape[1]), [shorten(c, 34) for c in medians.columns], rotation=40, ha="right")
    ax.set_yticks(range(len(medians)), medians.index)
    for (row, column), value in np.ndenumerate(values):
        if not np.isnan(value):
            dark = value > values[~np.isnan(values)].min() + 0.55 * (top - values[~np.isnan(values)].min())
            ax.text(column, row, f"{value/1000:.0f}k", ha="center", va="center", fontsize=8,
                    color="white" if dark else INK)
    ax.set_title(f"Median salary by province and occupation (blank = fewer than {MIN_N} postings)")
    fig.colorbar(image, ax=ax, shrink=0.8, format=lambda v, _: f"${v/1000:.0f}k")
    save(fig, figures, "07_salary_province_occupation")


def _tests(frame) -> list[dict]:
    """Non-parametric tests, because salary is skewed. Effect size matters more than p."""
    results = []
    factors = ["province", "noc_broad_name", "noc_teer", "employment_term"]
    data = frame[[*factors, "is_external", SALARY]].dropna(subset=[SALARY])
    for column in factors:
        groups = [g.to_numpy() for _, g in data.groupby(column, observed=True)[SALARY] if len(g) >= MIN_N]
        if len(groups) > 1:
            h, p = stats.kruskal(*groups)
            results.append({"test": "Kruskal-Wallis", "factor": column, "statistic": h, "p_value": p,
                            "effect_size": h / (sum(map(len, groups)) - 1), "effect": "epsilon squared"})
    external = data["is_external"].fillna(False).astype(bool)
    a, b = data.loc[external, SALARY], data.loc[~external, SALARY]
    if len(a) >= MIN_N and len(b) >= MIN_N:
        u, p = stats.mannwhitneyu(a, b)
        results.append({"test": "Mann-Whitney U", "factor": "external vs internal", "statistic": u,
                        "p_value": p, "effect_size": 2 * u / (len(a) * len(b)) - 1, "effect": "rank-biserial"})
    return results


def run(frame: pd.DataFrame, figures, tables) -> dict:
    _distribution(frame, figures)
    province = _single_chart(frame, figures, tables, "province",
                             "Median salary by province", "03_salary_by_province")
    occupation = _single_chart(frame, figures, tables, "noc_broad_name",
                               "Median salary by occupational category", "04_salary_by_occupation")
    _teer_boxes(frame, figures, tables)
    _requirements(frame, figures, tables)
    _province_by_occupation(frame, figures, tables)
    tests = _tests(frame)
    pd.DataFrame(tests).to_csv(tables / "statistical_tests.csv", index=False)

    salary = frame[SALARY].dropna()
    return {
        "median_salary": float(salary.median()), "p25": float(salary.quantile(.25)),
        "p75": float(salary.quantile(.75)), "skew": float(salary.skew()),
        "outliers": int(frame["salary_outlier"].sum()),
        "top_province": (province.index[0], float(province["median"].iloc[0])) if len(province) else None,
        "low_province": (province.index[-1], float(province["median"].iloc[-1])) if len(province) else None,
        "top_occupation": (occupation.index[0], float(occupation["median"].iloc[0])) if len(occupation) else None,
        "low_occupation": (occupation.index[-1], float(occupation["median"].iloc[-1])) if len(occupation) else None,
        "tests": tests,
    }
