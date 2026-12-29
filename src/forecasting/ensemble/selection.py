"""One decision on earlier periods, with no search over blending weights."""
import numpy as np
import pandas as pd

from src.features.prepare_demand import TEST_START
from src.forecasting.data import KEYS
from src.forecasting.ensemble import OUTPUT, REPORT
from src.forecasting.lstm.evaluate import align
from src.forecasting.metrics import metrics
from src.forecasting.train import FOLD_STARTS

ORIGINAL = ("random_forest", "lstm")
ENRICHED = ("rf_plus", "lstm_plus")
BLENDS = {"original_mean": ORIGINAL, "enriched_mean": ENRICHED,
          "four_model_mean": ORIGINAL + ENRICHED}


def combine(forecasts, name):
    names = list(BLENDS.get(name, (name,)))
    values = forecasts[names].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Expected finite nonnegative predictions from all members")
    return values.mean(axis=1)


def validate_rows(frame):
    """Reject gaps, different segments and any overlap with final evaluation."""
    dates = pd.date_range(FOLD_STARTS[0], TEST_START, inclusive="left")
    keys = frame[KEYS[:-1]].drop_duplicates()
    if (keys.empty or frame.duplicated(KEYS).any() or frame.isna().any().any()
            or not frame.date.isin(dates).all() or len(frame) != len(keys) * len(dates)):
        raise ValueError("Incomplete validation or overlap with test dates")


def summarize(rows):
    validate_rows(rows)
    scores = []
    for start, end in [*zip(FOLD_STARTS, [*FOLD_STARTS[1:], TEST_START], strict=True),
                       ("pooled", TEST_START)]:
        part = rows if start == "pooled" else rows[(rows.date >= start) & (rows.date < end)]
        for model in (*ORIGINAL, *ENRICHED, *BLENDS):
            scores.append({"period": start, "model": model,
                           **metrics(part.vacancies, combine(part, model))})
    return pd.DataFrame(scores)


def choose(scores):
    """Beat the incumbent RMSE leader overall and in two folds, protecting MAE."""
    pool = scores[scores.period == "pooled"].set_index("model")
    incumbent = pool.loc[list(ORIGINAL), "rmse"].idxmin()
    limit = pool.loc[list(ORIGINAL), "mae"].min()
    folds = scores[scores.period != "pooled"].pivot(index="period", columns="model", values="rmse")
    wins = folds.lt(folds[incumbent], axis=0).sum()
    eligible = pool[(pool.rmse < pool.at[incumbent, "rmse"]) & (pool.mae <= limit)
                    & (wins.reindex(pool.index) >= 2)]
    return incumbent if eligible.empty else eligible.rmse.idxmin()


def select(data):
    reference = pd.read_parquet(OUTPUT / "reference.parquet")
    enriched = pd.read_parquet(OUTPUT / "validation_plus.parquet")
    rows = data.loc[data.date >= FOLD_STARTS[0], [*KEYS, "vacancies"]].reset_index(drop=True)
    validate_rows(rows)
    for forecast, names in [(reference, ORIGINAL), (enriched, ENRICHED)]:
        rows[list(names)] = align(rows, forecast)[list(names)]
    scores = summarize(rows)
    winner = choose(scores)
    scores.to_csv(REPORT / "validation.csv", index=False, float_format="%.9f")
    print(scores[scores.period == "pooled"].to_string(index=False), flush=True)
    print(f"Selected {winner}", flush=True)
    return winner
