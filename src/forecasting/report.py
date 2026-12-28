"""Build the course report from saved scores and one-day-ahead forecasts."""
import json

import matplotlib.dates as mdates
import numpy as np
import pandas as pd

from src.eda.style import BLUE, INK, ORANGE, horizontal_bars, plt, save
from src.forecasting.data import MODEL_DIR, PREDICTIONS, REPORT

LABELS = {"yesterday": "Yesterday", "last_week": "Last week", "mean_7d": "7-day mean",
          "weekday_median": "4-week weekday median", "random_forest": "Random Forest"}
RF = "random_forest"
FIGURES = REPORT / "figures"


def overall(table):
    return table.loc[table.segment_type == "all"].set_index("model")


def benchmark(validation, test, reference):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.5), sharex=True, layout="constrained")
    limit = 1.22 * max(overall(t).mae.max() for t in (validation, test))
    for ax, table, title in zip(axes, [validation, test], ["Validation", "Test"]):
        values = overall(table).mae.reindex(LABELS)
        colors = [BLUE if m == RF else ORANGE if m == reference else "#aab7c6" for m in values.index]
        bars = ax.barh(list(LABELS.values()), values, color=colors, height=.64)
        ax.bar_label(bars, fmt="%.1f", padding=4, color=INK)
        ax.invert_yaxis()
        ax.set_title(title)
        ax.set_xlim(0, limit)
        ax.grid(axis="x")
        ax.set_xlabel("Mean absolute error in vacancies")
    save(fig, FIGURES, "model_comparison")


def series_plot(rows, reference):
    fig, axes = plt.subplots(2, 1, figsize=(11.5, 6), layout="constrained")
    for ax, segment in zip(axes, ["Ontario", "Sales and service"]):
        part = rows.loc[rows.segment == segment].sort_values("date").tail(42)
        ax.plot(part.date, part.vacancies, color=INK, lw=1.9, marker=".", label="Observed")
        ax.plot(part.date, part[reference], ls="--", color=ORANGE, lw=1.6, label=LABELS[reference])
        ax.plot(part.date, part[RF], color=BLUE, lw=1.8, label=LABELS[RF])
        ax.set_title(segment)
        ax.grid(axis="y")
        ax.set_ylabel("Vacancies")
        ax.set_ylim(bottom=0)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
        ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
        ax.margins(x=.02)
    axes[0].legend(loc="lower center", bbox_to_anchor=(.66, 1), ncols=3)
    save(fig, FIGURES, "actual_and_predicted")


def segment_plot(test, reference):
    detail = test.loc[test.segment != "all"].pivot(index=["segment_type", "segment"],
                                                    columns="model", values="mae")
    gains = (100 * (1 - detail[RF] / detail[reference])).sort_index()
    fig, axes = plt.subplots(2, 1, figsize=(10.5, 9), height_ratios=[13, 11],
                             layout="constrained", sharex=True)
    for ax, kind, title in zip(axes, ["province", "occupation"],
                               ["Provinces and territories", "Occupation groups"]):
        values = gains.loc[kind].sort_values()
        bars = ax.barh(values.index, values, height=.63,
                       color=[BLUE if v > 0 else ORANGE for v in values])
        ax.axvline(0, color=INK, lw=.8)
        ax.bar_label(bars, labels=[f"{v:+.1f}%" for v in values], padding=4)
        ax.set_xlim(min(0, gains.min()) - 6, max(0, gains.max()) + 6)
        ax.grid(axis="x")
        ax.set_title(title)
    axes[-1].set_xlabel(f"MAE reduction vs {LABELS[reference]} (%)   •   Positive favors Random Forest")
    save(fig, FIGURES, "segment_gains")
    return gains


def diagnostics(rows, reference):
    fig, axes = plt.subplots(2, 1, figsize=(11, 5.7), layout="constrained", sharex=True)
    for name, color in [(reference, ORANGE), (RF, BLUE)]:
        residual = rows[name] - rows.vacancies
        daily = residual.abs().groupby(rows.date).mean()
        axes[0].plot(daily.index, daily, color=color, lw=1.4, label=LABELS[name])
    bias = (rows[RF] - rows.vacancies).groupby(rows.date).mean()
    axes[1].bar(bias.index, bias, color=np.where(bias >= 0, BLUE, ORANGE), width=.95)
    axes[1].axhline(0, lw=.7, color=INK)
    axes[0].set_title("Mean absolute error across segments")
    axes[0].legend(ncols=2)
    axes[1].set_title("Random Forest mean signed error   •   Negative means underprediction")
    axes[1].xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    for ax in axes:
        ax.grid(axis="y")
        ax.set_ylabel("Vacancies")
        ax.margins(x=.01)
    save(fig, FIGURES, "daily_errors")


