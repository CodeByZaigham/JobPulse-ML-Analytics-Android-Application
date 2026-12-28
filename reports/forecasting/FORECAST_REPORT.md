# Next-day vacancy forecasts

Across 3,672 test segment-days, Random Forest missed the actual count by **89.25 vacancies on average**. Its mean absolute error (MAE) was 3.3% lower than the validation-selected benchmark (4-week weekday median, 92.31). It reduced MAE in 21 of 24 series.

![Comparison of prediction errors](figures/model_comparison.png)

## Results

| Method | Validation MAE | Test MAE | Test RMSE | Test WAPE | Test R² | Test bias |
|---|---:|---:|---:|---:|---:|---:|
| Yesterday | 124.35 | 191.75 | 784.26 | 69.17% | -0.511 | -0.39 |
| Last week | 73.90 | 129.72 | 754.06 | 46.79% | -0.397 | -4.79 |
| 7-day mean | 118.57 | 174.97 | 595.49 | 63.11% | 0.129 | -2.39 |
| 4-week weekday median | 56.97 | 92.31 | 544.46 | 33.30% | 0.272 | -28.29 |
| Random Forest | 54.49 | 89.25 | 544.83 | 32.19% | 0.271 | -41.40 |

MAE and RMSE are in vacancies. RMSE puts more weight on large misses. WAPE divides total absolute error by total observed counts. Bias is prediction minus observation. R² compares squared errors with variation around the observed mean. Undefined WAPE or R² is left blank.

The figures above give each segment-day equal weight for MAE. Large markets can still dominate absolute errors. A posting can occur in both views, so these are scores for 24 forecast tasks, not totals for Canada.

### Test errors by view

| View | 4-week weekday median MAE | Forest MAE | Series improved |
|---|---:|---:|---:|
| Province | 86.69 | 83.21 | 11 of 13 |
| Occupation | 98.95 | 96.39 | 10 of 11 |

![Percentage improvement by series](figures/segment_gains.png)

### How stable is the difference?

The benchmark MAE minus forest MAE was +3.06 vacancies. The approximate 95% interval was **+0.43 to +5.83**. The interval excludes zero for this sample and resampling scheme.

The paired bootstrap drew 5,000 samples of circular seven-day blocks with all segments kept together. This preserves short-term dependence but cannot capture every seasonal shift. The interval describes average error differences, not future vacancy ranges.

### Actual and predicted vacancies

The last six weeks for two large series show how the models follow weekday patterns. The daily error chart covers every test date, including hiring spikes.

![Two forecast examples](figures/actual_and_predicted.png)

![Daily absolute and signed errors](figures/daily_errors.png)

### Large hiring days

Random Forest underpredicted by 41.40 vacancies on average across all segment-days. Its RMSE was 0.37 vacancies higher than the benchmark’s. Three dates (Jul 01, Oct 31, Nov 27) accounted for **91.8% of the forest’s total squared error**. These dates were identified after scoring. All are included in the comparison.

The largest miss was in Québec on 2026-10-31. The forest predicted 101 vacancies and the benchmark predicted 107. The recorded count was 20,178. The previous 30 days alone gave neither method enough information to anticipate that spike.

## How the comparison works

- Each prediction for day D uses 30 actual daily counts through D−1 from one segment. The next forecast can use the newly observed day. This assumes timely reporting.
- Baselines use yesterday, last week, the previous seven-day mean, or the median of the previous four matching weekdays. All rows use unrounded predictions.
- Fit on 17,568 examples through 2026-01-31. Rank 19 forest configurations and four baselines using MAE on 3,600 examples from February through June 2026.
- Refit trial 3 on 21,168 examples through 2026-06-30. Keep weights fixed during the test period from 2026-07-01 through 2026-11-30.
- Earlier exploratory analysis included the test period. Configuration selection used validation errors only. July and October vacancy spikes were retained in full.

### Selected forest

The selected configuration uses shared training and the **log** target, 128 trees per forest, depth limit 12, minimum leaf size 8, minimum split size 20 and feature fraction 0.45. The random seed was 42.

The search compared counts, log(1 + count) and the difference between log(1 + count) and log(1 + weekday median). Predictions return to vacancy units before scoring. Negative estimates are clipped at zero.

![Forest importance](figures/feature_importance.png)

Importance measures the fraction of training split improvement. Correlated lags can share credit and continuous predictors can receive more credit. This is descriptive, not evidence of causation.

## Supporting files

[Validation trials](validation_trials.csv) · [Validation scores](validation_metrics.csv) · [Test scores by series](test_metrics.csv) · [Monthly scores](test_by_month.csv) · [Feature importance](feature_importance.csv) · [Next-day estimates](next_day.csv)
