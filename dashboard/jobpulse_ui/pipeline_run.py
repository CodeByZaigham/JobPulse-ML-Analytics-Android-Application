"""Run the project's own pipeline on one file, inside a temporary folder.

Nothing under data/ or reports/ is touched. The results are read back into
memory and the folder is deleted.
"""
import io
import json
import tempfile
import zipfile
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq

import jobpulse_ui  # noqa: F401
from src.cleaning import pipeline as cleaning
from src.eda import run_eda
from src.features import build_features
from src.quality import profile

PREVIEW_ROWS = 200


def run(name: str, content: bytes, progress) -> dict:
    """`progress` is called with a short description before each stage."""
    suffix = Path(name).suffix.lower()
    with tempfile.TemporaryDirectory(prefix="jobpulse-") as folder:
        work = Path(folder)
        source = work / f"input{suffix}"
        source.write_bytes(content)
        reports = work / "reports"

        progress("Profiling the raw columns")
        columns = profile.profile(source, out_dir=reports / "data_quality")
        progress("Cleaning")
        summary = cleaning.run(source, work / "jobs_clean.parquet",
                               report_dir=reports / "cleaning")
        progress("Engineering features")
        build_features.run(work / "jobs_clean.parquet", work / "jobs_features.parquet",
                           work / "demand_daily.parquet", reports / "features",
                           return_frame=False)
        progress("Exploratory analysis")
        eda_problem = None
        try:
            run_eda.run(work / "jobs_features.parquet", reports / "eda")
        except Exception as problem:  # very small files cannot fill every chart
            eda_problem = f"{type(problem).__name__}: {problem}"

        # Individual salary rows stay out of the download, as they stay out of Git
        (reports / "data_quality" / "suspicious_salaries.csv").unlink(missing_ok=True)
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(reports.rglob("*")):
                if path.is_file():
                    bundle.write(path, path.relative_to(reports))
            bundle.write(work / "demand_daily.parquet", "demand_daily.parquet")

        report = reports / "eda" / "EDA_REPORT.md"
        features = pq.ParquetFile(work / "jobs_features.parquet")
        return {
            "name": name,
            "columns": columns,
            "cleaning": summary,
            "preview": next(features.iter_batches(batch_size=PREVIEW_ROWS)).to_pandas(),
            "features": json.loads((reports / "features" / "feature_summary.json").read_text()),
            "demand": pd.read_parquet(work / "demand_daily.parquet"),
            "figures": {p.stem: p.read_bytes()
                        for p in sorted((reports / "eda" / "figures").glob("*.png"))},
            "report": report.read_text(encoding="utf-8") if report.is_file() else None,
            "eda_problem": eda_problem,
            "zip": archive.getvalue(),
        }
