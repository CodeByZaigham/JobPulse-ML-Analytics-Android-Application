"""Which variables move together: Spearman for numbers, Cramér's V for categories."""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src.eda.style import DIVERGING, INK, SEQUENTIAL, save

NUMERIC = ["annual_salary_mid", "salary_range_pct", "vacancy_count", "weekly_hours_mid",
           "education_level", "experience_years", "noc_teer", "schedule_option_count",
           "unsocial_hours_score", "is_rural", "city_posting_share", "posting_completeness"]
CATEGORICAL = ["province", "noc_broad_name", "noc_teer", "employment_type", "employment_term",
               "official_language", "education", "experience", "salary_band", "is_external"]


def cramers_v(a: pd.Series, b: pd.Series) -> float:
    """Bias-corrected Cramér's V: 0 = independent, 1 = one fully determines the other."""
    table = pd.crosstab(a, b)
    table = table.loc[table.sum(axis=1) > 0, table.sum(axis=0) > 0]
    n, (rows, columns) = table.to_numpy().sum(), table.shape
    if rows < 2 or columns < 2:
        return np.nan
    chi2 = stats.chi2_contingency(table, correction=False)[0]
    phi2 = max(0.0, chi2 / n - (rows - 1) * (columns - 1) / (n - 1))
    rows_c = rows - (rows - 1) ** 2 / (n - 1)
    columns_c = columns - (columns - 1) ** 2 / (n - 1)
    return float(np.sqrt(phi2 / min(rows_c - 1, columns_c - 1)))


def _heatmap(matrix, cmap, low, high, title, figures, name):
    fig, ax = plt.subplots(figsize=(10, 8.5))
    values = matrix.to_numpy(dtype=float)
    image = ax.imshow(values, cmap=cmap, vmin=low, vmax=high)
    ax.set_xticks(range(len(matrix)), matrix.columns, rotation=45, ha="right")
    ax.set_yticks(range(len(matrix)), matrix.index)
    for (row, column), value in np.ndenumerate(values):
        if not np.isnan(value):
            strong = abs(value) > 0.6 * high
            ax.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if strong else INK)
    ax.set_title(title)
    fig.colorbar(image, ax=ax, shrink=0.75)
    save(fig, figures, name)


def _strongest(matrix: pd.DataFrame, count: int = 6) -> list:
    upper = matrix.where(np.triu(np.ones(matrix.shape, dtype=bool), k=1)).stack()
    order = upper.abs().sort_values(ascending=False).head(count).index
    return [(a, b, float(upper[(a, b)])) for a, b in order]


def run(frame: pd.DataFrame, figures, tables) -> dict:
    numeric = [c for c in NUMERIC if c in frame.columns]
    spearman = frame[numeric].astype("float64").corr(method="spearman", min_periods=30)
    spearman.round(3).to_csv(tables / "spearman_correlation.csv")
    _heatmap(spearman, DIVERGING, -1, 1, "Spearman correlation of numeric features",
             figures, "14_correlation_numeric")

    categorical = [c for c in CATEGORICAL if c in frame.columns]
    association = pd.DataFrame(1.0, index=categorical, columns=categorical)
    for i, first in enumerate(categorical):
        for second in categorical[i + 1:]:
            association.loc[first, second] = association.loc[second, first] = cramers_v(
                frame[first], frame[second])
    association.round(3).to_csv(tables / "cramers_v.csv")
    _heatmap(association, SEQUENTIAL, 0, 1, "Association between categorical features (Cramér's V)",
             figures, "15_association_categorical")

    salary = spearman["annual_salary_mid"].drop("annual_salary_mid").dropna()
    return {
        "salary_correlations": [(k, float(v)) for k, v in
                                salary.reindex(salary.abs().sort_values(ascending=False).index).head(5).items()],
        "strongest_numeric": _strongest(spearman),
        "strongest_categorical": _strongest(association),
    }
