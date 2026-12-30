"""Read and reconcile one export at startup. No raw postings or model deserialization."""
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import numpy as np
import pandas as pd

from src.features.occupation_features import BROAD_CATEGORIES
from src.forecasting.calendar_features import REGIONS
from src.forecasting.data import KEYS
from src.forecasting.metrics import scores

from . import schemas as s

MARKETS = {
    ("province", code): s.Market(segment_type="province", segment_id=code, name=name)
    for name, code in REGIONS.items()
}
for code, name in {**BROAD_CATEGORIES, "unclassified": "Not classified"}.items():
    MARKETS["occupation", code] = s.Market(segment_type="occupation", segment_id=code, name=name)

BY_NAME = {(m.segment_type, m.name): key for key, m in MARKETS.items()}
MODEL_NAMES = {
    "random_forest": "Random Forest",
    "lstm": "LSTM",
    "rf_plus": "Random Forest with posting history",
    "lstm_plus": "LSTM pair with posting history",
    "ensemble": "Combined forecast",
}
MODELS = [s.Model(id=key, name=value, is_default=key == "ensemble")
          for key, value in MODEL_NAMES.items()]
SALARY_GROUPS = {"provinces": "province", "occupations": "noc_broad_name",
                 "education": "education", "experience": "experience"}
Key = tuple[str, str]


@dataclass(frozen=True)
class Snapshot:
    metadata: s.Metadata
    dashboard: s.Dashboard
    # Indexed from data_from and test_from respectively, one row per calendar day.
    demand: dict[Key, tuple[tuple[int, int], ...]]
    rankings: dict[str, list[s.Ranking]]
    salaries: dict[str, s.Salaries]
    forecasts: dict[Key, dict[str, float]]
    history: dict[Key, dict[str, tuple[s.Observation, ...]]]
    metrics: dict[tuple[str | None, str | None, str], s.Metrics]


def require(ok, problem):
    if not ok:
        raise ValueError(problem)


def check_calendar(frame, first, last):
    require(not frame.duplicated(KEYS).any() and not frame[KEYS].isna().any().any(),
            "Missing or duplicate market date")
    days = pd.date_range(first, last)
    require(len(days) > 0 and frame.date.isin(days).all(), "Unexpected calendar dates")
    groups = frame.groupby(KEYS[:2], observed=True).size()
    require(set(groups.index) == set(BY_NAME) and (groups == len(days)).all(),
            "Incomplete market coverage")


def check_predictions(frame):
    values = frame[list(MODEL_NAMES)].to_numpy(dtype=float)
    require(np.isfinite(values).all() and (values >= 0).all(), "Invalid forecast")
    expected = (frame.rf_plus.astype(float) + frame.lstm_plus.astype(float)) / 2
    require(np.allclose(expected, frame.ensemble, atol=1.1e-6, rtol=0),
            "Selected values disagree with the two updated models")


def load_scores(test, reported):
    """Recompute all test scores and check the report before exposing its values."""
    keys = ["segment_type", "segment", "model"]
    actual = scores(test, list(MODEL_NAMES)).set_index(keys).sort_index()
    published = reported.replace({"model": {"selected": "ensemble"}}).set_index(keys).sort_index()
    require(actual.index.equals(published.index) and
            np.allclose(actual, published[actual.columns], rtol=0, atol=1e-8, equal_nan=True),
            "Metrics disagree with the historical forecasts")
    result = {}
    for (kind, name, model), row in published.iterrows():
        group = None if kind == "all" else kind
        code = None if name == "all" else BY_NAME[kind, name][1]
        result[group, code, model] = s.Metrics(
            model=model, **{k: None if pd.isna(v) else v for k, v in row.items()})
    return result


def load_salaries(csv, coverage):
    result = {}
    for dimension, column in SALARY_GROUPS.items():
        table = csv(f"reports/eda/tables/salary_by_{column}.csv")
        require(not table.empty and table[column].is_unique and not table.isna().any().any(),
                "Missing salary observations or duplicate group")
        items = []
        for name, n, p25, median, p75 in table[[column, "postings", "p25", "median", "p75"]].values:
            require(n >= 10 and p25 <= median <= p75, "Invalid salary summary")
            code = None
            if dimension in ("provinces", "occupations"):
                code = BY_NAME[dimension[:-1], name][1]
            items.append(s.Salary(name=name, segment_id=code, postings_with_salary=n,
                                  p25=p25, median=median, p75=p75))
        result[dimension] = s.Salaries(**coverage, dimension=dimension, items=items,
                                       currency="CAD", basis="annual_full_time_equivalent")
    return result


