# JobPulse-ML-Analytics-Android-Application
End-to-end machine learning project on Canadian job market data: preprocessing, exploratory data analysis, Random Forest forecasting, delivered through a native Android dashboard built in Java and Kotlin.

## Progress

| Stage | Status |
|-------|--------|
| Data quality profiling | done |
| Cleaning | done |
| Feature engineering | done |
| Exploratory data analysis | done |
| Random Forest forecasting | next |
| Android dashboard | planned |

## Run it

```bash
pip install -r requirements.txt
python run_pipeline.py --input data/raw/canadian_job_market_data.csv
pytest
```

`.csv`, `.xlsx` and `.parquet` inputs work. CSV is recommended for the full data.

## Layout

```
src/data/        chunked loading and column names
src/quality/     profile of the raw export
src/cleaning/    one module per problem, joined by pipeline.py
src/features/    feature groups and the daily demand panel
src/eda/         charts, tables and the generated report
tests/           cleaning and feature tests
docs/            data dictionary and feature catalogue
reports/         outputs from the sample run
```

## Performance

Tested with a synthetic file of 10,00,000 rows (the sample repeated, built by
`scripts/make_synthetic_data.py`), CSV input, on a 2 CPU Linux machine:

| Stage | Time |
|-------|------|
| Data quality profile | about 13 s |
| Cleaning (chunks of 1,00,000 rows) | about 83 s |
| Feature engineering | about 10 s |
| EDA | about 24 s |

The whole run took a little over 2 minutes and peaked near 2.8 GB of memory. Real data
with more distinct values may need somewhat more.
