import pandas as pd
import pytest

from src.features.build_features import engineer
from src.features.demand_panel import build_demand_panel
from tests.test_cleaning import make_rows
from src.cleaning.pipeline import clean_chunk


@pytest.fixture
def features():
    rows = [{"First Posting Date": f"2026-01-{day:02d}", "Vacancy Count": str(day),
             "Salary Minimum": str(20 + day), "Salary Maximum": str(20 + day)}
            for day in range(1, 21)]
    return engineer(clean_chunk(make_rows(*rows)))


def test_occupation_and_location(features):
    row = features.iloc[0]
    assert row["noc_broad_name"] == "Business, finance and administration"
    assert row["noc_teer"] == 0
    assert row["region_group"] == "Central"
    assert row["is_rural"] == 0


def test_salary_is_compared_with_its_group(features):
    assert features["salary_vs_noc_median"].median() == pytest.approx(1.0)


def test_unreported_requirements_stay_missing(features):
    assert features["education_level"].isna().all()
    assert features["is_entry_level"].isna().all()


def test_lags_only_use_the_past(features):
    panel = build_demand_panel(features)
    quebec = panel[panel["segment"] == "Québec"].reset_index(drop=True)
    assert quebec.loc[7, "vacancies_lag_7"] == quebec.loc[0, "vacancies"]
    assert quebec.loc[7, "vacancies_mean_7"] == pytest.approx(quebec.loc[0:6, "vacancies"].mean())
    assert pd.isna(quebec.loc[0, "vacancies_lag_1"])


def test_batched_features_equal_whole_export(tmp_path):
    from src.features.build_features import run

    rows = [{"First Posting Date": f"2026-01-{day:02d}",
             "Vacancy Count": str(day), "Salary Minimum": str(18 + day),
             "Salary Maximum": str(18 + day), "City": "Laval" if day < 9 else "Montréal",
             "Province/Territory": "NA" if day == 7 else "Quebec",
             "WIC Job Location Snapshot ID": "" if day < 10 else str(day),
             "NOC21 Code": "NA" if day == 15 else "10011",
             "Employment Term Start Date": "NA" if day < 6 else "2026-02-01"}
            for day in range(1, 21)]
    cleaned = clean_chunk(make_rows(*rows))
    source, target, daily = (tmp_path / f"{n}.parquet" for n in ("clean", "features", "panel"))
    cleaned.to_parquet(source, index=False)
    run(source, target, daily, tmp_path, chunksize=5, return_frame=False)
    expected = engineer(cleaned.copy())
    actual = pd.read_parquet(target)
    pd.testing.assert_frame_equal(actual, expected)
    assert actual.loc[19, "days_since_first_posting"] == 19
    assert actual.loc[19, "city_posting_share"] == pytest.approx(0.6)
    assert actual["salary_vs_noc_median"].count() == 19
    panel = pd.read_parquet(daily)
    pd.testing.assert_frame_equal(panel, build_demand_panel(expected))
    assert panel.groupby("segment_type")["postings"].sum().to_dict() == {
        "province": 19, "occupation": 20}


def test_constant_and_missing_required_columns_survive_cleaning(tmp_path):
    from src.cleaning.pipeline import run

    raw = tmp_path / "sample.csv"
    clean = tmp_path / "clean.parquet"
    make_rows({"WIC Job Location Snapshot ID": ""}).to_csv(raw, index=False)
    run(raw, clean, report_dir=tmp_path)
    frame = engineer(pd.read_parquet(clean))
    assert frame["snapshot_id"].isna().all()
    assert frame["requires_french"].isna().all()
    assert frame["is_full_time"].isna().all()
    assert frame.loc[0, "noc_broad_name"] == "Business, finance and administration"
    assert build_demand_panel(frame)["postings"].tolist() == [1, 1]
