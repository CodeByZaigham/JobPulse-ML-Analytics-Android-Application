"""Compute export-wide statistics once, then write the wide table in batches."""
import argparse
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.config import CHUNK_SIZE, CLEAN_FILE, DEMAND_FILE, FEATURES_FILE, REPORTS_DIR
from src.features.demand_panel import build_demand_panel
from src.features.geography_features import MAJOR_CITY_SHARE, add_geography_features
from src.features.job_features import add_job_features
from src.features.occupation_features import BROAD_CATEGORIES, add_occupation_features
from src.features.salary_features import SALARY_DERIVED, add_salary_features, salary_comparisons
from src.features.temporal_features import add_temporal_features

SHARES = {"province": "province", "city": "city", "economic_region": "economic_region",
          "noc21_code": "noc"}
SUMMARY_COLUMNS = [*SHARES, "first_posting_date", "vacancy_count", "annual_salary_mid"]


def population_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Use the full population for descriptive statistics, never just one batch."""
    result = salary_comparisons(frame)
    for column, prefix in SHARES.items():
        share = frame[column].value_counts(normalize=True)
        result[f"{prefix}_posting_share"] = frame[column].map(share).astype("float64")
    result["is_major_city"] = (result["city_posting_share"] >= MAJOR_CITY_SHARE).astype("int8")
    posted = frame["first_posting_date"]
    result["days_since_first_posting"] = (posted - posted.min()).dt.days
    return result


def engineer(frame: pd.DataFrame, population=None) -> pd.DataFrame:
    if population is None:
        population = population_features(frame)
    for step in (add_salary_features, add_occupation_features, add_geography_features,
                 add_job_features, add_temporal_features):
        frame = step(frame)
    return pd.concat([frame, population], axis=1)


def run(clean_path=CLEAN_FILE, features_path=FEATURES_FILE, demand_path=DEMAND_FILE,
        report_dir=REPORTS_DIR / "features", *, chunksize=CHUNK_SIZE,
        return_frame=True) -> pd.DataFrame | None:
    features_path, demand_path = Path(features_path), Path(demand_path)
    report_dir = Path(report_dir)
    for path in (features_path, demand_path):
        path.parent.mkdir(parents=True, exist_ok=True)

    # Only this narrow projection and its statistics need all rows in memory.
    base = pd.read_parquet(clean_path, columns=SUMMARY_COLUMNS)
    population = population_features(base)
    base["noc_broad_name"] = (base["noc21_code"].str[0].map(BROAD_CATEGORIES)
                              .fillna("Not classified"))
    demand = build_demand_panel(base)
    del base

    temporary = features_path.with_suffix(".tmp.parquet")
    offset = 0
    writer = None
    try:
        with pq.ParquetFile(clean_path) as source:
            original_columns = set(source.schema_arrow.names)
            # Both reads preserve file order. Align the global rows to each batch.
            for batch in source.iter_batches(batch_size=chunksize):
                end = offset + batch.num_rows
                stats = population.iloc[offset:end].reset_index(drop=True)
                frame = engineer(batch.to_pandas().reset_index(drop=True), stats)
                table = pa.Table.from_pandas(frame, preserve_index=False)
                if writer is None:
                    writer = pq.ParquetWriter(temporary, table.schema)
                writer.write_table(table.cast(writer.schema))
                offset = end
                print(f"Engineered {offset:,} rows", flush=True)
    finally:
        if writer is not None:
            writer.close()
    if not offset or offset != len(population):
        raise ValueError("Unexpected number of rows during feature engineering")
    temporary.replace(features_path)
    demand.to_parquet(demand_path, index=False)

    created = [c for c in frame.columns if c not in original_columns]
    summary = {
        "rows": offset,
        "columns": frame.shape[1],
        "engineered_features": len(created),
        "engineered_feature_names": created,
        "salary_derived_columns_exclude_when_predicting_salary":
            [c for c in SALARY_DERIVED if c in frame.columns],
        "demand_panel_rows": len(demand),
        "days": demand["date"].nunique(),
        "segments": demand.groupby("segment_type")["segment"].nunique().to_dict(),
        "postings_without_province": offset - int(
            demand.loc[demand["segment_type"] == "province", "postings"].sum()),
    }
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "feature_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"{len(created)} features added to {offset:,} rows; "
          f"demand panel has {len(demand):,} rows")
    if return_frame:
        return pd.read_parquet(features_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunksize", type=int, default=CHUNK_SIZE)
    run(chunksize=parser.parse_args().chunksize, return_frame=False)
