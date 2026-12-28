"""Run all cleaning steps chunk by chunk and write one Parquet file.

Usage:  python -m src.cleaning.pipeline --input data/raw/jobs.csv
"""
import argparse
import json
from collections import Counter
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src.cleaning.dates import clean_dates, clean_work_times
from src.cleaning.deduplication import Deduplicator
from src.cleaning.hours import clean_hours
from src.cleaning.missing_values import normalise_missing, parse_flags
from src.cleaning.salary import clean_salary
from src.cleaning.text_fields import clean_location, clean_noc, clean_titles
from src.config import CHUNK_SIZE, CLEAN_FILE, REPORTS_DIR
from src.data.loader import iter_chunks

# Feature engineering and EDA reference these even if a sample contains only
# one value or has no reported values (e.g. language in early 2024).
ALWAYS_KEEP = {
    "snapshot_id", "province", "is_external", "first_posting_date", "vacancy_count",
    "salary_status", "salary_outlier", "postal_province_mismatch", "annual_salary_min",
    "annual_salary_max", "annual_salary_mid", "hourly_salary_mid", "weekly_hours_min",
    "weekly_hours_max", "noc21_code", "noc21_name", "job_title", "original_job_title",
    "postal_code", "city", "economic_region", "education", "experience", "employment_type",
    "employment_term", "term_start_date", "term_end_date", "official_language",
}


def clean_chunk(chunk: pd.DataFrame) -> pd.DataFrame:
    """Row-wise cleaning only, so the result does not depend on how data was chunked."""
    frame = normalise_missing(chunk)
    frame = parse_flags(frame)
    frame = clean_noc(frame)
    frame = clean_titles(frame)
    frame = clean_location(frame)
    frame = clean_dates(frame)
    frame = clean_work_times(frame)
    frame = clean_salary(frame)
    frame = clean_hours(frame)
    vacancies = pd.to_numeric(frame["vacancy_count"], errors="coerce")
    frame["vacancy_count"] = vacancies.where(vacancies >= 1).fillna(1).astype("int64")
    return _fix_types(frame)


def _fix_types(frame: pd.DataFrame) -> pd.DataFrame:
    """Give every chunk identical column types (an all-empty column has none by itself)."""
    for column in frame.columns:
        if frame[column].dtype == object or isinstance(frame[column].dtype, pd.StringDtype):
            frame[column] = frame[column].astype("string")
    return frame


def run(input_path, output_path=CLEAN_FILE, chunksize: int = CHUNK_SIZE,
        report_dir=REPORTS_DIR / "cleaning") -> dict:
    output_path, report_dir = Path(output_path), Path(report_dir)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(".tmp.parquet")

    deduplicate = Deduplicator()
    rows_in, rows_out = 0, 0
    salary_status = Counter()
    distinct: dict[str, set] = {}
    writer = None
    try:
        for chunk in iter_chunks(input_path, chunksize):
            rows_in += len(chunk)
            chunk = deduplicate(chunk)
            if chunk.empty:
                continue
            cleaned = clean_chunk(chunk)
            rows_out += len(cleaned)
            salary_status.update(cleaned["salary_status"].value_counts().to_dict())
            for column in cleaned.columns:
                seen = distinct.setdefault(column, set())
                if len(seen) < 2:
                    seen.update(cleaned[column].dropna().unique()[:2].tolist())
            table = pa.Table.from_pandas(cleaned, preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(temporary, table.schema)
            writer.write_table(table.cast(writer.schema))
            print(f"Cleaned {rows_in:,} input rows, kept {rows_out:,}", flush=True)
    finally:
        if writer is not None:
            writer.close()
    if writer is None:
        raise ValueError("The input file holds no rows")

    # Second pass: drop columns that carry no information in the whole dataset
    dropped = sorted(c for c, seen in distinct.items() if len(seen) < 2 and c not in ALWAYS_KEEP)
    source = pq.ParquetFile(temporary)
    keep = [c for c in source.schema_arrow.names if c not in dropped]
    final = None
    for index in range(source.num_row_groups):
        table = source.read_row_group(index, columns=keep)
        final = final or pq.ParquetWriter(output_path, table.schema)
        final.write_table(table)
    final.close()
    source.close()
    temporary.unlink()

    summary = {
        "rows_in": rows_in,
        "rows_out": rows_out,
        "missing_snapshot_ids": deduplicate.missing_ids,
        "removed_duplicate_ids": deduplicate.removed_duplicate_ids,
        "removed_duplicate_content": deduplicate.removed_duplicate_content,
        "salary_status": dict(sorted(salary_status.items())),
        "dropped_constant_or_empty_columns": dropped,
        "columns_out": len(keep),
    }
    (report_dir / "cleaning_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", default=CLEAN_FILE)
    parser.add_argument("--chunksize", type=int, default=CHUNK_SIZE)
    args = parser.parse_args()
    run(args.input, args.output, args.chunksize)
