# Local data

Keep the original export under `data/raw/`. Git ignores the raw data, generated
Parquet files and row-level salary inspection CSV. Only the placeholder in
`raw/` is tracked. The [project instructions](../README.md) describe the HDD setup.

| Path under `data/` | Contents |
|---|---|
| `raw/Canada_Job_Postings_2024_2026.csv` | Original Canada Job Bank export, read only |
| `interim/jobs_clean.parquet` | One retained posting per row after duplicate checks and cleaning |
| `processed/jobs_features.parquet` | Posting-level features for descriptive analysis |
| `processed/demand_daily.parquet` | Daily counts, salaries and history by province or occupation |
| `processed/demand_examples.parquet` | Next-day targets, previous 30 vacancy counts, rolling summaries and split labels |
| `processed/forecasts/validation.parquet` | Actual counts and forecasts from the training-only selection stage |
| `processed/forecasts/test.parquet` | Actual counts and forecasts from the frozen evaluation stage |

The pipeline also accepts XLSX and Parquet exports with compatible headers.
Use CSV or Parquet for the full data. The audit in `scripts/verify_export.py` is
specific to this named CSV and its expected date range.
