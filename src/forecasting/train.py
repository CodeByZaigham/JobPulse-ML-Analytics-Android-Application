"""Select on validation, freeze the choices, then refit through June. No test rows."""
import argparse
import hashlib
import json
import platform

import holidays
import joblib
import numpy as np
import pandas as pd
import sklearn

from src.config import RANDOM_STATE
from src.features.prepare_demand import TEST_START, VALIDATION_START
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


FOLD_STARTS = ("2025-03-01", "2025-08-01", VALIDATION_START)


def choose_variant(scores):
    """Require a material gain and consistency before replacing the original."""
    mae = scores.pivot(index="fold_start", columns="variant", values="mae").sort_index()
    grouped = scores.assign(absolute=scores.mae * scores.n, squared=scores.rmse**2 * scores.n)
    totals = grouped.groupby("variant")[["absolute", "squared", "n"]].sum()
    pooled = totals.absolute / totals.n
    rmse = np.sqrt(totals.squared / totals.n)
    wins = mae.lt(mae.original, axis=0)
    keep = ((pooled <= .99 * pooled.original) & (rmse <= 1.01 * rmse.original)
            & (wins.sum() >= 2) & wins.iloc[-1])
    return pooled[keep].idxmin() if keep.any() else "original"


def compare(frame, configs):
    """Fit each variant only on dates strictly before the start of each fold."""
    if frame.date.max() >= pd.Timestamp(TEST_START):
        raise ValueError("Test dates are forbidden in model selection")
    rows = []
    for start, stop in zip(FOLD_STARTS, [*FOLD_STARTS[1:], TEST_START], strict=True):
        train = frame.loc[frame.date < start]
        validation = frame.loc[(frame.date >= start) & (frame.date < stop)]
        if train.empty or validation.empty or train.date.max() >= validation.date.min():
            raise ValueError("Invalid chronological fold")
        forecasts = {}
        for config in configs:
            name = config["variant"]
            model = random_forest.fit(train, config)
            forecasts[name] = random_forest.predict(model, validation)
            score = metrics(validation.vacancies, forecasts[name])
            rows.append({"fold_start": start, "fold_end": str(validation.date.max().date()),
                         "train_rows": len(train), "variant": name, **score})
            print(f"{start} {name} MAE {score['mae']:.3f}, RMSE {score['rmse']:.3f}", flush=True)
    scores = pd.DataFrame(rows)
    winner = choose_variant(scores)
    # The last fold is the original validation period. No test rows are needed.
    predictions = baselines.predict(validation)
    baseline = min(predictions, key=lambda k: metrics(validation.vacancies, predictions[k])["mae"])
    predictions["random_forest"] = forecasts[winner]
    return baseline, winner, predictions, scores


def run(repeat_initial_search=False):
    frame = load_examples()
    train = frame.loc[frame.split == "train"]
    validation = frame.loc[frame.split == "validation"]
    REPORT.mkdir(parents=True, exist_ok=True)
    if repeat_initial_search:
        # Reproduce the earlier experiment separately from the fixed comparison.
        _, _, _, trials = select(train, validation, list(random_forest.original_candidates()))
        trials.to_csv(REPORT / "validation_trials.csv", index=False, float_format="%.8f")
    configs = list(random_forest.candidates())
    baseline, best, predictions, scores = compare(frame, configs)
    record(validation, predictions, PREDICTIONS, REPORT, "validation")
    scores.to_csv(REPORT / "rolling_validation.csv", index=False, float_format="%.8f")
    config = next(c for c in configs if c["variant"] == best)
    print(f"Selected {best}, benchmark {baseline}. Refitting on {len(frame):,} rows.", flush=True)
    final = random_forest.fit(frame, config)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    random_forest.importances(final).to_csv(REPORT / "feature_importance.csv", index=False)
    joblib.dump(final, MODEL, compress=3)
    restored = joblib.load(MODEL)
    np.testing.assert_allclose(random_forest.predict(restored, validation),
                               random_forest.predict(final, validation), atol=1e-10)
    metadata = {
        "task": "next-day vacancies per segment", "forecast_horizon_days": 1,
        "selection": "expanding-window MAE with consistency and RMSE safeguards",
        "baseline": baseline, "variant": best, "config": config, "seed": RANDOM_STATE,
        "train_rows": len(train), "validation_rows": len(validation),
        "train_through": str(train.date.max().date()), "refit_through": str(frame.date.max().date()),
        "refit_rows": len(frame), "inputs": INPUTS,
        "python": platform.python_version(), "sklearn": sklearn.__version__,
        "holidays": holidays.__version__, "numpy": np.__version__, "pandas": pd.__version__, "joblib": joblib.__version__,
        "model_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
    }
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(f"Verified saved forest at {MODEL}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat-initial-search", action="store_true")
    run(parser.parse_args().repeat_initial_search)
