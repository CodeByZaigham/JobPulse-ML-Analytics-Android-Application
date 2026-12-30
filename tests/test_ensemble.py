import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch", reason="Ensemble uses the optional LSTM environment")

from src.forecasting import random_forest
from src.forecasting.data import KEYS, windows
from src.forecasting.ensemble import OUTPUT, REPORT, predict
from src.forecasting.ensemble.evaluate import paired
from src.forecasting.ensemble.features import ADS, NATIONAL, attach, enrich
from src.forecasting.ensemble.predict import forecasts, next_day
from src.forecasting.ensemble.selection import choose, combine, summarize, validate_rows
from src.forecasting.ensemble.validation import FOREST
from src.forecasting.lstm.model import VacancyLSTM, vocabulary
from src.forecasting.lstm.train import configure
from src.forecasting.metrics import metrics


@pytest.fixture
def published_models(monkeypatch):
    def unexpected():
        pytest.fail("Selected forecast must not load comparison models")

    monkeypatch.setattr(predict.forest, "load_model", unexpected)
    monkeypatch.setattr(predict.neural, "load_model", unexpected)
    models, meta = predict.load(selected_only=True)
    assert set(models) == {"rf_plus", "lstm_plus"}
    assert len(models["lstm_plus"]) == 2
    return pd.read_parquet(OUTPUT / "demand_counts.parquet"), models, meta


def test_published_checkpoints_match_api_without_comparison_models(published_models):
    panel, models, meta = published_models
    result = next_day(panel, models, meta)
    published = pd.read_csv(REPORT / "next_day.csv", parse_dates=["date"])
    combined = result.merge(published, on=KEYS, validate="one_to_one", suffixes=("", "_api"))
    assert len(combined) == len(result) == len(published) == 24
    for name in ("rf_plus", "lstm_plus", "selected"):
        np.testing.assert_allclose(combined[name], combined[name + "_api"], atol=1e-3, rtol=1e-5)


def test_published_checkpoints_replay_api_history(published_models):
    """A fresh clone has only aggregate counts and the selected checkpoints."""
    panel, models, meta = published_models
    history = windows(panel)
    test = history.loc[history.date > pd.Timestamp(meta["refit_through"])]
    inputs = attach(test, panel)
    result = forecasts(inputs, models, meta)
    saved = pd.read_parquet(OUTPUT / "test.parquet")
    replay = pd.concat([inputs[[*KEYS, "vacancies"]], result], axis=1)
    pairs = replay.merge(saved, on=KEYS, validate="one_to_one", suffixes=("", "_api"))
    assert len(pairs) == len(replay) == len(saved) == 3672
    np.testing.assert_array_equal(pairs.vacancies, pairs.vacancies_api)
    for name in ("rf_plus", "lstm_plus", "selected"):
        np.testing.assert_allclose(pairs[name], pairs[name + "_api"], atol=1e-3, rtol=1e-5)


@pytest.fixture
def panel():
    return pd.concat([pd.DataFrame({"date": pd.date_range("2025-11-01", periods=75),
                                   "segment_type": kind, "segment": label,
                                   "postings": np.arange(75) + n,
                                   "vacancies": np.arange(75) * 2 + n})
                      for kind, label, n in [("province", "Ontario", 100),
                                             ("occupation", "Health", 10),
                                             ("occupation", "Sales", 30)]],
                     ignore_index=True).sample(frac=1, random_state=42)


def test_only_prior_dates_and_occupation_totals(panel):
    rows = attach(windows(panel), panel)
    first = rows[rows.date == rows.date.min()].reset_index(drop=True)
    ontario = first[first.segment == "Ontario"].iloc[0]
    np.testing.assert_array_equal(ontario[ADS].to_numpy(float), np.arange(30) + 100)
    np.testing.assert_array_equal(ontario[NATIONAL].to_numpy(float), np.arange(30) * 2 + 40)
    # Change both the target and all later observations in every series.
    changed = panel.copy()
    changed.loc[changed.date >= first.date.min(), ["postings", "vacancies"]] = 99999
    altered = attach(windows(changed), changed)
    modified = altered[altered.date == altered.date.min()].reset_index(drop=True)
    for frame in (first, modified):
        frame["postings"] = frame.vacancies
    actual, ctx = enrich(first, vocabulary(first))
    replay, other = enrich(modified, vocabulary(first))
    for expected, found in zip(actual, replay, strict=True):
        torch.testing.assert_close(expected, found)
    pd.testing.assert_frame_equal(ctx, other)
    assert actual.sequence.shape == (3, 30, 9)


