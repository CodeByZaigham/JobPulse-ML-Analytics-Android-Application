"""Blow a sample export up to a large CSV to test that the pipeline copes with the size.

The rows are the sample repeated with new ids, later posting months and a marked
employer title. Use it for speed and memory tests only, never for analysis.

Usage:  python scripts/make_synthetic_data.py --input data/raw/sample.xlsx --rows 1000000
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from src.data.loader import iter_chunks


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True)
    parser.add_argument("--rows", type=int, default=1_000_000)
    parser.add_argument("--output", default="data/raw/synthetic_jobs.csv")
    args = parser.parse_args()

    sample = pd.concat(iter_chunks(args.input), ignore_index=True)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    posted = pd.to_datetime(sample["first_posting_date"], format="mixed")

    written, copy_number = 0, 0
    while written < args.rows:
        copy = sample.iloc[: args.rows - written].copy()
        copy["snapshot_id"] = [str(written + i) for i in range(len(copy))]
        shifted = posted.iloc[: len(copy)] + pd.DateOffset(months=copy_number % 24)
        copy["first_posting_date"] = shifted.dt.strftime("%Y-%m-%d")
        copy["original_job_title"] = copy["original_job_title"] + f" v{copy_number}"
        copy.to_csv(output, mode="w" if copy_number == 0 else "a",
                    header=copy_number == 0, index=False)
        written += len(copy)
        copy_number += 1
    print(f"Wrote {written:,} rows to {output}")


if __name__ == "__main__":
    main()
