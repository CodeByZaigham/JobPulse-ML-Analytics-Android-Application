"""Select LSTM design and training duration by expanding-window validation."""
import hashlib
import json
import platform

import holidays
import numpy as np
import pandas as pd
import torch
from torch.nn import functional as F

from src.config import RANDOM_STATE
from src.features.prepare_demand import TEST_START
from src.forecasting.data import KEYS, load_examples
from src.forecasting.lstm.model import (MODEL_DIR, OUTPUT, REPORT, WEIGHTS, VacancyLSTM,
                                        encode, predict, vocabulary)
from src.forecasting.metrics import metrics
from src.forecasting.train import FOLD_STARTS

BATCH = 256
MAX_EPOCHS = 40
PATIENCE = 7
LEARNING_RATE = .004
BETA = .12


def configure():
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(RANDOM_STATE)


def folds(data):
    """Return positional indices. Test dates are never eligible for validation."""
    if data.date.max() >= pd.Timestamp(TEST_START):
        raise ValueError("Test dates are forbidden in LSTM selection")
    for start, end in zip(FOLD_STARTS, [*FOLD_STARTS[1:], TEST_START], strict=True):
        train = np.flatnonzero(data.date < start)
        val = np.flatnonzero((data.date >= start) & (data.date < end))
        if not len(train) or not len(val):
            raise ValueError("Incomplete chronological fold")
        yield train, val


def loss_per_row(prediction, count, scale, beta=BETA):
    # Smooth absolute error reduces sensitivity to large one-day hiring events.
    return F.smooth_l1_loss(prediction, count / scale, reduction="none", beta=beta)


class Fit:
    def __init__(self, inputs, counts, segments, config, *, seed=RANDOM_STATE, beta=BETA):
        self.seed, self.beta = seed, beta
        torch.manual_seed(seed)
        self.model = VacancyLSTM(len(segments), **config)
        self.optimizer = torch.optim.AdamW(self.model.parameters(), lr=LEARNING_RATE,
                                           weight_decay=.001)
        self.x = inputs
        self.y = counts
        # Use partial volume weighting so both small and large segments contribute.
        self.weight = inputs.scale.sqrt()
        self.weight /= self.weight.mean()

    def epoch(self, epoch):
        self.model.train()
        # The windows are independent. Only their batch order is shuffled.
        torch.manual_seed(self.seed + epoch)
        for group in self.optimizer.param_groups:
            group["lr"] = LEARNING_RATE * .5 ** ((epoch - 1) // 12)
        total = 0.
        for ix in torch.randperm(len(self.y)).split(BATCH):
            batch = self.x.subset(ix)
            self.optimizer.zero_grad(set_to_none=True)
            losses = loss_per_row(self.model(batch), self.y[ix], batch.scale, self.beta)
            loss = (losses * self.weight[ix]).mean()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1., error_if_nonfinite=True)
            self.optimizer.step()
            total += loss.item() * len(ix)
        return total / len(self.y)


def validate(data, x, y, segments, config, splits):
    """Use one common epoch across folds. Keep the forecasts at the best pooled MAE."""
    runs = [(Fit(x.subset(tr), y[tr], segments, config), x.subset(val), val)
            for tr, val in splits]
    history = []
    best = None
    name = "correction" if config["residual"] else "direct"
    for epoch in range(1, MAX_EPOCHS + 1):
        rows, forecasts = [], []
        for fit, valid, indices in runs:
            loss = fit.epoch(epoch)
            p = predict(fit.model, valid)
            forecasts.append(p)
            validation = data.iloc[indices]
            rows.append({"design": name, "epoch": epoch,
                         "first": str(validation.date.min().date()),
                         "last": str(validation.date.max().date()),
                         "train_n": len(fit.y), "train_loss": loss,
                         **metrics(y[indices].numpy(), p)})
        history.extend(rows)
        pooled = np.average([row["mae"] for row in rows], weights=[r["n"] for r in rows])
        print(f"{name:10} epoch {epoch:2}  pooled MAE {pooled:.3f}  "
              f"latest MAE {rows[-1]['mae']:.3f}", flush=True)
        if best is None or pooled < best["mae"]:
            best = {"name": name, "config": config, "epoch": epoch, "mae": float(pooled),
                    "predictions": forecasts[-1], "rows": rows}
        if epoch - best["epoch"] >= PATIENCE:
            break
    return best, history


def run():
    configure()
    data = load_examples().reset_index(drop=True)
    splits = list(folds(data))
    segments = vocabulary(data.iloc[splits[0][0]])
    x = encode(data, segments)
    y = torch.tensor(data.vacancies.to_numpy(), dtype=torch.float32)
    REPORT.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    options, history = [], []
    for residual in (False, True):
        config = dict(hidden=24, dropout=.10, residual=residual)
        best, curve = validate(data, x, y, segments, config, splits)
        options.append(best)
        history.extend(curve)
        pd.DataFrame(history).to_csv(REPORT / "learning_curves.csv", index=False)

    selected = min(options, key=lambda entry: entry["mae"])
    pd.DataFrame([r for option in options for r in option["rows"]]).to_csv(
        REPORT / "validation_folds.csv", index=False)
    validation = data.iloc[splits[-1][1]][[*KEYS, "vacancies"]].copy()
    validation["lstm"] = selected["predictions"]
    validation.to_parquet(OUTPUT / "selected_validation.parquet", index=False)
    print(f"Refitting {selected['name']} for {selected['epoch']} epochs on {len(data)} examples",
          flush=True)
    refit = Fit(x, y, segments, selected["config"])
    for epoch in range(1, selected["epoch"] + 1):
        refit.epoch(epoch)
    metadata = {
        "design": selected["name"], "config": selected["config"], "segments": segments,
        "parameters": sum(p.numel() for p in refit.model.parameters()),
        "seed": RANDOM_STATE, "epochs": selected["epoch"], "patience": PATIENCE,
        "max_epochs": MAX_EPOCHS, "batch_size": BATCH, "learning_rate": LEARNING_RATE,
        "smooth_l1_beta": BETA, "refit_through": str(data.date.max().date()),
        "refit_rows": len(data), "pooled_validation_mae": selected["mae"],
        "python": platform.python_version(), "torch": str(torch.__version__),
        "holidays": holidays.__version__,
    }
    torch.save(refit.model.state_dict(), WEIGHTS)
    metadata["sha256"] = hashlib.sha256(WEIGHTS.read_bytes()).hexdigest()
    restored = VacancyLSTM(len(segments), **selected["config"])
    restored.load_state_dict(torch.load(WEIGHTS, map_location="cpu", weights_only=True))
    sample = x.subset(splits[-1][1])
    np.testing.assert_allclose(predict(refit.model, sample), predict(restored, sample), atol=1e-5)
    (MODEL_DIR / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print("Checkpoint verified", flush=True)


if __name__ == "__main__":
    run()
