import pandas as pd
import pytest

from src.features.prepare_demand import GROUP, HISTORY, prepare


@pytest.fixture
def panel():
    # Same segment label in two different groups to catch accidental mixing.
    return pd.concat([pd.DataFrame({
        "date": pd.date_range("2026-01-01", periods=45),
        "segment_type": kind, "segment": "A",
        "vacancies": range(start, start + 45), "postings": 123,
        "median_annual_salary": None, "vacancies_mean_7": -100,
    }) for kind, start in [("province", 1), ("occupation", 101)]],
        ignore_index=True).sample(frac=1, random_state=1)


def examples(frame):
    return prepare(frame, "2026-02-05", "2026-02-10")


def test_history_and_splits(panel):
    data = examples(panel)
    assert not data.isna().any().any()
    assert "postings" not in data and "median_annual_salary" not in data
    assert data.groupby("split").size().to_dict() == {"train": 10, "validation": 10, "test": 10}
    for _, part in data.groupby(GROUP):
        assert part["date"].is_monotonic_increasing
        assert part["split"].tolist() == ["train"] * 5 + ["validation"] * 5 + ["test"] * 5
        for _, row in part.iterrows():
            target = row["vacancies"]
            assert row[HISTORY].tolist() == list(range(target - 30, target))
            assert row["vacancies_mean_7"] == target - 4


def test_target_and_future_cannot_change_inputs(panel):
    before = examples(panel)
    cutoff = pd.Timestamp("2026-02-06")
    panel.loc[panel.date >= cutoff, "vacancies"] += 10000
    after = examples(panel)
    pd.testing.assert_frame_equal(
        before.loc[before.date <= cutoff].drop(columns="vacancies"),
        after.loc[after.date <= cutoff].drop(columns="vacancies"))


def test_bad_coverage_and_split_dates_fail(panel):
    with pytest.raises(ValueError, match="calendar"):
        examples(panel.iloc[1:])
    with pytest.raises(ValueError, match="unique"):
        examples(pd.concat([panel, panel]))
    with pytest.raises(ValueError, match="split dates"):
        prepare(panel, "2026-02-10", "2026-02-05")
    panel.loc[panel.date == panel.date.min(), "vacancies"] = 0
    with pytest.raises(ValueError, match="coverage"):
        examples(panel)
