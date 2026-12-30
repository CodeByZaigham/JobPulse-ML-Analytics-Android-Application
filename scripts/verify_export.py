"""Reconcile this specific Canada Job Bank export against the generated files.

Run as python -m scripts.verify_export after preparing the forecast examples.
This is deliberately separate from the general pipeline and its deduplicator.
"""
import csv
import hashlib
import json
from collections import Counter

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from src.config import (CLEAN_FILE, DEMAND_FILE, FEATURES_FILE, RAW_DIR, REPORTS_DIR,
                        SALARY_PLAUSIBLE_RANGE)
from src.features.prepare_demand import EXAMPLES_FILE, GROUP, HISTORY

RAW = RAW_DIR / "Canada_Job_Postings_2024_2026.csv"
CALENDAR = pd.date_range("2024-01-01", "2026-11-30", unit="ns")
MISSING = {"2024-06": 102939, "2024-07": 95790, "2024-08": 114076, "2024-09": 105154}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def inspect_csv():
    """Recount raw content independently using the CSV parser and 128-bit digests."""
    raw, missing, kept, vacancies = Counter(), Counter(), Counter(), Counter()
    seen = set()
    with RAW.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream)
        header = next(reader)
        check(len(header) == 65 and header[0] == "WIC Job Location Snapshot ID",
              "Unexpected CSV schema")
        posted = header.index("First Posting Date")
        count = header.index("Vacancy Count")
        for row in reader:
            check(len(row) == 65, f"Bad row at line {reader.line_num}")
            day = row[posted].replace("/", "-")
            raw[day] += 1
            if not row[0].strip():
                missing[day[:7]] += 1
            content = repr(row[1:]).encode()
            key = hashlib.blake2b(content, digest_size=16).digest()
            if key in seen:
                continue
            seen.add(key)
            kept[day] += 1
            vacancies[day] += int(row[count])
    check(sum(raw.values()) == 2673581 and missing == MISSING, "Unexpected raw counts")
    check(len(seen) == 2549649, "Content count differs from audited export")
    daily = pd.DataFrame({"raw": raw, "postings": kept, "vacancies": vacancies}).sort_index()
    daily.index = pd.to_datetime(daily.index).as_unit("ns")
    check(daily.index.equals(CALENDAR), "Incomplete raw date coverage")
    monthly = daily.groupby(daily.index.strftime("%Y-%m")).sum()
    monthly["missing_ids"] = [missing[month] for month in monthly.index]
    monthly["removed_content"] = monthly["raw"] - monthly["postings"]
    print("Independent CSV counts verified")
    return daily, monthly


def aggregate(frame):
    return frame.groupby("first_posting_date").agg(
        postings=("vacancy_count", "size"), vacancies=("vacancy_count", "sum"))


def verify_salaries(summary):
    columns = ["salary_min", "salary_max", "salary_per", "salary_status", "annual_salary_mid"]
    pay = pd.read_parquet(CLEAN_FILE, columns=columns)
    check(pay.salary_status.value_counts().to_dict() == summary["salary_status"],
          "Salary counts disagree with the cleaning report")
    unknown = pay.salary_status.isin(["missing", "unresolved"])
    check(pay.annual_salary_mid.isna().equals(unknown) and pay.salary_per.isna().equals(unknown),
          "Missing or unresolved salary was used in the analysis")
    # Check every inferred period against all alternatives, independent of the cleaner.
    inferred = pay[pay.salary_status.isin(["period_corrected", "period_inferred"])]
    for row in inferred.itertuples():
        matches = [unit for unit, (low, high) in SALARY_PLAUSIBLE_RANGE.items()
                   if low <= row.salary_min <= row.salary_max <= high]
        check(matches == [row.salary_per] and row.salary_per in ("hour", "year"),
              "Inferred salary period is ambiguous or unsupported")


def verify():
    daily, monthly = inspect_csv()
    summary = json.loads((REPORTS_DIR / "cleaning" / "cleaning_summary.json").read_text())
    check(summary["missing_snapshot_ids"] == sum(MISSING.values()) and
          summary["removed_duplicate_ids"] == 0 and
          summary["removed_duplicate_content"] == 123932, "Unexpected cleaning report")
    verify_salaries(summary)
    clean = pd.read_parquet(CLEAN_FILE, columns=["first_posting_date", "vacancy_count",
                                                 "snapshot_id", "province"])
    ids = clean["snapshot_id"].dropna()
    check(ids.is_unique, "Duplicate reported IDs after cleaning")
    check(len(clean) == 2549649 and clean["province"].isna().sum() == 706, "Clean totals")
    check(clean["first_posting_date"].notna().all(), "Missing posting dates")
    expected = daily[["postings", "vacancies"]]
    pd.testing.assert_frame_equal(aggregate(clean), expected, check_names=False, check_freq=False)
    reported = pd.read_csv(REPORTS_DIR / "eda/tables/daily_postings.csv", index_col="date")
    reported.index = pd.to_datetime(reported.index).as_unit("ns")
    pd.testing.assert_frame_equal(reported, expected, check_names=False, check_freq=False)
    schema = pq.read_schema(FEATURES_FILE)
    check(len(set(schema.names) - set(pq.read_schema(CLEAN_FILE).names)) == 52,
          "Unexpected feature count")
    features = pd.read_parquet(FEATURES_FILE, columns=list(clean))
    pd.testing.assert_frame_equal(clean, features)
    panel = pd.read_parquet(DEMAND_FILE)
    check(len(panel) == 25560 and not panel.duplicated([*GROUP, "date"]).any(), "Panel keys")
    for kind, n, reference in [("occupation", 11, expected),
                               ("province", 13, aggregate(clean.dropna(subset=["province"])))]:
        part = panel.loc[panel.segment_type == kind]
        check(part.segment.nunique() == n, f"Expected {n} {kind} groups")
        totals = part.groupby("date")[["postings", "vacancies"]].sum()
        pd.testing.assert_frame_equal(totals, reference, check_names=False, check_freq=False)

    examples = pd.read_parquet(EXAMPLES_FILE)
    check(len(examples) == 24 * (len(CALENDAR) - len(HISTORY)), "Example count")
    check(not examples.isna().any().any(), "Missing forecast values")
    check(examples.groupby("date")["split"].nunique().eq(1).all(), "Split overlap")
    for key, series in panel.groupby(GROUP):
        series = series.sort_values("date")
        np.testing.assert_array_equal(series.date.to_numpy(), CALENDAR.to_numpy())
        rows = examples.loc[(examples.segment_type == key[0]) & (examples.segment == key[1])]
        expected_windows = np.lib.stride_tricks.sliding_window_view(
            series.vacancies.to_numpy(), len(HISTORY) + 1)
        np.testing.assert_array_equal(rows[[*HISTORY, "vacancies"]].to_numpy(), expected_windows)
        future = series.iloc[len(HISTORY):]
        np.testing.assert_array_equal(rows.date.to_numpy(), future.date.to_numpy())
        for column in rows.columns.intersection(panel.columns):
            if column.startswith("vacancies_"):
                np.testing.assert_allclose(rows[column], future[column], atol=1e-5)
    monthly.to_csv(REPORTS_DIR / "cleaning" / "monthly_audit.csv", index_label="month")
    print(f"Verified {len(clean):,} postings, {len(panel):,} panel rows and {len(examples):,} examples")


if __name__ == "__main__":
    verify()
