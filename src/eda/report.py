"""Write the findings and chart links from the EDA calculations."""
from pathlib import Path


def _money(pair) -> str:
    return f"{pair[0]} (${pair[1]:,.0f})"


def _p_value(p):
    return "<0.001" if p < .001 else f"{p:.3f}"


def write_report(path: Path, overview, salary, market, relations) -> None:
    lines = [
        "# Canada Job Bank postings", "",
        f"From {overview['first_date']} through {overview['last_date']}, "
        f"{overview['rows']:,} postings advertised **{overview['total_vacancies']:,} vacancies**. "
        f"Each posting can advertise multiple openings. The table contains "
        f"{overview['columns']} columns after feature engineering.", "",
        "## Demand", "",
        f"- The median day had {market['median_daily_vacancies']:,.0f} vacancies. "
        f"The highest count was {market['peak_vacancies']:,} on {market['peak_date']}.",
        f"- Across {market['days_covered']:,} calendar days, employers posted an average of "
        f"{market['mean_daily_postings']:,.0f} listings per day. "
        f"{market['weekend_posting_share']:.1%} appeared on weekends.",
        f"- {market['busiest_province'][0]} accounted for {market['busiest_province'][1]:.1%} "
        f"of postings. The three busiest provinces accounted for {market['top_3_province_share']:.1%}.",
        f"- {market['top_city'][0]} led cities with {market['top_city'][1]:,} postings.",
        f"- Among identified occupations, {market['top_occupation_by_vacancies'][0]} "
        f"had the most vacancies ({market['top_occupation_by_vacancies'][1]:,}).",
        f"- {market['full_time_share']:.1%} of postings that stated a work type were full time.", "",
    ]

    def charts(*names):
        for name in names:
            if (path.parent / "figures" / f"{name}.png").exists():
                lines.extend([f"![{name[3:].replace('_', ' ')}](figures/{name}.png)", ""])

    charts("16_daily_vacancies", "11_postings_over_time", "08_demand_by_province",
           "09_top_cities", "10_top_occupations",
           "12_employment_terms", "13_schedule_conditions")
    lines += ["## Missing information", "",
              f"External sources supplied {overview['external_share']:.1%} of listings. "
              "They often omit requirements and schedules. A missing requirement does not mean "
              "the employer waived it. Province totals exclude records without a province.", ""]
    charts("01_missingness_by_source")
    lines += [
        "## Advertised pay", "",
        "These figures use annualized full-time equivalents in Canadian dollars. "
        "Hourly rates assume 2,080 hours per year. Missing and unresolved amounts are excluded.", "",
        f"- Median pay was **${salary['median_salary']:,.0f}**. The middle half ranged from "
        f"${salary['p25']:,.0f} to ${salary['p75']:,.0f}.",
        f"- Salary skewness was {salary['skew']:.1f}. The analysis kept "
        f"{salary['outliers']:,} flagged outliers.",
    ]
    if salary["top_province"]:
        lines.append(f"- Provincial and territorial medians ranged from {_money(salary['low_province'])} "
                     f"to {_money(salary['top_province'])}.")
    if salary["top_occupation"]:
        lines.append(f"- Occupational group medians ranged from {_money(salary['low_occupation'])} "
                     f"to {_money(salary['top_occupation'])}.")
    lines.append("")
    charts("02_salary_distribution", "03_salary_by_province", "04_salary_by_occupation",
           "05_salary_by_teer", "06_salary_by_requirements", "07_salary_province_occupation")
    lines += ["### Salary differences across groups", "",
              "| Test | Factor | p-value | Effect size |", "|---|---|---|---|"]
    lines += [f"| {t['test']} | {t['factor']} | {_p_value(t['p_value'])} | "
              f"{t['effect_size']:.3f} ({t['effect']}) |" for t in salary["tests"]]
    lines += ["", "With millions of postings, small differences can yield tiny p-values. "
              "Use effect sizes to judge the size of each association. These comparisons cannot "
              "establish what caused the differences.", "",
              "## Relationships", "", "Strongest numeric correlations with pay (Spearman)", ""]
    lines += [f"- `{name}` {value:+.2f}" for name, value in relations["salary_correlations"]]
    lines += ["", "Strongest categorical associations (Cramér’s V)", ""]
    lines += [f"- `{a}` and `{b}` {value:.2f}" for a, b, value in relations["strongest_categorical"]]
    lines.append("")
    charts("14_correlation_numeric", "15_association_categorical")
    lines += ["## Forecasting considerations", "",
              "- A vacancy belongs to both a location and an occupation when both are known. "
              "Summing the two views would count it twice.",
              "- Keep each segment’s history separate. Only use information available before "
              "the day being predicted, plus known calendar information.",
              "- Full-export rankings, salary comparisons and market shares are descriptive. "
              "Exclude them from time-based forecasts.",
              "- A short history limits how reliably yearly patterns can be estimated.", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
