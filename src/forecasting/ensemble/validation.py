"""Train two fixed LSTM members and one forest on expanding date windows."""
import numpy as np
import pandas as pd
import torch

from src.config import RANDOM_STATE
from src.forecasting import random_forest
from src.forecasting.data import KEYS
from src.forecasting.ensemble import OUTPUT, REPORT
from src.forecasting.ensemble.features import enrich, examples
from src.forecasting.lstm.model import predict, vocabulary
from src.forecasting.lstm.train import BETA, MAX_EPOCHS, PATIENCE, Fit, configure, folds
from src.forecasting.metrics import metrics

# Average both seeds and loss settings at every epoch. Neither is selected separately.
MEMBERS = [dict(seed=RANDOM_STATE, beta=BETA), dict(seed=RANDOM_STATE + 1, beta=.60)]
FOREST = {**next(c for c in random_forest.candidates() if c["variant"] == "relative"),
          "n_estimators": 192}


def setup():
    configure()
    data = examples()
    splits = list(folds(data))
    segments = vocabulary(data.iloc[splits[0][0]])
    x, context = enrich(data, segments)
    y = torch.tensor(data.vacancies.to_numpy(), dtype=torch.float32)
    config = dict(hidden=24, dropout=.10, extra_channels=3, extra_context=context.shape[1])
    return data, splits, segments, x, context, y, config


def run():
    data, splits, segments, x, context, y, config = setup()
    OUTPUT.mkdir(exist_ok=True, parents=True)
    REPORT.mkdir(exist_ok=True, parents=True)
    runs, frames = [], []
    for tr, val in splits:
        frame = data.iloc[val][[*KEYS, "vacancies"]].copy()
        forest = random_forest.fit(data.iloc[tr], FOREST, extra=context.iloc[tr])
        frame["rf_plus"] = random_forest.predict(forest, data.iloc[val], extra=context.iloc[val])
        frames.append(frame)
        runs.append(([Fit(x.subset(tr), y[tr], segments, config, **spec) for spec in MEMBERS],
                     x.subset(val)))
        print("Forest", frame.date.min().date(), metrics(frame.vacancies, frame.rf_plus), flush=True)
    rows = pd.concat(frames, ignore_index=True)
    history, best, best_epoch = [], np.inf, 0
    for epoch in range(1, MAX_EPOCHS + 1):
        forecasts = []
        for fits, valid in runs:
            for fit in fits:
                fit.epoch(epoch)
            forecasts.append(np.mean([predict(fit.model, valid) for fit in fits], axis=0))
        values = np.concatenate(forecasts)
        score = metrics(rows.vacancies, values)
        history.append(dict(epoch=epoch, **score))
        print(f"Epoch {epoch:2d}  pooled RMSE {score['rmse']:.3f}  MAE {score['mae']:.3f}",
              flush=True)
        if score["rmse"] < best:
            best, best_epoch = score["rmse"], epoch
            rows["lstm_plus"] = values
        if epoch - best_epoch >= PATIENCE:
            break
    pd.DataFrame(history).to_csv(REPORT / "learning_curve.csv", index=False)
    rows.to_parquet(OUTPUT / "validation_plus.parquet", index=False)
    print(f"Best validation RMSE {best:.4f} at epoch {best_epoch}")


if __name__ == "__main__":
    run()
