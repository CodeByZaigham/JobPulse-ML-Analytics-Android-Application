"""Local charts and an annotated comparison with the existing benchmarks."""
import json

import matplotlib.dates as mdates
import numpy as np
import pandas as pd

from src.eda.style import BLUE, INK, ORANGE, plt, save
from src.forecasting.lstm.model import MODEL_DIR, OUTPUT, REPORT
from src.forecasting.report import LABELS, overall

NAMES = {**LABELS, "lstm": "LSTM"}
COLORS = {"weekday_median": "#8898a5", "random_forest": BLUE, "lstm": "#007c70"}
FIGURES = REPORT / "figures"


def comparison(scores):
    fig, axes = plt.subplots(1, 2, figsize=(10.7, 3.2), layout="constrained")
    for ax, key, title in zip(axes, ["mae", "rmse"], ["Mean absolute error", "Root mean squared error"]):
        values = scores.loc[list(COLORS), key]
        bars = ax.barh([NAMES[k] for k in COLORS], values, color=list(COLORS.values()), height=.60)
        ax.bar_label(bars, fmt="%.2f", padding=5, color=INK, fontsize=10)
        ax.invert_yaxis()
        ax.set_xlim(0, values.max() * 1.27)
        ax.set_title(title)
        ax.set_xlabel("Vacancies per segment-day")
        ax.grid(axis="x")
    save(fig, FIGURES, "comparison")


def progress(history, meta):
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8), layout="constrained")
    for name, group in history.groupby("design"):
        group = group.copy()
        group["sum_error"] = group.mae * group.n
        group["sum_loss"] = group.train_loss * group.train_n
        progress = group.groupby("epoch")[["sum_error", "sum_loss", "train_n", "n"]].sum()
        y = progress.sum_error / progress.n
        selected = name == meta["design"]
        color = COLORS["lstm"] if selected else ORANGE
        for ax, series in zip(axes, [progress.sum_loss / progress.train_n, y]):
            ax.plot(series.index, series, color=color, lw=2, label=name.capitalize())
        if selected:
            epoch = meta["epochs"]
            axes[1].scatter(epoch, y[epoch], color=color, zorder=4)
            axes[1].annotate(f"Selected epoch {epoch}", (epoch, y[epoch]), xytext=(-60, 55),
                             textcoords="offset points", arrowprops={"arrowstyle": "->"})
    for ax, title in zip(axes, ["Training loss (weighted smooth L1)", "Validation MAE in vacancies"]):
        ax.set_title(title)
        ax.grid(axis="y")
        ax.set_xlabel("Epoch")
    axes[0].legend()
    save(fig, FIGURES, "learning")


def example_chart(test):
    series = test.loc[test.segment == "Ontario"].sort_values("date").tail(31)
    history, last = series.iloc[:-1], series.iloc[-1]
    same = history[history.date.dt.day_of_week == last.date.day_of_week]
    fig, (ax, right) = plt.subplots(1, 2, figsize=(11, 4), layout="constrained",
                                    gridspec_kw={"width_ratios": [2.3, 1]})
    ax.bar(history.date, history.vacancies, color="#b8c8d2", width=.77)
    ax.bar(same.date, same.vacancies, color=COLORS["lstm"], width=.77,
           label=f"Previous {last.date:%A}s")
    ax.set_title("Ontario  /  30 days before the forecast")
    ax.set_ylabel("Vacancies")
    ax.legend(loc="upper left")
    ax.xaxis.set_major_locator(mdates.WeekdayLocator(byweekday=mdates.MO))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.yaxis.set_major_formatter(lambda x, _: f"{x:,.0f}")
    keys = ["vacancies", "lstm", "random_forest"]
    bars = right.bar(["Actual", "LSTM", "Forest"], [last[k] for k in keys],
                     color=[INK, COLORS["lstm"], BLUE], width=.7)
    right.bar_label(bars, labels=[f"{last[k]:,.0f}" for k in keys], padding=5)
    right.set_ylim(0, max(last[k] for k in keys) * 1.2)
    right.set_title(f"{last.date:%A, %b %d, %Y}")
    for axis in (ax, right):
        axis.grid(axis="y")
    save(fig, FIGURES, "ontario")
    return last, same