def importance_plot():
    data = pd.read_csv(REPORT / "feature_importance.csv")
    groups = list(data.groupby("forest"))
    fig, axes = plt.subplots(len(groups), 1, figsize=(10, 4.4 * len(groups)),
                             squeeze=False, layout="constrained")
    for ax, (key, part) in zip(axes[:, 0], groups):
        top = part.nlargest(10, "importance")
        title = "Shared forest" if key == "all" else key.title() + " forest"
        horizontal_bars(ax, top.feature, top.importance, fmt="{:.1%}",
                        title=f"{title}    /    Top 10 predictors", xlabel="Share of split improvement")
        ax.xaxis.set_major_formatter(lambda x, _: f"{x:.0%}")
    save(fig, FIGURES, "feature_importance")


def comparison_lines(variant):
    history = pd.read_csv(REPORT / "rolling_validation.csv")
    before = pd.read_csv(REPORT / "forest_comparison.csv").set_index("variant").loc["original"]
    lines = [
        "## Checking the changes on earlier dates", "",
        "Each row uses a new forest trained only on dates preceding that row. "
        "All three versions use the original winner’s tree settings. The numbers are MAE in vacancies.", "",
        "| Prediction dates | Original | Calendar | Calendar and relative volume |",
        "|---|---:|---:|---:|",
    ]
    for (first, last), group in history.groupby(["fold_start", "fold_end"]):
        scores = group.set_index("variant").mae
        lines.append(f"| {first} to {last} | {scores.original:.2f} | "
                     f"{scores.calendar:.2f} | {scores.relative:.2f} |")
    lines += [
        "", "Calendar features include the annual cycle and holiday indicators from the "
        "Canadian provincial and territorial calendars. For occupation groups the holiday value "
        "is the fraction of those calendars marking the date. These are proxies for hiring patterns.",
        "", "The relative version also divides vacancy counts by the median of the preceding "
        "four weekly averages, with a minimum divisor of one. Each forecast is converted back "
        "to vacancies using the same historical scale. A single large day affects just one "
        "of the four weekly averages.", "",
        "A replacement had to lower pooled MAE by at least 1%, improve MAE in at least two "
        "windows including the last one, and keep pooled RMSE within 1% of the original or "
        f"better. The lowest eligible MAE determined the choice. The selected version was **{variant}**.",
        "", f"On the July–November replay the original forest had MAE {before.mae:.2f}, "
        f"RMSE {before.rmse:.2f} and R² {before.r2:.3f}. The earlier project analysis had "
        "already examined this period. This comparison uses the same dates and needs "
        "confirmation on newly collected data.", "",
        "[All validation windows](rolling_validation.csv) · "
        "[Original and selected forest on the same test dates](forest_comparison.csv)", "",
    ]
    return lines


