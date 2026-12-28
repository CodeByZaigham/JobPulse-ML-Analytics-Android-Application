# Next-day vacancy forecasts

Across 3,672 test segment-days, Random Forest missed the actual count by **82.36 vacancies on average**. Its mean absolute error (MAE) was 10.8% lower than the validation-selected benchmark (4-week weekday median, 92.31). It reduced MAE in 23 of 24 series.

![Comparison of prediction errors](figures/model_comparison.png)

## Results

| Method | Validation MAE | Test MAE | Test RMSE | Test WAPE | Test R² | Test bias |
|---|---:|---:|---:|---:|---:|---:|
| Yesterday | 124.35 | 191.75 | 784.26 | 69.17% | -0.511 | -0.39 |
| Last week | 73.90 | 129.72 | 754.06 | 46.79% | -0.397 | -4.79 |
| 7-day mean | 118.57 | 174.97 | 595.49 | 63.11% | 0.129 | -2.39 |
| 4-week weekday median | 56.97 | 92.31 | 544.46 | 33.30% | 0.272 | -28.29 |
| Random Forest | 50.45 | 82.36 | 543.23 | 29.71% | 0.275 | -32.84 |

MAE and RMSE are in vacancies. RMSE puts more weight on large misses. WAPE divides total absolute error by total observed counts. Bias is prediction minus observation. R² compares squared errors with variation around the observed mean. Undefined WAPE or R² is left blank.

The figures above give each segment-day equal weight for MAE. Large markets can still dominate absolute errors. A posting can occur in both views, so these are scores for 24 forecast tasks, not totals for Canada.

### Test errors by view

| View | 4-week weekday median MAE | Forest MAE | Series improved |
|---|---:|---:|---:|
| Province | 86.69 | 77.31 | 12 of 13 |
| Occupation | 98.95 | 88.34 | 11 of 11 |

![Percentage improvement by series](figures/segment_gains.png)

### How stable is the difference?

The benchmark MAE minus forest MAE was +9.94 vacancies. The approximate 95% interval was **+5.18 to +15.49**. The interval excludes zero for this sample and resampling scheme.

The paired bootstrap drew 5,000 samples of circular seven-day blocks with all segments kept together. This preserves short-term dependence but cannot capture every seasonal shift. The interval describes average error differences, not future vacancy ranges.

### Actual and predicted vacancies

The last six weeks for two large series show how the models follow weekday patterns. The daily error chart covers every test date, including hiring spikes.

![Two forecast examples](figures/actual_and_predicted.png)

![Daily absolute and signed errors](figures/daily_errors.png)

### Large hiring days

Random Forest underpredicted by 32.84 vacancies on average across all segment-days. Its RMSE was 1.24 vacancies lower than the benchmark’s. Three dates (Jul 01, Oct 31, Nov 27) accounted for **93.5% of the forest’s total squared error**. These dates were identified after scoring. All are included in the comparison.

The largest miss was in Québec on 2026-10-31. The forest predicted 139 vacancies and the benchmark predicted 107. The recorded count was 20,178. The previous 30 days alone gave neither method enough information to anticipate that spike.

## Checking the changes on earlier dates

Each row uses a new forest trained only on dates preceding that row. All three versions use the original winner’s tree settings. The numbers are MAE in vacancies.

| Prediction dates | Original | Calendar | Calendar and relative volume |
|---|---:|---:|---:|
| 2025-03-01 to 2025-07-31 | 52.59 | 49.06 | 49.45 |
| 2025-08-01 to 2026-01-31 | 59.94 | 55.38 | 53.78 |
| 2026-02-01 to 2026-06-30 | 54.49 | 50.82 | 50.45 |

Calendar features include the annual cycle and holiday indicators from the Canadian provincial and territorial calendars. For occupation groups the holiday value is the fraction of those calendars marking the date. These are proxies for hiring patterns.

The relative version also divides vacancy counts by the median of the preceding four weekly averages, with a minimum divisor of one. Each forecast is converted back to vacancies using the same historical scale. A single large day affects just one of the four weekly averages.

A replacement had to lower pooled MAE by at least 1%, improve MAE in at least two windows including the last one, and keep pooled RMSE within 1% of the original or better. The lowest eligible MAE determined the choice. The selected version was **relative**.

On the July–November replay the original forest had MAE 89.25, RMSE 544.83 and R² 0.271. The earlier project analysis had already examined this period. This comparison uses the same dates and needs confirmation on newly collected data.

[All validation windows](rolling_validation.csv) · [Original and selected forest on the same test dates](forest_comparison.csv)

## How the comparison works

- Each prediction for day D uses 30 actual daily counts through D−1 from one segment. The next forecast can use the newly observed day. This assumes timely reporting.
- Baselines use yesterday, last week, the previous seven-day mean, or the median of the previous four matching weekdays. All rows use unrounded predictions.
- The initial search fitted 19 forest configurations on 17,568 examples through 2026-01-31. It compared them and four baselines using MAE on 3,600 examples from February through June 2026.
- After the three-window comparison, the selected forest was refitted on 21,168 examples through 2026-06-30. Weights stayed fixed from 2026-07-01 through 2026-11-30.
- Earlier exploratory analysis included the test period. Configuration selection used validation errors only. July and October vacancy spikes were retained in full.

### Selected forest

The selected configuration uses shared training and the **log** target, 128 trees per forest, depth limit 12, minimum leaf size 8, minimum split size 20 and feature fraction 0.45. The random seed was 42.

The initial search compared counts, log(1 + count) and the difference between log(1 + count) and log(1 + weekday median). Predictions return to vacancy units before scoring. Negative estimates are clipped at zero.

![Forest importance](figures/feature_importance.png)

Importance measures the fraction of training split improvement. Correlated lags can share credit and continuous predictors can receive more credit. This is descriptive, not evidence of causation.

## Supporting files

[Validation trials](validation_trials.csv) · [Validation scores](validation_metrics.csv) · [Test scores by series](test_metrics.csv) · [Monthly scores](test_by_month.csv) · [Feature importance](feature_importance.csv) · [Next-day estimates](next_day.csv)