def run():
    meta = json.loads((MODEL_DIR / "metadata.json").read_text())
    paired = json.loads((REPORT / "paired_mae.json").read_text())[0]
    history = pd.read_csv(REPORT / "learning_curves.csv")
    test = pd.read_parquet(OUTPUT / "test.parquet")
    table = pd.read_csv(REPORT / "test_metrics.csv")
    t = overall(table)
    v = overall(pd.read_csv(REPORT / "validation_metrics.csv"))
    comparison(t)
    progress(history, meta)
    day, same = example_chart(test)
    d = table.loc[table.segment != "all"].pivot(index=["segment_type", "segment"],
                                               columns="model", values="mae")
    error = test.lstm - test.vacancies
    worst = test.loc[error.abs().idxmax()]
    sse = error.pow(2).groupby(test.date).sum()
    dates = ", ".join(date.strftime("%b %d") for date in sorted(sse.nlargest(3).index))
    lines = [
        "# JobPulse · LSTM vacancy forecasts", "",
        f"On {len(test):,} next-day forecasts from {test.date.min().date()} through "
        f"{test.date.max().date()}, the LSTM had a mean absolute error of **{t.loc['lstm','mae']:.2f} "
        f"vacancies**. Random Forest scored {t.loc['random_forest','mae']:.2f}. "
        "Lower errors are better.", "",
        "[Build the offline memory explorer](../../README.md#lstm-forecasts) · "
        "[See all 24 next-day estimates](next_day.csv)", "",
        "![Model comparison](figures/comparison.png)", "",
        "| Method | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test WAPE | Test R² |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for key, label in NAMES.items():
        lines.append(f"| {label} | {v.at[key,'mae']:.2f} | {v.at[key,'rmse']:.2f} | "
                     f"{t.at[key,'mae']:.2f} | {t.at[key,'rmse']:.2f} | "
                     f"{t.at[key,'wape_pct']:.2f}% | {t.at[key,'r2']:.3f} |")
    mondays = ", ".join(f"{int(x):,}" for x in same.vacancies)
    lines += [
        "", "MAE is the average absolute miss per market and day. RMSE gives more weight to "
        "large misses. WAPE is total absolute error divided by total observed counts. R² "
        "compares squared errors with variation around the mean. The two market views overlap, "
        "so adding all 24 series would double-count many vacancies.", "",
        f"The LSTM had lower MAE than the forest in {(d.lstm < d.random_forest).sum()} of "
        f"{len(d)} series. The difference in pooled MAE (forest minus LSTM) was "
        f"{paired['mae_reduction']:+.2f} vacancies. A paired 7-day circular block bootstrap "
        f"with 5,000 draws gave an approximate 95% interval of {paired['lower_95']:+.2f} "
        f"to {paired['upper_95']:+.2f}. "
        + ("The interval includes zero. The small lead could reverse on new dates."
           if paired["lower_95"] <= 0 <= paired["upper_95"] else
           "This estimate depends on the observed dates and the resampling assumptions."), "",
        "## A forecast from start to finish", "",
        "![Previous 30 days in Ontario and the next day](figures/ontario.png)", "",
        f"On {day.date:%A, %B %d}, Ontario advertised **{day.vacancies:,}** vacancies. "
        f"The LSTM forecast was **{day.lstm:,.1f}**, an absolute miss of "
        f"{abs(day.lstm-day.vacancies):.1f}. The four preceding {day.date:%A}s had "
        f"{mondays} vacancies. Their median was {day.weekday_median:,.1f}.", "",
        "1. Read 30 days from oldest to newest. Divide counts by the median of four "
        "recent weekly averages (minimum one), then use log(1 + relative count) as a daily input.",
        "2. Start each window with empty memory. Each of 24 cells computes a forget gate "
        "for earlier memory and an input gate for a proposed update. The output gate controls "
        "how much of the updated state becomes a signal to the next step.",
        "3. Combine the final signals and the average signals from the four matching weekdays "
        "with a learned market identifier, the weekday median, scale and calendar features. "
        "Convert the result back to nonnegative vacancy counts. The model never sees the "
        "target day's observed demand when predicting it.", "",
        "The explorer replays the real saved weights on five month ends and the three largest "
        "squared-error dates. Overlapping dates appear once. Gate values explain the calculation, "
        "not the economic causes of hiring.", "",
        "## Where the models struggle", "",
        f"Three dates ({dates}) accounted for {sse.nlargest(3).sum()/sse.sum():.1%} of LSTM "
        f"squared error. The largest miss was {worst.segment} on {worst.date.date()}. The observed "
        f"count was {worst.vacancies:,} and the LSTM predicted {worst.lstm:,.1f}. "
        f"Overall signed error averaged {error.mean():+.2f} vacancies (prediction minus actual). "
        "All observed spikes remain in the scores.", "",
        "## Training and validation", "",
        "![Training loss and validation error](figures/learning.png)", "",
        "Two small networks predicted normalized demand directly or learned a correction "
        "to the median of the previous four matching weekdays. Each uses a single 24-unit "
        "LSTM, a four-dimensional market embedding, a 32-unit hidden layer and 10% dropout. "
        "The loss uses smooth L1 on normalized counts weighted by the square root of each "
        "window’s scale. The optimizer is AdamW with gradient clipping.", "",
        f"The selected **{meta['design']}** network has {meta['parameters']:,} parameters. "
        "Both designs were checked across the same three expanding validation periods "
        "as Random Forest. The training loop stopped after seven epochs without an improvement "
        f"or at 40 epochs. The lowest pooled validation MAE was {meta['pooled_validation_mae']:.2f} "
        f"at epoch {meta['epochs']}. The table above reports the last validation period only "
        "(February through June 2026).", "",
        f"After selection, weights were fit from scratch on {meta['refit_rows']:,} examples "
        f"through {meta['refit_through']}. Weights stayed fixed during testing. Forecasts "
        "assume yesterday's actual demand is available. The same later dates were previously "
        "examined for Random Forest. Future data is needed to confirm generalization.", "",
        "[Validation windows](validation_folds.csv) · [Training history](learning_curves.csv) · "
        "[Test scores by segment](test_metrics.csv) · [Test scores by month](test_by_month.csv) · "
        "[Paired comparisons](paired_mae.json)", "",
    ]
    (REPORT / "LSTM_REPORT.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    run()
