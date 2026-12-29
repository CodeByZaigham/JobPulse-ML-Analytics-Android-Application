"""Sequence model with a causal scale and calendar information known at forecast time."""
from typing import NamedTuple

import numpy as np
import pandas as pd
import torch
from torch import nn

from src.config import PROCESSED_DIR, REPORTS_DIR, ROOT
from src.features.prepare_demand import GROUP, HISTORY, LOOKBACK
from src.forecasting.calendar_features import calendar_features
from src.forecasting.data import INPUTS

MODEL_DIR = ROOT / "models" / "lstm"
WEIGHTS = MODEL_DIR / "vacancies.pt"
REPORT = REPORTS_DIR / "lstm"
OUTPUT = PROCESSED_DIR / "forecasts" / "lstm"
LAGS = np.arange(LOOKBACK, 0, -1)
MATCH = LAGS % 7 == 0
CALENDAR = ["holiday", "previous_day_holiday", "next_day_holiday", "last_week_holiday",
            "annual_sin", "annual_cos"]


class Inputs(NamedTuple):
    sequence: torch.Tensor
    context: torch.Tensor
    segment: torch.Tensor
    scale: torch.Tensor

    def subset(self, positions):
        return Inputs(*(array[positions] for array in self))


def vocabulary(train):
    return sorted(set(train[GROUP].itertuples(index=False, name=None)))


def _holiday_history(frame):
    """Look up historical holidays once per (calendar, date) and gather 30-day windows."""
    first = frame.date.min() - pd.Timedelta(days=LOOKBACK)
    days = pd.date_range(first, frame.date.max())
    result = np.empty((len(frame), LOOKBACK))
    calendars = frame.segment.where(frame.segment_type == "province", "national")
    for name, positions in calendars.groupby(calendars).indices.items():
        kind = "occupation" if name == "national" else "province"
        grid = pd.DataFrame({"date": days, "segment": name, "segment_type": kind})
        flags = calendar_features(grid).holiday.to_numpy()
        offsets = (frame.date.iloc[positions] - first).dt.days.to_numpy()
        result[positions] = flags[offsets[:, None] - LAGS]
    return result


def encode(frame, segments):
    """Read only keys and D-30 to D-1. Each scale depends solely on its own window."""
    data = frame[INPUTS].reset_index(drop=True)
    raw = data[HISTORY].to_numpy(dtype=float)
    if data.empty or data.isna().any().any() or not np.isfinite(raw).all() or (raw < 0).any():
        raise ValueError("Expected complete finite non-negative histories")
    lookup = {tuple(key): i for i, key in enumerate(segments)}
    ids = [lookup.get(key, -1) for key in data[GROUP].itertuples(index=False, name=None)]
    if -1 in ids:
        raise ValueError("Unknown segment. Use the series from the training panel")

    # Match the forest's robust scaling even for tiny or entirely inactive markets.
    weeks = raw[:, -28:].reshape(len(raw), 4, 7).mean(axis=2)
    scale = np.median(weeks, axis=1).clip(min=1.)
    relative = raw / scale[:, None]
    weekday = data.date.dt.day_of_week.to_numpy()
    past_weekday = (weekday[:, None] - LAGS) % 7
    angle = 2 * np.pi * past_weekday / 7
    sequence = np.stack([np.log1p(relative), np.sin(angle), np.cos(angle),
                         past_weekday >= 5, np.broadcast_to(MATCH, raw.shape),
                         _holiday_history(data)], axis=2)
    same_day = np.median(relative[:, MATCH], axis=1)
    context = np.column_stack([np.eye(7)[weekday], calendar_features(data)[CALENDAR],
                               np.log1p(scale) / 5, np.log1p(same_day)])
    return Inputs(torch.tensor(sequence, dtype=torch.float32),
                  torch.tensor(context, dtype=torch.float32),
                  torch.tensor(ids, dtype=torch.long),
                  torch.tensor(scale, dtype=torch.float32))


class VacancyLSTM(nn.Module):
    """One shared memory layer. Each example starts with fresh hidden and cell states."""

    def __init__(self, n_segments, hidden=24, dropout=.10, residual=False,
                 extra_channels=0, extra_context=0):
        super().__init__()
        self.residual = residual
        self.memory = nn.LSTM(input_size=6 + extra_channels, hidden_size=hidden, batch_first=True)
        self.embedding = nn.Embedding(n_segments, 4)
        self.head = nn.Sequential(nn.Linear(2 * hidden + 7 + len(CALENDAR) + 2 + 4 + extra_context, 32),
                                  nn.SiLU(), nn.Dropout(dropout), nn.Linear(32, 1))

    def forward(self, inputs):
        outputs, _ = self.memory(inputs.sequence)
        # Summarize both the latest state and the four states on matching weekdays.
        matched = outputs[:, -28::7].mean(dim=1)
        signals = torch.cat([outputs[:, -1], matched, inputs.context,
                             self.embedding(inputs.segment)], dim=1)
        value = self.head(signals).squeeze(1)
        if self.residual:
            value = value + torch.expm1(inputs.context[:, -1])
        return value


@torch.inference_mode()
def predict(model, inputs):
    model.eval()
    chunks = []
    for start in range(0, len(inputs.scale), 512):
        batch = inputs.subset(slice(start, start + 512))
        chunks.append(model(batch).clamp_min(0) * batch.scale)
    y = torch.cat(chunks)
    if not torch.isfinite(y).all():
        raise ValueError("Non-finite LSTM forecast")
    return y.numpy()