def load_snapshot(root: Path) -> Snapshot:
    digest = hashlib.sha256()

    def read(path):
        body = (root / path).read_bytes()
        digest.update(hashlib.sha256(body).digest())
        return body

    def csv(path):
        return pd.read_csv(BytesIO(read(path)), encoding="utf-8-sig")

    totals = json.loads(read("reports/cleaning/cleaning_summary.json"))
    model = json.loads(read("models/ensemble/metadata.json"))
    require(model["selected"] == "enriched_mean" and model["components"] == ["rf_plus", "lstm_plus"],
            "Recheck model mapping for this export")
    panel = pd.read_parquet(BytesIO(read("data/processed/forecasts/ensemble/demand_counts.parquet")),
                            columns=[*KEYS, "postings", "vacancies"]).sort_values(KEYS)
    test = pd.read_parquet(BytesIO(read("data/processed/forecasts/ensemble/test.parquet")))
    test = test.rename(columns={"selected": "ensemble"}).sort_values(KEYS)
    future = csv("reports/ensemble/next_day.csv").rename(columns={"selected": "ensemble"})
    future["date"] = pd.to_datetime(future.date, format="%Y-%m-%d")
    first, last = panel.date.min().date(), panel.date.max().date()
    trained = date.fromisoformat(model["refit_through"])
    test_start, tomorrow = trained + timedelta(days=1), last + timedelta(days=1)
    require(first <= trained < last, "Invalid model cutoff")
    check_calendar(panel, first, last)
    check_calendar(test, test_start, last)
    check_calendar(future, tomorrow, tomorrow)
    check_predictions(test)
    check_predictions(future)

    counts = ["postings", "vacancies"]
    require(all(pd.api.types.is_integer_dtype(panel[c]) for c in counts)
            and not panel[counts].isna().any().any()
            and (panel.postings >= 0).all() and (panel.vacancies >= panel.postings).all(),
            "Invalid counts in demand panel")
    observed = panel.set_index(KEYS).vacancies.reindex(test.set_index(KEYS).index)
    require(np.array_equal(observed, test.vacancies), "Historical actuals disagree with demand")
    # An occupation includes the unclassified bucket. Provinces exclude missing locations.
    national = panel[panel.segment_type == "occupation"].groupby("date")[counts].sum()
    daily = csv("reports/eda/tables/daily_postings.csv")
    require(np.array_equal(daily.date, national.index.strftime("%Y-%m-%d")) and
            np.array_equal(daily[counts], national), "National totals disagree with EDA")
    geo = panel[panel.segment_type == "province"].groupby("date")[counts].sum()
    require((geo <= national).all().all(), "Provincial totals exceed national counts")
    require(national.postings.sum() == totals["rows_out"] <= totals["rows_in"],
            "Posting totals disagree with the cleaning report")

    coverage = dict(data_from=first, data_through=last)
    dashboard = s.Dashboard(**coverage, raw_rows=totals["rows_in"], days=len(national),
                            postings=totals["rows_out"], vacancies=national.vacancies.sum(),
                            province_count=len(REGIONS), occupation_count=len(BROAD_CATEGORIES) + 1,
                            postings_without_province=(national.postings - geo.postings).sum())
    demand, rankings = {}, {"province": [], "occupation": []}
    for key, group in panel.groupby(KEYS[:2], observed=True):
        code = BY_NAME[key]
        demand[code] = tuple(group[counts].itertuples(index=False, name=None))
        rankings[key[0]].append(s.Ranking(market=MARKETS[code], postings=group.postings.sum(),
                                           vacancies=group.vacancies.sum()))
    for ranking in rankings.values():
        ranking.sort(key=lambda item: (-item.vacancies, item.market.segment_id))

    forecasts = {BY_NAME[row.segment_type, row.segment]: {k: float(row[k]) for k in MODEL_NAMES}
                 for _, row in future.iterrows()}
    history = {}
    for key, group in test.groupby(KEYS[:2], observed=True):
        dates = group.date.dt.date
        history[BY_NAME[key]] = {
            name: tuple(s.Observation(forecast_date=day, actual_vacancies=y, predicted_vacancies=p)
                        for day, y, p in zip(dates, group.vacancies, group[name], strict=True))
            for name in MODEL_NAMES
        }
    metrics = load_scores(test, csv("reports/ensemble/test_metrics.csv"))
    salaries = load_salaries(csv, coverage)
    metadata = s.Metadata(**coverage, source="Canada Job Bank", forecast_date=tomorrow,
                          forecast_horizon_days=1, training_through=trained,
                          test_from=test_start, test_through=last, default_model="ensemble",
                          snapshot_id=digest.hexdigest()[:16])
    return Snapshot(metadata, dashboard, demand, rankings, salaries, forecasts, history, metrics)