def test_features_when_inactive_and_incomplete(panel):
    panel = panel.assign(vacancies=0, postings=0)
    rows = attach(windows(panel), panel)
    values, ctx = enrich(rows, vocabulary(rows))
    assert torch.isfinite(values.sequence).all() and torch.isfinite(values.context).all()
    assert np.isfinite(ctx.to_numpy()).all()
    with pytest.raises(ValueError, match="calendar"):
        attach(windows(panel), panel.iloc[1:])
    with pytest.raises(ValueError, match="occupation"):
        attach(windows(panel), panel[panel.segment_type == "province"])
    with pytest.raises(ValueError, match="aligned"):
        random_forest.fit(rows, FOREST, extra=ctx.iloc[::-1])


def test_as_of_prediction_matches_batch(panel):
    configure()
    rows = attach(windows(panel), panel)
    train = rows[rows.date < rows.date.max()]
    segments = [list(key) for key in vocabulary(train)]
    _, ctx = enrich(train, segments)
    params = {**FOREST, "n_estimators": 3}
    models = {
        "random_forest": random_forest.fit(train, params, jobs=1),
        "lstm": VacancyLSTM(len(segments)),
        "rf_plus": random_forest.fit(train, params, jobs=1, extra=ctx),
        "lstm_plus": [VacancyLSTM(len(segments), extra_channels=3, extra_context=len(ctx.columns))
                      for _ in range(2)],
    }
    meta = {"refit_through": str(train.date.max().date()), "segments": segments,
            "context": ctx.columns.tolist(), "components": ["rf_plus", "lstm_plus"],
            "selected": "enriched_mean"}
    with pytest.raises(ValueError, match="training"):
        forecasts(train, models, meta)
    last = forecasts(rows[rows.date == rows.date.max()], models, meta)
    direct = next_day(panel[panel.date < panel.date.max()], models, meta)
    np.testing.assert_allclose(direct[last.columns], last, atol=1e-4)
    np.testing.assert_allclose(direct.selected, (direct.rf_plus + direct.lstm_plus) / 2)
    with pytest.raises(ValueError, match="every trained"):
        next_day(panel[panel.segment != "Health"], models, meta)


def test_selection_uses_pooled_squared_error_and_protects_mae():
    dates = pd.date_range("2025-03-01", "2026-06-30")
    frame = pd.DataFrame({"date": dates, "segment_type": "occupation", "segment": "Health",
                          "vacancies": 20, "random_forest": 24, "lstm": 15,
                          "rf_plus": 21, "lstm_plus": 19})
    scores = summarize(frame)
    assert choose(scores) == "enriched_mean"
    # A lower pooled RMSE alone cannot override a higher MAE or just one fold win.
    scores.loc[(scores.period == "pooled") & (scores.model == "enriched_mean"), "mae"] = 5
    assert choose(scores) != "enriched_mean"
    scores.loc[scores.model == "enriched_mean", "mae"] = 0
    scores.loc[(scores.model == "enriched_mean") &
               scores.period.isin(["2025-03-01", "2025-08-01"]), "rmse"] = 9
    assert choose(scores) != "enriched_mean"
    for invalid in [frame.iloc[1:], pd.concat([frame, frame.iloc[:1]]),
                    frame.assign(date=frame.date + pd.Timedelta(days=1))]:
        with pytest.raises(ValueError, match="validation"):
            validate_rows(invalid)
    with pytest.raises(ValueError, match="finite"):
        combine(frame.assign(rf_plus=np.nan), "enriched_mean")


def test_bootstrap_preserves_metric_and_pairing():
    rows = pd.DataFrame({"date": pd.date_range("2026-07-01", periods=14).repeat(2),
                         "vacancies": 50, "selected": [48, 52] * 14, "lstm": [50, 60] * 14})
    for result in paired(rows, "lstm", draws=100):
        expected = metrics(rows.vacancies, rows.lstm)[result["metric"]] - 2
        assert result["reduction"] == pytest.approx(expected)
        assert result["lower_95"] == result["upper_95"] == pytest.approx(expected)
    with pytest.raises(ValueError, match="balanced"):
        list(paired(rows.iloc[1:], "lstm", draws=20))
