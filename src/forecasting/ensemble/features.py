"""Inputs available at the end of yesterday, plus the forecast date's calendar."""
import numpy as np
import pandas as pd
import torch

from src.config import DEMAND_FILE
from src.features.prepare_demand import HISTORY, TEST_START
from src.forecasting.calendar_features import calendar_features
from src.forecasting.data import KEYS, load_examples, windows
from src.forecasting.lstm.model import Inputs, LAGS, MATCH, encode

ADS = [f"postings_lag_{i}" for i in LAGS]
NATIONAL = [f"canada_lag_{i}" for i in LAGS]


def attach(frame, panel, *, next_day=False):
    """Create posting lags with the same calendar checks as vacancy lags."""
    counts = panel[[*KEYS, "postings"]].rename(columns={"postings": "vacancies"})
    lags = windows(counts, next_day=next_day)[[*KEYS, *HISTORY]]
    # Occupations include unclassified ads. Adding provinces would count ads twice.
    canada = lags.loc[lags.segment_type == "occupation"].groupby("date")[HISTORY].sum()
    if canada.empty:
        raise ValueError("Need occupation histories for national posting counts")
    canada.columns = NATIONAL
    lags = lags.rename(columns=dict(zip(HISTORY, ADS, strict=True)))
    result = frame.merge(lags, on=KEYS, how="left", validate="one_to_one")
    result = result.join(canada, on="date", validate="many_to_one")
    if result[ADS + NATIONAL].isna().any().any():
        raise ValueError("Missing posting history")
    return result


def examples(*, include_test=False):
    data = load_examples(include_test=include_test)
    filters = None if include_test else [("date", "<", pd.Timestamp(TEST_START))]
    panel = pd.read_parquet(DEMAND_FILE, columns=[*KEYS, "postings"], filters=filters)
    return attach(data, panel)


def _level(history):
    weeks = history[:, -28:].reshape(len(history), 4, 7)
    return np.median(weeks.mean(axis=2), axis=1).clip(min=1.)[:, None]


def enrich(frame, segments):
    """Give both models recent ad volumes, working-day levels and closure effects."""
    base = encode(frame, segments)
    scale = base.scale.numpy()[:, None]
    vacancies = frame[HISTORY].to_numpy(dtype=float) / scale
    ads = frame[ADS].to_numpy(dtype=float)
    canada = frame[NATIONAL].to_numpy(dtype=float)
    if not np.isfinite([ads, canada]).all() or (ads < 0).any() or (canada < 0).any():
        raise ValueError("Invalid posting lags")
    local = ads / _level(ads)
    national = canada / _level(canada)
    channels = np.log1p(np.stack([local, ads / scale, national], axis=2))
    dates = frame.date
    days = (dates.dt.day_of_week.to_numpy()[:, None] - LAGS) % 7
    # The last 28 days always have exactly 20 weekdays and 8 weekend days.
    def recent(series, weekday=True):
        mask = (days[:, -28:] < 5) == weekday
        return series[:, -28:][mask].reshape(len(frame), -1)

    business = recent(vacancies)
    context = pd.DataFrame({
        "weekday_level": np.median(business, axis=1),
        "recent_weekday_level": np.median(business[:, -5:], axis=1),
        "weekend_level": np.median(recent(vacancies, False), axis=1),
        "matching_day_ads": np.median(local[:, MATCH], axis=1),
        "recent_ads": np.median(recent(local)[:, -5:], axis=1),
        "recent_canada_ads": np.median(recent(national)[:, -5:], axis=1),
        "yesterday_ads": local[:, -1],
        "yesterday_canada_ads": national[:, -1],
        "ads_per_vacancy": (_level(ads) / scale).ravel(),
    }, index=frame.index)
    context = np.log1p(context)
    calendar = pd.DataFrame({"date": dates, "segment_type": "occupation", "segment": "Canada"})
    context["national_holiday"] = calendar_features(calendar).holiday
    context["year_end"] = ((dates.dt.month == 12) & (dates.dt.day >= 24)).astype(float)
    extra = torch.tensor(context.to_numpy(), dtype=torch.float32)
    # Preserve the original final context feature used by the optional residual head.
    combined = Inputs(torch.cat([base.sequence, torch.tensor(channels, dtype=torch.float32)], 2),
                      torch.cat([extra, base.context], 1), base.segment, base.scale)
    return combined, context
