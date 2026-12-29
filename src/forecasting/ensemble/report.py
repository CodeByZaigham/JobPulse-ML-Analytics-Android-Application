"""Describe validation selection, error concentration and the full test replay."""
import json

import numpy as np
import pandas as pd

from src.eda.style import BLUE, INK, ORANGE, plt, save
from src.forecasting.ensemble import MODELS, OUTPUT, REPORT
from src.forecasting.ensemble.selection import ORIGINAL

TEAL = "#007b70"
NAMES = {"random_forest": "Original Random Forest", "lstm": "Original LSTM",
         "rf_plus": "Updated Random Forest", "lstm_plus": "Updated LSTM pair",
         "enriched_mean": "Updated model average", "original_mean": "Original model average",
         "four_model_mean": "All four averaged"}


def figure(monthly, shares):
    fig, (ax, right) = plt.subplots(1, 2, figsize=(11, 3.6), layout="constrained",
                                    gridspec_kw={"width_ratios": [1.17, 1]})
    old = monthly[monthly.model == "lstm"].set_index("month").mae
    new = monthly[monthly.model == "selected"].set_index("month").mae
    gain = old - new
    labels = pd.to_datetime(gain.index).strftime("%b")
    bars = ax.barh(labels, gain, height=.58, color=[TEAL if z > 0 else ORANGE for z in gain])
    ax.bar_label(bars, fmt="%+.2f", padding=4, color=INK)
    ax.set_xlim(min(0, gain.min()) - .9, max(gain.max(), 0) + .9)
    ax.axvline(0, lw=.9, color=INK)
    ax.set_title("Change in average miss vs original LSTM")
    ax.set_xlabel("Reduction in MAE (vacancies)  ·  positive is better")
    sizes = [*shares.values, 100 - shares.sum()]
    ticks = [*shares.index.strftime("%b %d"), "Other dates"]
    bars = right.barh(ticks, sizes, color=[BLUE, BLUE, BLUE, "#9cabb3"], height=.55)
    right.bar_label(bars, fmt="%.1f%%", padding=4, color=INK)
    right.set_xlim(0, max(sizes) * 1.21)
    right.set_title("Share of total squared error by date")
    right.set_xlabel("Selected forecast  ·  percent of squared error")
    for axis in (ax, right):
        axis.invert_yaxis()
        axis.grid(axis="x")
    fig.suptitle("JobPulse   /   All 3,672 next-day forecasts, July–November 2026",
                 fontsize=14, fontweight="bold", x=.01, ha="left")
    save(fig, REPORT, "errors")


