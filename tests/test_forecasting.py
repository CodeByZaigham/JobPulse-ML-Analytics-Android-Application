import joblib
import numpy as np
import pandas as pd
import pytest

from src.features.prepare_demand import HISTORY, prepare
from src.forecasting import baselines, random_forest
from src.forecasting.data import INPUTS, load_examples, windows
from src.forecasting.evaluate import paired_mae
from src.forecasting.metrics import metrics, scores
from src.forecasting.predict import forecasts, next_day
from src.forecasting.train import select


@pytest.fixture
def panel():
    # Identical labels across the two views should never merge their timelines.
    dates = pd.date_range("2025-12-20", "2026-07-08")
    return pd.concat([pd.DataFrame({"segment_type": kind, "segment": "A", "date": dates,
                                    "vacancies": np.arange(len(dates)) + start})
                      for kind, start in [("province", 0), ("occupation", 200)]],
                     ignore_index=True).sample(frac=1, random_state=42)


def tiny(scope="shared", target="count"):
    return {**next(random_forest.candidates()), "n_estimators": 5,
            "scope": scope, "target": target}


def test_baselines_hand_calculation(panel):
    rows = prepare(panel)
    row = rows.loc[rows.vacancies == 30]
    assert baselines.predict(row).iloc[0].to_dict() == {
        "yesterday": 29, "last_week": 23, "mean_7d": 26, "weekday_median": 12.5}
    assert len(baselines.predict(rows)) == len(rows)


def test_metrics_and_undefined_cases():
    result = metrics([0, 2, 4], [1, 4, 4])
    assert result == pytest.approx({"n": 3, "mae": 1, "rmse": np.sqrt(5 / 3),
                                   "wape_pct": 50, "r2": 0.375, "bias": 1})
    zero = metrics([0, 0], [0, 2])
    assert np.isnan(zero["r2"]) and np.isnan(zero["wape_pct"])
    with pytest.raises(ValueError):
        metrics([1, 2], [1, np.nan])


def test_alignment_and_cutoffs(panel, tmp_path):
    samples, daily = tmp_path / "samples.parquet", tmp_path / "panel.parquet"
    panel.to_parquet(daily, index=False)
    frame = prepare(panel)
    frame.to_parquet(samples, index=False)
    early = load_examples(examples_path=samples, panel_path=daily)
    assert early.date.max() == pd.Timestamp("2026-06-30")
    assert set(early.split) == {"train", "validation"}
    # The selection path must not even require valid histories in the test period.
    frame.loc[frame.split == "test", HISTORY[-1]] += 100
    frame.to_parquet(samples, index=False)
    pd.testing.assert_frame_equal(early, load_examples(examples_path=samples, panel_path=daily))
    with pytest.raises(ValueError, match="histories"):
        load_examples(include_test=True, examples_path=samples, panel_path=daily)
    frame.loc[frame.split == "validation", "split"] = "train"
    frame.to_parquet(samples, index=False)
    with pytest.raises(ValueError, match="split"):
        load_examples(examples_path=samples, panel_path=daily)


def test_gaps_and_duplicate_dates_rejected(panel):
    with pytest.raises(ValueError, match="calendar"):
        windows(panel.iloc[1:])
    with pytest.raises(ValueError, match="unique"):
        windows(pd.concat([panel, panel]))
    with pytest.raises(ValueError, match="Insufficient"):
        windows(panel.loc[panel.date > panel.date.max() - pd.Timedelta(days=29)], next_day=True)


@pytest.mark.parametrize("scope", ["shared", "per_view"])
@pytest.mark.parametrize("target", ["count", "log", "log_ratio"])
def test_no_leakage_round_trip_and_new_day(panel, scope, target, tmp_path):
    rows = prepare(panel)
    train, test = rows.loc[rows.split == "train"], rows.loc[rows.split == "test"]
    model = random_forest.fit(train, tiny(scope, target), jobs=1)
    assert len(model["estimators"]) == (1 if scope == "shared" else 2)
    result = forecasts(model, test)
    assert np.isfinite(result).all().all() and (result >= 0).all().all()
    # Alter every column except the explicit lag, segment and date allowlist.
    fake = test[INPUTS].assign(vacancies=-100, split="train", postings=999,
                               vacancies_mean_7=-1, month=200)
    pd.testing.assert_frame_equal(forecasts(model, fake), result)
    path = tmp_path / "model.joblib"
    joblib.dump(model, path)
    pd.testing.assert_frame_equal(forecasts(joblib.load(path), test), result)
    previous = panel.loc[panel.date < panel.date.max()]
    day = next_day(model, previous)
    assert len(day) == 2 and day.date.eq(panel.date.max()).all()
    pd.testing.assert_frame_equal(day[result.columns],
                                  result.loc[test.date == panel.date.max()].reset_index(drop=True))
    assert set(day.segment_type) == {"province", "occupation"}


