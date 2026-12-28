import pandas as pd
import pytest

from src.cleaning.deduplication import Deduplicator
from src.cleaning.pipeline import clean_chunk, run
from src.data.loader import standardise_columns


def make_rows(*overrides) -> pd.DataFrame:
    base = {
        "WIC Job Location Snapshot ID": "1", "Job Title": "Cook ", "NOC 2016 Code": "112",
        "NOC21 Code": "10011", "External Indicator": "0", "First Posting Date": "2026-01-13",
        "Vacancy Count": "1", "Province/Territory": "Quebec", "City": "LAVAL",
        "Work Location Postal Code": "h7a 1b2", "Salary Per": "Hour",
        "Salary Minimum": "20", "Salary Maximum": "22", "Hours Per": "Bi-weekly",
        "Hours Minimum": "70", "Hours Maximum": "80", "Employment Term Night": "Yes",
        "Education LOS": "NA",
    }
    rows = [{**base, "WIC Job Location Snapshot ID": str(i + 1), **change}
            for i, change in enumerate(overrides or [{}])]
    return standardise_columns(pd.DataFrame(rows).fillna(""))


def test_text_codes_location_and_hours():
    row = clean_chunk(make_rows()).iloc[0]
    assert row["noc2016_code"] == "0112"
    assert row["job_title"] == "cook"
    assert row["province"] == "Québec"
    assert row["city"] == "Laval"
    assert row["postal_code"] == "H7A1B2"
    assert not row["postal_province_mismatch"]
    assert (row["weekly_hours_min"], row["weekly_hours_max"]) == (35, 40)
    assert bool(row["term_night"]) is True
    assert pd.isna(row["education"])


@pytest.mark.parametrize("period, amount, expected_period, status, annual", [
    ("Hour", "20", "hour", "ok", 41_600),
    ("Hour", "74600", "year", "period_corrected", 74_600),
    ("Year", "18", "hour", "period_corrected", 37_440),
    ("NA", "65000", "year", "period_inferred", 65_000),
])
def test_salary_period(period, amount, expected_period, status, annual):
    row = clean_chunk(make_rows({"Salary Per": period, "Salary Minimum": amount,
                                 "Salary Maximum": amount})).iloc[0]
    assert row["salary_per"] == expected_period
    assert row["salary_status"] == status
    assert row["annual_salary_mid"] == pytest.approx(annual)


def test_ambiguous_salary_is_not_guessed():
    row = clean_chunk(make_rows({"Salary Minimum": "1140", "Salary Maximum": "1300"})).iloc[0]
    assert row["salary_status"] == "unresolved"
    assert pd.isna(row["annual_salary_mid"])


def test_duplicates_are_found_across_chunks():
    deduplicate = Deduplicator()
    first = deduplicate(make_rows({}))
    second = deduplicate(make_rows({"WIC Job Location Snapshot ID": "99"}))
    assert (len(first), len(second)) == (1, 0)
    assert deduplicate.removed_duplicate_content == 1


@pytest.mark.parametrize("missing", ["", "   ", " NA ", "N/A", "*No data", None, pd.NA])
def test_missing_ids_never_identify_a_posting(missing):
    deduplicate = Deduplicator()
    rows = make_rows(*[{"Job Title": title} for title in ["A", "B", "C", "A"]])
    rows["snapshot_id"] = missing
    assert deduplicate(rows.iloc[:2])["job_title"].tolist() == ["A", "B"]
    assert deduplicate(rows.iloc[2:])["job_title"].tolist() == ["C"]
    assert deduplicate.missing_ids == 4
    assert deduplicate.removed_duplicate_ids == 0
    assert deduplicate.removed_duplicate_content == 1
    assert not deduplicate._seen_ids


@pytest.mark.parametrize("size", [1, 2, 20])
def test_csv_mixed_ids_and_content(tmp_path, size):
    rows = make_rows(*[{"WIC Job Location Snapshot ID": key, "Job Title": title}
                       for key, title in [("", "A"), ("", "B"), ("01", "C"),
                                          (" 01 ", "D"), ("2", "A"), ("NA", "C")]])
    source = tmp_path / "mixed.csv"
    target = tmp_path / "mixed.parquet"
    rows.to_csv(source, index=False)
    summary = run(source, target, chunksize=size, report_dir=tmp_path)
    assert summary["missing_snapshot_ids"] == 3
    assert summary["removed_duplicate_ids"] == 1
    assert summary["removed_duplicate_content"] == 2
    cleaned = pd.read_parquet(target)
    assert cleaned["snapshot_id"].isna().tolist() == [True, True, False]
    assert cleaned["job_title"].tolist() == ["a", "b", "c"]


def test_result_does_not_depend_on_chunk_size(tmp_path):
    rows = make_rows(*[{"Salary Minimum": str(15 + i), "Salary Maximum": str(40 + i)}
                       for i in range(7)])
    source = tmp_path / "jobs.csv"
    rows.to_csv(source, index=False)
    outputs = []
    for size in (2, 100):
        target = tmp_path / f"clean_{size}.parquet"
        run(source, target, chunksize=size, report_dir=tmp_path)
        outputs.append(pd.read_parquet(target))
    pd.testing.assert_frame_equal(*outputs)
