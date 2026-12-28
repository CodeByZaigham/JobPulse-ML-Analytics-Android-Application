from src.quality.profile import profile
from tests.test_cleaning import make_rows


def test_profile_counts_across_batches_and_ignores_missing_ids(tmp_path):
    source = tmp_path / "source.csv"
    make_rows({"Job Title": "First", "WIC Job Location Snapshot ID": ""},
              {"Job Title": "Second"}, {"Job Title": "Second"}).to_csv(source, index=False)
    table = profile(source, tmp_path, chunksize=1).set_index("column")
    assert table.loc["job_title", "most_common"] == "Second"
    assert table.loc["snapshot_id", "distinct_values"] == 2
    assert table.loc["snapshot_id", "missing_count"] == 1
    assert table.loc["snapshot_id", "most_common"] == ""
