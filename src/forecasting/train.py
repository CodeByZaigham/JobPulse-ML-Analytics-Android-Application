"""Select on validation, freeze the choices, then refit through June. No test rows."""
import hashlib
import json
import platform

import joblib
import numpy as np
import pandas as pd
import sklearn

from src.config import RANDOM_STATE
from src.forecasting import baselines, random_forest
from src.forecasting.data import INPUTS, MODEL, MODEL_DIR, PREDICTIONS, REPORT, load_examples
from src.forecasting.metrics import metrics, record


def select(train, validation, configs):
    if train.date.max() >= validation.date.min():
        raise ValueError("Training must strictly precede validation")
    predictions = baselines.predict(validation)
    baseline = min(predictions, key=lambda col: metrics(validation.vacancies, predictions[col])["mae"])
    trials = []
    best_error = np.inf
    for number, config in enumerate(configs, 1):
        model = random_forest.fit(train, config)
        forecast = random_forest.predict(model, validation)
        score = metrics(validation.vacancies, forecast)
        trials.append({"trial": number, **config, **score})
        print(f"Trial {number:02d}  MAE {score['mae']:.3f}  {config['scope']} / {config['target']}",
              flush=True)
        if score["mae"] < best_error:
            best_error, best = score["mae"], number
            predictions["random_forest"] = forecast
        del model
    return baseline, best, predictions, pd.DataFrame(trials)


def run():
    frame = load_examples()
    train = frame.loc[frame.split == "train"]
    validation = frame.loc[frame.split == "validation"]
    configs = list(random_forest.candidates())
    baseline, best, predictions, trials = select(train, validation, configs)
    record(validation, predictions, PREDICTIONS, REPORT, "validation")
    trials.to_csv(REPORT / "validation_trials.csv", index=False, float_format="%.8f")
    config = configs[best - 1]
    print(f"Selected trial {best}, benchmark {baseline}. Refitting on {len(frame):,} rows.", flush=True)
    final = random_forest.fit(frame, config)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    random_forest.importances(final).to_csv(REPORT / "feature_importance.csv", index=False)
    joblib.dump(final, MODEL, compress=3)
    restored = joblib.load(MODEL)
    np.testing.assert_allclose(random_forest.predict(restored, validation),
                               random_forest.predict(final, validation), atol=1e-10)
    metadata = {
        "task": "next-day vacancies per segment", "forecast_horizon_days": 1,
        "selection": "minimum validation MAE across segment-days, first trial breaks ties",
        "baseline": baseline, "trial": best, "config": config, "seed": RANDOM_STATE,
        "train_rows": len(train), "validation_rows": len(validation),
        "train_through": str(train.date.max().date()), "refit_through": str(frame.date.max().date()),
        "refit_rows": len(frame), "inputs": INPUTS,
        "python": platform.python_version(), "sklearn": sklearn.__version__,
        "numpy": np.__version__, "pandas": pd.__version__, "joblib": joblib.__version__,
        "model_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Verified saved forest at {MODEL}")


if __name__ == "__main__":
    run()