def run():
    meta = json.loads((MODELS / "metadata.json").read_text())
    selected = meta["selected"]
    validation = pd.read_csv(REPORT / "validation.csv")
    pooled = validation[validation.period == "pooled"].set_index("model")
    test = pd.read_csv(REPORT / "test_metrics.csv")
    table = test[test.segment_type == "all"].set_index("model")
    paired = pd.read_csv(REPORT / "paired.csv")
    monthly = pd.read_csv(REPORT / "test_by_month.csv")
    segments = test[test.segment != "all"].pivot(index=["segment_type", "segment"],
                                                columns="model", values="mae")
    months = monthly.pivot(index="month", columns="model", values="mae")
    by_month = months.lstm - months.selected
    rmse_leader = NAMES[pooled.loc[list(ORIGINAL), "rmse"].idxmin()]
    cases = pd.read_parquet(OUTPUT / "test.parquet")
    actual = cases.vacancies.astype(float)
    squared = (actual - cases.selected).pow(2)
    shares = 100 * squared.groupby(cases.date).sum().nlargest(3) / squared.sum()
    worst = cases.loc[squared.idxmax()]
    needed = np.sqrt(.20 * actual.var(ddof=0))
    bound = np.sqrt(squared.max() / len(cases))
    figure(monthly, shares)
    lines = [
        "# JobPulse · Improving daily vacancy forecasts", "",
        f"Validation selected the **{NAMES[selected].lower()}**. Its test MAE was "
        f"**{table.at['selected', 'mae']:.2f} vacancies** and its RMSE was "
        f"**{table.at['selected', 'rmse']:.2f}**. The original LSTM scored "
        f"{table.at['lstm', 'mae']:.2f} and {table.at['lstm', 'rmse']:.2f}, respectively.", "",
        "The selected forecast had a lower average absolute error than the original LSTM in "
        f"{(segments.selected < segments.lstm).sum()} of {len(segments)} markets and "
        f"{(by_month > 0).sum()} of {len(months)} months. In {pd.Timestamp(by_month.idxmin()):%B} "
        f"its MAE was {abs(by_month.min()):.2f} vacancies "
        f"{'higher' if by_month.min() < 0 else 'lower'}.", "",
        "## Side-by-side results", "",
        "| Model | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test WAPE | Test R² |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, row in table.iterrows():
        name = selected if key == "selected" else key
        label = ("Selected · " if key == "selected" else "") + NAMES[name]
        lines.append(f"| {label} | {pooled.at[name,'mae']:.2f} | {pooled.at[name,'rmse']:.2f} | "
                     f"{row.mae:.2f} | {row.rmse:.2f} | {row.wape_pct:.2f}% | {row.r2:.4f} |")
    lines += [
        "", "Validation pools 11,688 forecasts from three chronological periods. The earlier LSTM "
        "report shows only the final period. Test scores use every market and every date from July 1 "
        "through November 30, 2026. The 13 geographic series and 11 occupation series overlap. "
        "Adding their counts would double-count openings.", "",
        "MAE measures the average absolute miss. RMSE gives large misses more weight. WAPE divides "
        "total absolute error by total observed vacancies across these forecasts. R² measures the "
        "fraction of variation explained relative to a constant equal to the evaluation mean. "
        "None of these metrics measures the percentage of correct classifications.", "",
        "![Monthly changes in MAE and dates driving squared error](errors.png)", "",
        "## What would it take to reach R² of 0.80?", "",
        f"On these same {len(cases):,} forecasts, R² of 0.80 requires RMSE no higher than "
        f"**{needed:.2f}**. This follows from R² = 1 − MSE / variance of the observed counts, "
        "using the population variance.", "",
        f"On {worst.date:%B %d}, {worst.segment} recorded {worst.vacancies:,} vacancies and "
        f"the selected forecast was {worst.selected:,.1f}. Keeping just this one miss and making "
        f"every other forecast perfect would still give RMSE of **{bound:.2f}**. The three largest "
        f"error dates contributed **{shares.sum():.1f}%** of total squared error. All remain in the "
        "reported metrics.", "",
        "A useful next experiment needs information that is available before a bulk release, such "
        "as a timestamped employer hiring schedule or publication queue. Confirm availability at "
        "forecast time and evaluate on genuinely new dates. This replay was previously inspected "
        "during the original work on both models.", "",
        "## What changed", "",
        "- Both models use a 30-day history through yesterday. Added features describe local and "
        "national posting volumes, weekday and weekend demand, Canada-wide holiday coverage and "
        "the end of December. National ad volumes use the occupation view only.",
        "- The updated forest has 192 trees. The updated LSTM averages two fits with fixed seeds "
        "and smooth L1 loss thresholds of 0.12 and 0.60. This balances sensitivity to large misses. "
        f"Validation picked epoch {meta['lstm_plus']['epochs']} for the pair with seven epochs of patience.",
        "- We compared each version and three fixed equal-weight averages. A replacement had to "
        f"lower pooled RMSE, beat the {rmse_leader} on RMSE in at least two windows, "
        "and match or improve the best original pooled MAE. The qualifying "
        "candidate with the lowest pooled RMSE won.",
        "- The selected forecast gives equal weight to "
        + " and ".join(NAMES[key] for key in meta["components"]) + ". The averaging rule was "
        "fixed before scoring the later dates.",
        f"- The selected components were refitted on {meta['refit_rows']:,} examples through "
        f"{meta['refit_through']}. All weights stayed frozen throughout testing. The replay assumes "
        "the previous day's posting and vacancy totals are available when the forecast is made.", "",
        "## How certain is the difference?", "",
        "Positive differences favor the selected forecast. Approximate 95% intervals use 5,000 "
        "paired resamples of seven consecutive days, keeping all markets together. Intervals that "
        "include zero allow for a reversal. Rare spikes limit how well this method represents "
        "future errors.", "",
        "| Original comparator | Metric | Error reduction | 95% interval |",
        "|---|---|---:|---:|",
    ]
    for row in paired.itertuples():
        lines.append(f"| {NAMES[row.baseline]} | {row.metric.upper()} | {row.reduction:+.2f} "
                     f"| {row.lower_95:+.2f} to {row.upper_95:+.2f} |")
    lines += ["", "[Validation results](validation.csv) · [Learning curve](learning_curve.csv) · "
              "[All market scores](test_metrics.csv) · [All months](test_by_month.csv) · "
              "[Paired comparisons](paired.csv) · [December 1 estimates](next_day.csv)", ""]
    (REPORT / "FORECAST_COMPARISON.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    run()
