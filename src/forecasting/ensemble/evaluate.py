"""Score the locked decision on all later dates and check incremental predictions."""
import numpy as np
import pandas as pd

from src.config import DEMAND_FILE, RANDOM_STATE
from src.forecasting.data import KEYS
from src.forecasting.ensemble import OUTPUT, REPORT
from src.forecasting.ensemble.features import examples
from src.forecasting.ensemble.predict import forecasts, load, next_day
from src.forecasting.ensemble.selection import ORIGINAL
from src.forecasting.lstm import model
from src.forecasting.lstm.evaluate import align
from src.forecasting.metrics import metrics, record


def paired(rows, baseline, block=7, draws=5000):
    """Paired circular bootstrap. Keep all markets on each date together."""
    error = rows[[baseline, "selected"]].astype(float).sub(rows.vacancies, axis=0)
    dates = pd.DatetimeIndex(rows.date.unique()).sort_values()
    if (len(dates) < block or rows.groupby("date").size().nunique() != 1
            or not (dates[1:] - dates[:-1] == pd.Timedelta(days=1)).all()):
        raise ValueError("Need a balanced daily calendar for block resampling")
    rng = np.random.default_rng(RANDOM_STATE)
    n = len(dates)
    starts = rng.integers(n, size=(draws, (n + block - 1) // block))
    indices = (starts[:, :, None] + np.arange(block)).reshape(draws, -1)[:, :n] % n
    for name, loss in [("mae", error.abs()), ("rmse", error.pow(2))]:
        daily = loss.groupby(rows.date, sort=True).mean().to_numpy()
        sampled, actual = daily[indices].mean(axis=1), daily.mean(axis=0)
        if name == "rmse":
            sampled, actual = np.sqrt(sampled), np.sqrt(actual)
        low, high = np.quantile(sampled[:, 0] - sampled[:, 1], [.025, .975])
        yield {"baseline": baseline, "metric": name, "reduction": actual[0] - actual[1],
               "lower_95": low, "upper_95": high, "block_days": block, "draws": draws}


def run():
    models, meta = load()
    data = examples(include_test=True)
    test = data.loc[data.split == "test"].reset_index(drop=True)
    if (meta["refit_rows"] != len(data) - len(test)
            or pd.Timestamp(meta["refit_through"]) + pd.Timedelta(days=1) != test.date.min()):
        raise ValueError("Unexpected training coverage")
    predictions = forecasts(test, models, meta)
    saved = align(test, pd.read_parquet(model.OUTPUT / "test.parquet"))
    for name in ORIGINAL:
        np.testing.assert_allclose(predictions[name], saved[name], atol=1e-5, rtol=1e-6)
    # First and last day forecasts must be reproducible with all later data absent.
    daily = pd.read_parquet(DEMAND_FILE, columns=[*KEYS, "vacancies", "postings"])
    for date in [test.date.min(), test.date.max()]:
        day = next_day(daily[daily.date < date], models, meta).set_index(KEYS)
        ix = test.date == date
        keys = pd.MultiIndex.from_frame(test.loc[ix, KEYS])
        np.testing.assert_allclose(predictions.loc[ix], day.loc[keys, predictions.columns],
                                   rtol=1e-5, atol=1e-3)
    rows = record(test, predictions, OUTPUT, REPORT, "test")
    # Publish only the two counts and the market/date keys needed by the API.
    # The wider local panel also contains salaries and lagged salary values.
    daily[[*KEYS, "postings", "vacancies"]].to_parquet(
        OUTPUT / "demand_counts.parquet", index=False, compression="zstd")
    intervals = pd.DataFrame([r for name in ORIGINAL for r in paired(rows, name)])
    intervals.to_csv(REPORT / "paired.csv", index=False)
    monthly = [{"month": month, "model": name, **metrics(group.vacancies, group[name])}
               for month, group in rows.groupby(rows.date.dt.strftime("%Y-%m"))
               for name in predictions]
    pd.DataFrame(monthly).to_csv(REPORT / "test_by_month.csv", index=False)
    print(intervals.to_string(index=False))


if __name__ == "__main__":
    run()
