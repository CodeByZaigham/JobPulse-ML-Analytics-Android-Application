"""Reload the CPU checkpoint and forecast the next day for every series."""
import hashlib
import json

import holidays
import pandas as pd
import torch

from src.config import DEMAND_FILE
from src.forecasting.data import KEYS, windows
from src.forecasting.lstm.model import (MODEL_DIR, REPORT, WEIGHTS, VacancyLSTM, encode,
                                        predict)


def load_model():
    meta = json.loads((MODEL_DIR / "metadata.json").read_text())
    if meta["sha256"] != hashlib.sha256(WEIGHTS.read_bytes()).hexdigest():
        raise ValueError("LSTM weights do not match metadata")
    if meta["torch"] != str(torch.__version__) or meta["holidays"] != holidays.__version__:
        raise ValueError("Restore the locked PyTorch and holiday versions before replaying")
    model = VacancyLSTM(len(meta["segments"]), **meta["config"])
    model.load_state_dict(torch.load(WEIGHTS, weights_only=True, map_location="cpu"))
    return model.eval(), meta


def next_day(panel, model, meta):
    if panel.date.max() < pd.Timestamp(meta["refit_through"]):
        raise ValueError("Forecast origin predates fitted weights")
    frame = windows(panel, next_day=True)
    result = frame[KEYS].copy()
    result["lstm"] = predict(model, encode(frame, meta["segments"]))
    return result


def run():
    torch.set_num_threads(2)
    model, meta = load_model()
    result = next_day(pd.read_parquet(DEMAND_FILE, columns=[*KEYS, "vacancies"]), model, meta)
    REPORT.mkdir(parents=True, exist_ok=True)
    result.to_csv(REPORT / "next_day.csv", index=False, float_format="%.4f")
    print(result.to_string(index=False, float_format=lambda v: f"{v:.1f}"))


if __name__ == "__main__":
    run()
