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