def test_validation_selection_and_groups(panel):
    rows = prepare(panel)
    tr, val = rows.loc[rows.split == "train"], rows.loc[rows.split == "validation"]
    configs = [tiny(), tiny("per_view", "log")]
    baseline, trial, predictions, table = select(tr, val, configs)
    assert baseline == "yesterday"
    assert trial == table.loc[table.mae.idxmin(), "trial"]
    assert metrics(val.vacancies, predictions.random_forest)["mae"] == pytest.approx(table.mae.min())
    grouped = scores(pd.concat([val, predictions], axis=1), predictions.columns)
    assert len(grouped) == 5 * len(predictions.columns)
    assert grouped.loc[grouped.segment != "all", "n"].eq(150).all()
    with pytest.raises(ValueError, match="precede"):
        select(val, tr, configs)


def test_paired_blocks_keep_segments_together(panel):
    samples = prepare(panel)
    samples["benchmark"] = samples.vacancies + 4
    samples["random_forest"] = samples.vacancies + 1
    result = paired_mae(samples, "benchmark", draws=50)
    assert result["lower_95"] == result["upper_95"] == result["mae_reduction"] == 3


def test_calendar_uses_only_the_date_and_location():
    from src.forecasting.calendar_features import calendar_features
    frame = pd.DataFrame({
        "date": pd.to_datetime(["2025-06-24", "2025-06-24", "2025-06-24",
                                "2025-07-01", "2025-12-31"]),
        "segment_type": ["province", "province", "occupation", "province", "province"],
        "segment": ["Québec", "Ontario", "Health", "Ontario", "Ontario"],
    }, index=[8, 2, 10, 6, 4])
    cal = calendar_features(frame)
    assert cal.index.equals(frame.index)
    assert cal.holiday.loc[8] == 1 and cal.holiday.loc[2] == 0
    assert 0 < cal.holiday.loc[10] < 1
    assert cal.holiday.loc[6] == 1
    assert cal.next_day_holiday.loc[4] == 1


@pytest.mark.parametrize("variant", ["calendar", "relative"])
def test_new_forests_agree_during_replay_and_prediction(panel, variant):
    panel.loc[panel.segment_type == "province", "segment"] = "Ontario"
    rows = prepare(panel)
    forest = random_forest.fit(rows.loc[rows.split == "train"], {**tiny(target="log"),
                               "variant": variant}, jobs=1)
    saved = forecasts(forest, rows.loc[rows.date == rows.date.max(), INPUTS])
    replay = next_day(forest, panel.loc[panel.date < panel.date.max()])
    pd.testing.assert_frame_equal(saved.reset_index(drop=True), replay[saved.columns])
    empty = rows.iloc[:1].copy()
    empty[HISTORY] = 0.
    assert np.isfinite(random_forest.predict(forest, empty)).all()
    empty[HISTORY[-1]] = 20000.
    if variant == "relative":
        assert random_forest.features(empty, variant).local_scale.iloc[0] == 1


def test_selection_rejects_inconsistent_gains_and_peeking(panel):
    from src.forecasting.train import compare, choose_variant

    with pytest.raises(ValueError, match="Test dates"):
        compare(prepare(panel), list(random_forest.candidates()))

    def choice(errors, rmse=20.):
        results = [{"fold_start": i, "variant": variant, "mae": value,
                    "rmse": 20. if variant == "original" else rmse, "n": 24}
                   for variant, series in [("original", [10.] * 3), ("calendar", errors)]
                   for i, value in enumerate(series)]
        return choose_variant(pd.DataFrame(results))

    assert choice([9, 9, 9]) == "calendar"
    assert choice([4, 7, 11]) == "original"
    assert choice([11, 11, 3]) == "original"
    assert choice([9.99] * 3) == "original"
    assert choice([9] * 3, rmse=21) == "original"
