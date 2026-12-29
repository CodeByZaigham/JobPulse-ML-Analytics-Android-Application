"""Reproduce all three original validation folds with the frozen specifications."""
import json

import numpy as np
import pandas as pd
import torch

from src.forecasting import random_forest
from src.forecasting.data import KEYS, MODEL_DIR, load_examples
from src.forecasting.ensemble import OUTPUT
from src.forecasting.lstm import model
from src.forecasting.lstm.evaluate import align
from src.forecasting.lstm.train import Fit, configure, folds


def run():
    configure()
    data = load_examples()
    splits = list(folds(data))
    forest = json.loads((MODEL_DIR / "metadata.json").read_text())
    lstm = json.loads((model.MODEL_DIR / "metadata.json").read_text())
    segments = model.vocabulary(data.iloc[splits[0][0]])
    x = model.encode(data, segments)
    y = torch.tensor(data.vacancies.to_numpy(), dtype=torch.float32)
    validation = pd.read_parquet(model.OUTPUT / "validation.parquet")
    outputs = []
    for tr, val in splits:
        subset = data.iloc[val]
        rows = subset[[*KEYS, "vacancies"]].copy()
        fit = Fit(x.subset(tr), y[tr], segments, lstm["config"])
        for epoch in range(1, lstm["epochs"] + 1):
            fit.epoch(epoch)
        rows["lstm"] = model.predict(fit.model, x.subset(val))
        rf = random_forest.fit(data.iloc[tr], forest["config"])
        rows["random_forest"] = random_forest.predict(rf, subset)
        print(f"Replayed both models through {rows.date.max().date()}", flush=True)
        outputs.append(rows)
    # The archived last fold is an independent check on training and feature order.
    saved = align(outputs[-1], validation)
    for name in ["lstm", "random_forest"]:
        np.testing.assert_allclose(outputs[-1][name], saved[name], rtol=1e-6, atol=1e-5)
    OUTPUT.mkdir(exist_ok=True, parents=True)
    pd.concat(outputs).to_parquet(OUTPUT / "reference.parquet", index=False)


if __name__ == "__main__":
    run()
