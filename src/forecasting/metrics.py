"""All errors in vacancy units except WAPE (percent) and R²."""
import numpy as np
import pandas as pd

from src.features.prepare_demand import GROUP
from src.forecasting.data import KEYS


def metrics(actual, forecast):
    y, p = np.asarray(actual, dtype=float), np.asarray(forecast, dtype=float)
    if y.ndim != 1 or not len(y) or y.shape != p.shape or not np.isfinite([y, p]).all():
        raise ValueError("Need aligned finite observations and predictions")
    error = p - y
    absolute = np.abs(error)
    variance = np.sum((y - y.mean()) ** 2)
    return {"n": len(y), "mae": absolute.mean(), "rmse": np.sqrt(np.mean(error ** 2)),
            "wape_pct": 100 * absolute.sum() / np.abs(y).sum() if np.abs(y).sum() else np.nan,
            "r2": 1 - (error ** 2).sum() / variance if variance else np.nan,
            "bias": error.mean()}


def scores(rows, models):
    """Pooled segment-days, each view, and each individual series."""
    results = []
    groups = [("all", "all", rows)]
    for kind, view in rows.groupby("segment_type"):
        groups.append((kind, "all", view))
    groups.extend((kind, label, part) for (kind, label), part in rows.groupby(GROUP))
    for kind, segment, group in groups:
        for model in models:
            results.append({"segment_type": kind, "segment": segment, "model": model,
                            **metrics(group.vacancies, group[model])})
    return pd.DataFrame(results)


def record(frame, predictions, directory, report, split):
    if not frame.index.equals(predictions.index) or predictions.isna().any().any():
        raise ValueError("Forecasts must align with every observed row")
    rows = pd.concat([frame[[*KEYS, "vacancies"]], predictions], axis=1)
    table = scores(rows, predictions.columns)
    directory.mkdir(parents=True, exist_ok=True)
    report.mkdir(parents=True, exist_ok=True)
    rows.to_parquet(directory / f"{split}.parquet", index=False)
    table.to_csv(report / f"{split}_metrics.csv", index=False, float_format="%.8f")
    print(table.loc[table.segment_type == "all"].to_string(index=False))
    return rows
