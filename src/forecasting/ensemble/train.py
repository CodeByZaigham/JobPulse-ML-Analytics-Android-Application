"""Lock the validation decision and refit only the required additional components."""
import hashlib
import json

import holidays
import joblib
import numpy as np
import pandas as pd
import sklearn
import torch

from src.config import ROOT
from src.forecasting import random_forest
from src.forecasting.data import MODEL, MODEL_DIR
from src.forecasting.ensemble import MODELS, REPORT, RF_PLUS, lstm_plus_path
from src.forecasting.ensemble.selection import BLENDS, select
from src.forecasting.ensemble.validation import FOREST, MEMBERS, setup
from src.forecasting.lstm import model
from src.forecasting.lstm.train import Fit


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run():
    data, splits, segments, x, context, y, config = setup()
    winner = select(data)
    names = BLENDS.get(winner, (winner,))
    curve = pd.read_csv(REPORT / "learning_curve.csv")
    epoch = int(curve.loc[curve.rmse.idxmin(), "epoch"])
    MODELS.mkdir(exist_ok=True, parents=True)
    artifacts = [MODEL, MODEL_DIR / "metadata.json", model.WEIGHTS, model.MODEL_DIR / "metadata.json"]
    sample = splits[-1][1]
    if "rf_plus" in names:
        forest = random_forest.fit(data, FOREST, extra=context)
        path = RF_PLUS
        joblib.dump(forest, path, compress=3)
        artifacts.append(path)
        before = random_forest.predict(forest, data.iloc[sample], extra=context.iloc[sample])
        after = random_forest.predict(joblib.load(path), data.iloc[sample], extra=context.iloc[sample])
        np.testing.assert_allclose(before, after, atol=1e-8)
    if "lstm_plus" in names:
        for spec in MEMBERS:
            fit = Fit(x, y, segments, config, **spec)
            for step in range(1, epoch + 1):
                fit.epoch(step)
            path = lstm_plus_path(spec["seed"])
            torch.save(fit.model.state_dict(), path)
            artifacts.append(path)
            restored = model.VacancyLSTM(len(segments), **config)
            restored.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
            np.testing.assert_allclose(model.predict(fit.model, x.subset(sample)),
                                       model.predict(restored, x.subset(sample)), atol=1e-5)
            print(f"Verified seed {spec['seed']} after {epoch} epochs", flush=True)
    meta = {
        "selected": winner, "components": names, "segments": segments,
        "refit_through": str(data.date.max().date()), "refit_rows": len(data),
        "lstm_plus": {"config": config, "members": MEMBERS, "epochs": epoch},
        "rf_plus": FOREST, "context": context.columns.tolist(),
        "validation_sha256": checksum(REPORT / "validation.csv"),
        "sha256": {path.relative_to(ROOT).as_posix(): checksum(path) for path in artifacts},
        "torch": str(torch.__version__), "sklearn": sklearn.__version__,
        "holidays": holidays.__version__,
    }
    (MODELS / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n")
    print("Selection and refit complete", flush=True)


if __name__ == "__main__":
    run()
