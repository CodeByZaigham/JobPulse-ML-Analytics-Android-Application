"""Run every analysis and write figures, tables and the summary report.

Usage:  python -m src.eda.run_eda
"""
import argparse
from pathlib import Path

import pandas as pd

from src.config import FEATURES_FILE, REPORTS_DIR
from src.eda import market_analysis, overview, relationships, salary_analysis
from src.eda.report import write_report


def run(features_path=FEATURES_FILE, out_dir=REPORTS_DIR / "eda") -> None:
    out_dir = Path(out_dir)
    figures, tables = out_dir / "figures", out_dir / "tables"
    figures.mkdir(parents=True, exist_ok=True)
    tables.mkdir(parents=True, exist_ok=True)
    frame = pd.read_parquet(features_path)

    results = [module.run(frame, figures, tables)
               for module in (overview, salary_analysis, market_analysis, relationships)]
    write_report(out_dir / "EDA_REPORT.md", *results)
    print(f"EDA written to {out_dir}")


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    run()
