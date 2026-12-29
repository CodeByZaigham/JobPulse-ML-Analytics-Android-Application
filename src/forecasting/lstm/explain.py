"""Replay the fitted PyTorch gates to explain actual predictions offline."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch.nn import functional as F

from src.features.prepare_demand import HISTORY
from src.forecasting.data import KEYS, load_examples
from src.forecasting.lstm.model import OUTPUT, REPORT, encode, predict
from src.forecasting.lstm.predict import load_model


@torch.inference_mode()
def trace(model, inputs):
    """Gate values are activations, not percentages of a feature's importance."""
    layer = model.memory
    x = inputs.sequence
    h = c = x.new_zeros(len(x), layer.hidden_size)
    states, history = [], []
    for step in x.unbind(1):
        gates = (F.linear(step, layer.weight_ih_l0, layer.bias_ih_l0)
                 + F.linear(h, layer.weight_hh_l0, layer.bias_hh_l0))
        i, f, g, o = gates.chunk(4, dim=1)  # PyTorch gate order
        i, f, g, o = i.sigmoid(), f.sigmoid(), g.tanh(), o.sigmoid()
        c = f * c + i * g
        h = o * c.tanh()
        history.append(torch.stack([f, i, g, o, c, h], dim=-1))
        states.append(h)
    expected, (_, final_cell) = layer(x)
    torch.testing.assert_close(torch.stack(states, dim=1), expected, atol=1e-5, rtol=1e-5)
    torch.testing.assert_close(c, final_cell[0], atol=1e-5, rtol=1e-5)
    return torch.stack(history, dim=1).numpy()


def run():
    torch.set_num_threads(2)
    model, meta = load_model()
    rows = pd.read_parquet(OUTPUT / "test.parquet")
    # Five month ends and the three largest aggregate squared-error days.
    spikes = (rows.lstm - rows.vacancies).pow(2).groupby(rows.date).sum().nlargest(3)
    selected = rows.loc[rows.date.dt.is_month_end | rows.date.isin(spikes.index)]
    history = load_examples(include_test=True)[[*KEYS, *HISTORY]]
    examples = selected.merge(history, on=KEYS, how="left", validate="one_to_one")
    inputs = encode(examples, meta["segments"])
    np.testing.assert_allclose(predict(model, inputs), examples.lstm, atol=.002, rtol=1e-5)
    activations = trace(model, inputs)
    cases = []
    for index, row in examples.iterrows():
        cases.append({
            "series": f"{row.segment_type.title()} · {row.segment}", "day": str(row.date.date()),
            "history": row[HISTORY].astype(int).tolist(), "scale": round(float(inputs.scale[index]), 2),
            "observed": int(row.vacancies), "forecast": round(float(row.lstm), 1),
            "forest": round(float(row.random_forest), 1), "median": float(row.weekday_median),
            "cells": activations[index].astype(float).round(4).tolist(),
        })
    template = Path(__file__).with_name("explorer.html").read_text(encoding="utf-8")
    payload = json.dumps(cases, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    page = template.replace("__CASES__", payload.replace("<", r"\u003c"))
    (REPORT / "forecast_explorer.html").write_text(page, encoding="utf-8")
    print(f"Verified {len(cases)} gate traces against PyTorch and the test predictions.")


if __name__ == "__main__":
    run()