def run():
    meta = json.loads((MODEL_DIR / "metadata.json").read_text())
    ci = json.loads((REPORT / "paired_mae.json").read_text())
    ref = meta["baseline"]
    validation = pd.read_csv(REPORT / "validation_metrics.csv")
    test = pd.read_csv(REPORT / "test_metrics.csv")
    rows = pd.read_parquet(PREDICTIONS / "test.parquet")
    benchmark(validation, test, ref)
    series_plot(rows, ref)
    gains = segment_plot(test, ref)
    diagnostics(rows, ref)
    importance_plot()
    v, t = overall(validation), overall(test)
    gain = 100 * (1 - t.at[RF, "mae"] / t.at[ref, "mae"])
    direction = "lower" if gain > 0 else "higher"
    error = rows[RF] - rows.vacancies
    squared = error.pow(2).groupby(rows.date).sum()
    peaks = squared.nlargest(3).index
    peak_share = squared.loc[peaks].sum() / squared.sum()
    worst = rows.loc[error.abs().idxmax()]
    peak_dates = ", ".join(d.strftime("%b %d") for d in sorted(peaks))
    bias = t.at[RF, "bias"]
    rmse_difference = t.at[RF, "rmse"] - t.at[ref, "rmse"]
    config = meta["config"]
    trial_count = len(pd.read_csv(REPORT / "validation_trials.csv"))
    lines = [
        "# Next-day vacancy forecasts", "",
        f"Across {len(rows):,} test segment-days, Random Forest missed the actual count by "
        f"**{t.at[RF, 'mae']:.2f} vacancies on average**. Its mean absolute error (MAE) was "
        f"{abs(gain):.1f}% {direction} than the validation-selected benchmark "
        f"({LABELS[ref]}, {t.at[ref, 'mae']:.2f}). It reduced MAE in {(gains > 0).sum()} "
        f"of {len(gains)} series.", "",
        "![Comparison of prediction errors](figures/model_comparison.png)", "",
        "## Results", "",
        "| Method | Validation MAE | Test MAE | Test RMSE | Test WAPE | Test R² | Test bias |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, label in LABELS.items():
        r = t.loc[key]
        lines.append(f"| {label} | {v.at[key, 'mae']:.2f} | {r.mae:.2f} | {r.rmse:.2f} | "
                     f"{r.wape_pct:.2f}% | {r.r2:.3f} | {r.bias:+.2f} |")
    lines += [
        "", "MAE and RMSE are in vacancies. RMSE puts more weight on large misses. "
        "WAPE divides total absolute error by total observed counts. Bias is prediction minus "
        "observation. R² compares squared errors with variation around the observed mean. "
        "Undefined WAPE or R² is left blank.", "",
        "The figures above give each segment-day equal weight for MAE. Large markets can still "
        "dominate absolute errors. A posting can occur in both views, so these are scores for "
        "24 forecast tasks, not totals for Canada.", "",
        "### Test errors by view", "",
        f"| View | {LABELS[ref]} MAE | Forest MAE | Series improved |",
        "|---|---:|---:|---:|",
    ]
    for kind in ["province", "occupation"]:
        part = test.loc[(test.segment_type == kind) & (test.segment == "all")].set_index("model")
        change = gains.loc[kind]
        lines.append(f"| {kind.title()} | {part.at[ref, 'mae']:.2f} | {part.at[RF, 'mae']:.2f} | "
                     f"{(change > 0).sum()} of {len(change)} |")
    lines += [
        "", "![Percentage improvement by series](figures/segment_gains.png)", "",
        "### How stable is the difference?", "",
        f"The benchmark MAE minus forest MAE was {ci['mae_reduction']:+.2f} vacancies. "
        f"The approximate 95% interval was **{ci['lower_95']:+.2f} to {ci['upper_95']:+.2f}**. "
        + ("It spans zero, so the sample does not establish a consistent winner."
           if ci["lower_95"] <= 0 <= ci["upper_95"] else
           "The interval excludes zero for this sample and resampling scheme."), "",
        "The paired bootstrap drew 5,000 samples of circular seven-day blocks with all segments "
        "kept together. This preserves short-term dependence but cannot capture every seasonal "
        "shift. The interval describes average error differences, not future vacancy ranges.", "",
        "### Actual and predicted vacancies", "",
        "The last six weeks for two large series show how the models follow weekday patterns. "
        "The daily error chart covers every test date, including hiring spikes.", "",
        "![Two forecast examples](figures/actual_and_predicted.png)", "",
        "![Daily absolute and signed errors](figures/daily_errors.png)", "",
        "### Large hiring days", "",
        f"Random Forest {'underpredicted' if bias < 0 else 'overpredicted'} by "
        f"{abs(bias):.2f} vacancies on average across all segment-days. Its RMSE was "
        f"{abs(rmse_difference):.2f} vacancies {'higher' if rmse_difference > 0 else 'lower'} "
        f"than the benchmark’s. Three dates ({peak_dates}) accounted for **{peak_share:.1%} "
        "of the forest’s total squared error**. These dates were identified after scoring. "
        "All are included in the comparison.", "",
        f"The largest miss was in {worst.segment} on {worst.date.date()}. The forest "
        f"predicted {worst[RF]:,.0f} vacancies and the benchmark predicted {worst[ref]:,.0f}. "
        f"The recorded count was {worst.vacancies:,.0f}. The previous 30 days alone gave "
        "neither method enough information to anticipate that spike.", "",
        *comparison_lines(meta["variant"]),
        "## How the comparison works", "",
        f"- Each prediction for day D uses 30 actual daily counts through D−1 from one segment. "
        "The next forecast can use the newly observed day. This assumes timely reporting.",
        "- Baselines use yesterday, last week, the previous seven-day mean, or the median of "
        "the previous four matching weekdays. All rows use unrounded predictions.",
        f"- The initial search fitted {trial_count} forest configurations on "
        f"{meta['train_rows']:,} examples through {meta['train_through']}. "
        f"It compared them and four baselines using MAE on "
        f"{meta['validation_rows']:,} examples from February through June 2026.",
        f"- After the three-window comparison, the selected forest was refitted on "
        f"{meta['refit_rows']:,} examples through {meta['refit_through']}. Weights stayed fixed "
        f"from {rows.date.min().date()} through {rows.date.max().date()}.",
        "- Earlier exploratory analysis included the test period. Configuration selection used "
        "validation errors only. July and October vacancy spikes were retained in full.",
        "", "### Selected forest", "",
        f"The selected configuration uses {config['scope'].replace('_', ' ')} training and "
        f"the **{config['target']}** target, {config['n_estimators']} trees per forest, "
        f"depth limit {config['max_depth']}, minimum leaf size {config['min_samples_leaf']}, "
        f"minimum split size {config['min_samples_split']} and feature fraction "
        f"{config['max_features']}. The random seed was {meta['seed']}.", "",
        "The initial search compared counts, log(1 + count) and the difference between log(1 + count) "
        "and log(1 + weekday median). Predictions return to vacancy units before scoring. "
        "Negative estimates are clipped at zero.", "",
        "![Forest importance](figures/feature_importance.png)", "",
        "Importance measures the fraction of training split improvement. Correlated lags can "
        "share credit and continuous predictors can receive more credit. This is descriptive, "
        "not evidence of causation.", "",
        "## Supporting files", "",
        "[Validation trials](validation_trials.csv) · [Validation scores](validation_metrics.csv) · "
        "[Test scores by series](test_metrics.csv) · [Monthly scores](test_by_month.csv) · "
        "[Feature importance](feature_importance.csv) · [Next-day estimates](next_day.csv)", "",
    ]
    (REPORT / "FORECAST_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    run()
