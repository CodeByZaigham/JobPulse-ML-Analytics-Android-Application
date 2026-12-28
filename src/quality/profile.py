"""Profile the raw export before changing anything.

Writes three tables: per column statistics, missingness split by posting source,
and a list of salary rows whose pay period does not fit the amount.

Usage:  python -m src.quality.profile --input data/raw/jobs.csv
"""
import argparse
from collections import Counter

import pandas as pd

from src.config import CHUNK_SIZE, MISSING_TOKENS, REPORTS_DIR, SALARY_PLAUSIBLE_RANGE
from src.data.loader import iter_chunks

def profile(path, out_dir=REPORTS_DIR / "data_quality", chunksize=CHUNK_SIZE) -> pd.DataFrame:
    total = 0
    missing = Counter()
    values: dict[str, Counter] = {}
    by_source = {"0": Counter(), "1": Counter()}
    source_rows = Counter()
    suspicious = []

    for chunk in iter_chunks(path, chunksize):
        total += len(chunk)
        is_missing = chunk.apply(lambda s: s.str.strip().isin(MISSING_TOKENS))
        missing.update(is_missing.sum().to_dict())
        for column in chunk.columns:
            counter = values.setdefault(column, Counter())
            counts = chunk.loc[~is_missing[column], column].value_counts()
            # Stopping at a cardinality threshold biases both counts and modes
            # toward early months, especially for titles and identifiers.
            counter.update(counts.to_dict())
        for flag in by_source:
            rows = chunk["is_external"].str.strip() == flag
            source_rows[flag] += int(rows.sum())
            by_source[flag].update(is_missing[rows].sum().to_dict())

        amount = pd.to_numeric(chunk["salary_min"], errors="coerce")
        unit = chunk["salary_per"].str.lower().str.replace("-", "", regex=False)
        low = unit.map({k: v[0] for k, v in SALARY_PLAUSIBLE_RANGE.items()})
        high = unit.map({k: v[1] for k, v in SALARY_PLAUSIBLE_RANGE.items()})
        odd = (amount < low) | (amount > high)
        suspicious.append(chunk.loc[odd, ["snapshot_id", "job_title", "salary_per",
                                          "salary_min", "salary_max"]])
        print(f"Profiled {total:,} input rows", flush=True)

    columns = pd.DataFrame({
        "column": list(values),
        "missing_count": [missing[c] for c in values],
        "missing_pct": [round(100 * missing[c] / total, 2) for c in values],
        "distinct_values": [len(values[c]) for c in values],
        "most_common": [values[c].most_common(1)[0][0] if values[c] and c != "snapshot_id"
                        else "" for c in values],
    })
    columns["constant_or_empty"] = columns["distinct_values"] <= 1

    structural = pd.DataFrame({
        "column": list(values),
        "missing_pct_internal": [round(100 * by_source["0"][c] / max(source_rows["0"], 1), 2) for c in values],
        "missing_pct_external": [round(100 * by_source["1"][c] / max(source_rows["1"], 1), 2) for c in values],
    })

    out_dir.mkdir(parents=True, exist_ok=True)
    columns.to_csv(out_dir / "column_profile.csv", index=False)
    structural.to_csv(out_dir / "missingness_by_source.csv", index=False)
    pd.concat(suspicious).to_csv(out_dir / "suspicious_salaries.csv", index=False)
    print(f"Profiled {total:,} rows -> {out_dir}")
    return columns


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True)
    parser.add_argument("--chunksize", type=int, default=CHUNK_SIZE)
    args = parser.parse_args()
    profile(args.input, chunksize=args.chunksize)
