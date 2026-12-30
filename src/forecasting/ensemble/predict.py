"""Replay the selected specification with the same lag construction as training."""
import argparse
import json

import holidays
import joblib
import numpy as np
import pandas as pd
import sklearn
import torch

from src.config import DEMAND_FILE, ROOT
from src.forecasting import predict as forest, random_forest
from src.forecasting.data import KEYS, windows
from src.forecasting.ensemble import MODELS, OUTPUT, REPORT, RF_PLUS, lstm_plus_path
from src.forecasting.ensemble.features import attach, enrich
from src.forecasting.ensemble.selection import BLENDS, ENRICHED, choose, combine
from src.forecasting.ensemble.train import checksum
from src.forecasting.lstm import model, predict as neural


def load(*, selected_only=False):
    torch.set_num_threads(2)
    meta = json.loads((MODELS / "metadata.json").read_text())
    if (meta["torch"] != str(torch.__version__) or meta["sklearn"] != sklearn.__version__
            or meta["holidays"] != holidays.__version__):
        raise ValueError("Restore the locked package versions before replay")
    path = REPORT / "validation.csv"
    winner = meta["selected"]
    if (checksum(path) != meta["validation_sha256"] or choose(pd.read_csv(path)) != winner
            or list(BLENDS.get(winner, (winner,))) != meta["components"]):
        raise ValueError("Model selection differs from the validation record")

    def verified(artifact):
        name = artifact.relative_to(ROOT).as_posix()
        if checksum(artifact) != meta["sha256"].get(name):
            raise ValueError(f"Artifact changed since selection: {name}")
        return artifact

    models = {}
    for key, module, artifact in (("random_forest", forest, forest.MODEL),
                                  ("lstm", neural, neural.WEIGHTS)):
        if selected_only and key not in meta["components"]:
            continue
        verified(module.MODEL_DIR / "metadata.json")
        verified(artifact)
        models[key], source = module.load_model()
        if any(source[field] != meta[field] for field in ("refit_through", "refit_rows")):
            raise ValueError("Original and refitted models use different training periods")
        if key == "lstm" and meta["segments"] != source["segments"]:
            raise ValueError("Segment mapping changed")
    if "rf_plus" in meta["components"]:
        models["rf_plus"] = joblib.load(verified(RF_PLUS))
    if "lstm_plus" in meta["components"]:
        models["lstm_plus"] = []
        for member in meta["lstm_plus"]["members"]:
            network = model.VacancyLSTM(len(meta["segments"]), **meta["lstm_plus"]["config"])
            weights = verified(lstm_plus_path(member["seed"]))
            network.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
            models["lstm_plus"].append(network.eval())
    return models, meta


def forecasts(frame, models, meta):
    if frame.date.min() <= pd.Timestamp(meta["refit_through"]):
        raise ValueError("Forecast dates must follow the training period")
    segments = meta["segments"]
    result = pd.DataFrame(index=frame.index)
    if "random_forest" in models:
        result["random_forest"] = random_forest.predict(models["random_forest"], frame)
    if "lstm" in models:
        result["lstm"] = model.predict(models["lstm"], model.encode(frame, segments))
    if set(ENRICHED).intersection(meta["components"]):
        inputs, context = enrich(frame, segments)
        if context.columns.tolist() != meta["context"]:
            raise ValueError("Extra input order has changed")
        if "rf_plus" in models:
            result["rf_plus"] = random_forest.predict(models["rf_plus"], frame, extra=context)
        if "lstm_plus" in models:
            result["lstm_plus"] = np.mean([model.predict(net, inputs)
                                           for net in models["lstm_plus"]], axis=0)
    result["selected"] = combine(result, meta["selected"])
    return result


def next_day(panel, models, meta):
    frame = attach(windows(panel, next_day=True), panel, next_day=True)
    if sorted(frame[KEYS[:-1]].values.tolist()) != meta["segments"]:
        raise ValueError("Need every trained market for national totals")
    return pd.concat([frame[KEYS], forecasts(frame, models, meta)], axis=1)


def run(*, selected_only=False):
    models, meta = load(selected_only=selected_only)
    source = OUTPUT / "demand_counts.parquet" if selected_only else DEMAND_FILE
    panel = pd.read_parquet(source, columns=[*KEYS, "vacancies", "postings"])
    result = next_day(panel, models, meta)
    # FastAPI needs all five columns in its comparison report.
    if not selected_only:
        result.to_csv(REPORT / "next_day.csv", index=False, float_format="%.6f")
    print(result.to_string(index=False, float_format=lambda x: f"{x:.1f}"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selected-only", action="store_true",
                        help="Print predictions with only the selected checkpoints, preserving reports.")
    run(selected_only=parser.parse_args().selected_only)
