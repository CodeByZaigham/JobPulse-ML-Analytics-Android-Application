"""Run the whole project up to EDA: profile, clean, engineer features, analyse.

Usage:  python run_pipeline.py --input data/raw/Canada_Job_Postings_2024_2026.csv
"""
import argparse
import time

from src.cleaning import pipeline as cleaning
from src.config import CHUNK_SIZE, CLEAN_FILE
from src.eda import run_eda
from src.features import build_features
from src.quality import profile


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--input", required=True, help=".csv, .xlsx or .parquet export")
    parser.add_argument("--chunksize", type=int, default=CHUNK_SIZE)
    parser.add_argument("--skip-profile", action="store_true")
    args = parser.parse_args()

    steps = [
        ("profile", lambda: profile.profile(args.input, chunksize=args.chunksize)),
        ("clean", lambda: cleaning.run(args.input, CLEAN_FILE, args.chunksize)),
        ("features", lambda: build_features.run(chunksize=args.chunksize, return_frame=False)),
        ("eda", run_eda.run),
    ]
    for name, step in steps:
        if name == "profile" and args.skip_profile:
            continue
        started = time.time()
        print(f"\n=== {name} ===")
        step()
        print(f"{name} finished in {time.time() - started:,.1f}s")


if __name__ == "__main__":
    main()
