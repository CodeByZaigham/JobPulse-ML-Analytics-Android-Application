"""Use a locally trained, frozen forest for a one-day-ahead forecast."""
import hashlib
import json

import holidays
import joblib
import pandas as pd
import sklearn

from src.config import DEMAND_FILE
from src.forecasting import baselines, random_forest
from src.forecasting.data import KEYS, MODEL, MODEL_DIR, REPORT, windows


def load_model():
    """Only load trusted local artifacts. A checksum detects accidental mismatches."""
    meta = json.loads((MODEL_DIR / "metadata.json").read_text())
    if meta["sklearn"] != sklearn.__version__:
        raise ValueError("scikit-learn version changed. Restore the lock file or retrain")
    if meta.get("holidays", holidays.__version__) != holidays.__version__:
        raise ValueError("Holiday calendar version changed. Restore the lock file or retrain")
    if hashlib.sha256(MODEL.read_bytes()).hexdigest() != meta["model_sha256"]:
        raise ValueError("The saved estimator does not match its metadata")
    return joblib.load(MODEL), meta


def forecasts(model, frame):
    result = baselines.predict(frame)
    result["random_forest"] = random_forest.predict(model, frame)
    return result


def next_day(model, panel):
    inputs = windows(panel, next_day=True)
    return pd.concat([inputs[KEYS], forecasts(model, inputs)], axis=1)


def run():
    model, meta = load_model()
    panel = pd.read_parquet(DEMAND_FILE, columns=[*KEYS, "vacancies"])
    if panel.date.max() < pd.Timestamp(meta["refit_through"]):
        raise ValueError("Model was fitted after the forecast origin")
    result = next_day(model, panel)
    REPORT.mkdir(parents=True, exist_ok=True)
    result.to_csv(REPORT / "next_day.csv", index=False, float_format="%.4f")
    print(result.to_string(index=False, float_format=lambda value: f"{value:.1f}"))


if __name__ == "__main__":
    run()
