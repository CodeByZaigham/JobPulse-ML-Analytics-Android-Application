# JobPulse-ML-Analytics-Android-Application
End-to-end machine learning project on Canadian job market data: preprocessing, exploratory data analysis, Random Forest forecasting, delivered through a native Android dashboard built in Java and Kotlin.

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
