"""Score the frozen model and all benchmarks on the held-out target dates."""
import json

import numpy as np
import pandas as pd

from src.config import RANDOM_STATE
from src.forecasting import random_forest
from src.forecasting.data import PREDICTIONS, REPORT, load_examples
from src.forecasting.metrics import metrics, record
from src.forecasting.predict import forecasts, load_model


def paired_mae(rows, baseline, block=7, draws=5000, *, challenger="random_forest"):
    """Positive favors the challenger. Resample contiguous days with all segments together."""
    improvement = ((rows[baseline] - rows.vacancies).abs()
                   - (rows[challenger] - rows.vacancies).abs())
    daily = improvement.groupby(rows.date, sort=True).mean().to_numpy()
    n = len(daily)
    if n < block:
        raise ValueError("Not enough dates for the block bootstrap")
    rng = np.random.default_rng(RANDOM_STATE)
    starts = rng.integers(n, size=(draws, (n + block - 1) // block))
    indices = (starts[:, :, None] + np.arange(block)).reshape(draws, -1)[:, :n] % n
    low, high = np.quantile(daily[indices].mean(axis=1), [.025, .975])
    return {"baseline": baseline, "block_days": block, "draws": draws,
            "mae_reduction": float(daily.mean()), "lower_95": float(low), "upper_95": float(high)}


def run():
    model, meta = load_model()
    data = load_examples(include_test=True)
    test = data.loc[data.split == "test"]
    if pd.Timestamp(meta["refit_through"]) >= test.date.min():
        raise ValueError("Training overlaps the test period")
    if meta["refit_rows"] != len(data) - len(test):
        raise ValueError("Unexpected training coverage")
    predictions = forecasts(model, test)
    # Reproduce the earlier forest on the same pre-test observations, solely
    # for a before/after comparison. Never use either score for selection.
    previous = next(random_forest.candidates())
    original = random_forest.fit(data.loc[data.split != "test"], previous)
    original_forecast = random_forest.predict(original, test)
    comparison = [{"variant": name, **metrics(test.vacancies, forecast)}
                  for name, forecast in [("original", original_forecast),
                                         (meta["variant"], predictions["random_forest"])]]
    pd.DataFrame(comparison).drop_duplicates("variant").to_csv(
        REPORT / "forest_comparison.csv", index=False, float_format="%.8f")
    rows = record(test, predictions, PREDICTIONS, REPORT, "test")
    estimate = paired_mae(rows, meta["baseline"])
    (REPORT / "paired_mae.json").write_text(json.dumps(estimate, indent=2) + "\n")
    monthly = [{"month": month, "model": name, **metrics(group.vacancies, group[name])}
               for month, group in rows.groupby(rows.date.dt.strftime("%Y-%m"))
               for name in predictions]
    pd.DataFrame(monthly).to_csv(REPORT / "test_by_month.csv", index=False, float_format="%.8f")
    print(estimate)


if __name__ == "__main__":
    run()
