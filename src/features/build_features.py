"""Turn the cleaned postings into the modelling table and the demand panel.

Usage:  python -m src.features.build_features
"""
import argparse
import json
from pathlib import Path

import pandas as pd

from src.config import CLEAN_FILE, DEMAND_FILE, FEATURES_FILE, REPORTS_DIR
from src.features.demand_panel import build_demand_panel
from src.features.geography_features import add_geography_features
from src.features.job_features import add_job_features
from src.features.occupation_features import add_occupation_features
from src.features.salary_features import SALARY_DERIVED, add_salary_features
from src.features.temporal_features import add_temporal_features

# Low-cardinality text is stored as categories to keep 10 lakh rows small in memory
CATEGORICAL = [
    "province", "city", "economic_region", "employment_type", "employment_term",
    "education", "experience", "official_language", "naics_industry", "government_type",
    "salary_per", "salary_status", "noc21_code", "noc21_name",
]


def engineer(frame: pd.DataFrame) -> pd.DataFrame:
    for step in (add_salary_features, add_occupation_features, add_geography_features,
                 add_job_features, add_temporal_features):
        frame = step(frame).copy()  # copy() defragments after many column inserts
    return frame


def run(clean_path=CLEAN_FILE, features_path=FEATURES_FILE, demand_path=DEMAND_FILE,
        report_dir=REPORTS_DIR / "features") -> pd.DataFrame:
    features_path, demand_path = Path(features_path), Path(demand_path)
    report_dir = Path(report_dir)
    frame = pd.read_parquet(clean_path)
    original_columns = set(frame.columns)
    for column in CATEGORICAL:
        if column in frame.columns:
            frame[column] = frame[column].astype("category")

    frame = engineer(frame)
    demand = build_demand_panel(frame)

    for path in (features_path, demand_path):
        path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(features_path, index=False)
    demand.to_parquet(demand_path, index=False)

    created = [c for c in frame.columns if c not in original_columns]
    summary = {
        "rows": len(frame),
        "columns": frame.shape[1],
        "engineered_features": len(created),
        "engineered_feature_names": created,
        "salary_derived_columns_exclude_when_predicting_salary":
            [c for c in SALARY_DERIVED if c in frame.columns],
        "demand_panel_rows": len(demand),
    }
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "feature_summary.json").write_text(json.dumps(summary, indent=2))
    print(f"{len(created)} features added to {len(frame):,} rows; "
          f"demand panel has {len(demand):,} rows")
    return frame


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()
