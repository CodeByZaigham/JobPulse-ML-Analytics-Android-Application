"""Shape, completeness and numeric summaries of the engineered table."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.eda.style import BLUE, ORANGE, save

NUMERIC = ["vacancy_count", "annual_salary_mid", "hourly_salary_mid", "salary_range_pct",
           "weekly_hours_mid", "experience_years", "education_level", "days_until_start",
           "term_duration_days", "posting_completeness"]
MISSING_FIELDS = ["education", "experience", "naics_industry", "official_language",
                  "employment_term", "employment_type", "postal_code", "city",
                  "weekly_hours_mid", "term_start_date", "noc21_code", "annual_salary_mid"]


def run(frame: pd.DataFrame, figures, tables) -> dict:
    numeric = [c for c in NUMERIC if c in frame.columns]
    summary = frame[numeric].astype("float64").describe(percentiles=[.01, .25, .5, .75, .99]).T
    summary["skew"] = frame[numeric].astype("float64").skew()
    summary.round(3).to_csv(tables / "numeric_summary.csv")

    fields = [c for c in MISSING_FIELDS if c in frame.columns]
    external = frame["is_external"].fillna(False).astype(bool)
    missing = pd.DataFrame({
        "internal": frame.loc[~external, fields].isna().mean() * 100,
        "external": frame.loc[external, fields].isna().mean() * 100,
    }).sort_values("external", ascending=False)
    missing.round(2).to_csv(tables / "missingness_by_source.csv")

    fig, ax = plt.subplots(figsize=(9, 6))
    positions = np.arange(len(missing))
    ax.barh(positions - 0.2, missing["internal"], height=0.36, color=BLUE, label="Internal postings")
    ax.barh(positions + 0.2, missing["external"], height=0.36, color=ORANGE, label="External postings")
    ax.set_yticks(positions, missing.index)
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of postings where the field is empty")
    ax.set_title("Missing data depends on where the posting came from")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower right")
    save(fig, figures, "01_missingness_by_source")

    return {
        "rows": len(frame), "columns": frame.shape[1],
        "external_share": float(external.mean()),
        "first_date": str(frame["first_posting_date"].min().date()),
        "last_date": str(frame["first_posting_date"].max().date()),
        "total_vacancies": int(frame["vacancy_count"].sum()),
    }
