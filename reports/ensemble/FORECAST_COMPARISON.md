# JobPulse · Improving daily vacancy forecasts

Validation selected the **updated model average**. Its test MAE was **79.95 vacancies** and its RMSE was **542.20**. The original LSTM scored 81.93 and 542.18, respectively.

The selected forecast had a lower average absolute error than the original LSTM in 20 of 24 markets and 4 of 5 months. In November its MAE was 0.12 vacancies higher.

## Side-by-side results

| Model | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test WAPE | Test R² |
|---|---:|---:|---:|---:|---:|---:|
| Original Random Forest | 51.40 | 111.16 | 82.36 | 543.23 | 29.71% | 0.2752 |
| Original LSTM | 50.64 | 111.91 | 81.93 | 542.18 | 29.55% | 0.2780 |
| Updated Random Forest | 50.59 | 109.95 | 80.86 | 542.58 | 29.17% | 0.2769 |
| Updated LSTM pair | 49.65 | 109.76 | 80.87 | 542.59 | 29.17% | 0.2769 |
| Selected · Updated model average | 49.61 | 109.12 | 79.95 | 542.20 | 28.84% | 0.2779 |

Validation pools 11,688 forecasts from three chronological periods. The earlier LSTM report shows only the final period. Test scores use every market and every date from July 1 through November 30, 2026. The 13 geographic series and 11 occupation series overlap. Adding their counts would double-count openings.

MAE measures the average absolute miss. RMSE gives large misses more weight. WAPE divides total absolute error by total observed vacancies across these forecasts. R² measures the fraction of variation explained relative to a constant equal to the evaluation mean. None of these metrics measures the percentage of correct classifications.

![Monthly changes in MAE and dates driving squared error](errors.png)

## What would it take to reach R² of 0.80?

On these same 3,672 forecasts, R² of 0.80 requires RMSE no higher than **285.35**. This follows from R² = 1 − MSE / variance of the observed counts, using the population variance.

On October 31, Québec recorded 20,178 vacancies and the selected forecast was 107.3. Keeping just this one miss and making every other forecast perfect would still give RMSE of **331.22**. The three largest error dates contributed **93.8%** of total squared error. All remain in the reported metrics.

A useful next experiment needs information that is available before a bulk release, such as a timestamped employer hiring schedule or publication queue. Confirm availability at forecast time and evaluate on genuinely new dates. This replay was previously inspected during the original work on both models.

## What changed

- Both models use a 30-day history through yesterday. Added features describe local and national posting volumes, weekday and weekend demand, Canada-wide holiday coverage and the end of December. National ad volumes use the occupation view only.
- The updated forest has 192 trees. The updated LSTM averages two fits with fixed seeds and smooth L1 loss thresholds of 0.12 and 0.60. This balances sensitivity to large misses. Validation picked epoch 27 for the pair with seven epochs of patience.
- We compared each version and three fixed equal-weight averages. A replacement had to lower pooled RMSE, beat the Original Random Forest on RMSE in at least two windows, and match or improve the best original pooled MAE. The qualifying candidate with the lowest pooled RMSE won.
- The selected forecast gives equal weight to Updated Random Forest and Updated LSTM pair. The averaging rule was fixed before scoring the later dates.
- The selected components were refitted on 21,168 examples through 2026-06-30. All weights stayed frozen throughout testing. The replay assumes the previous day's posting and vacancy totals are available when the forecast is made.

## How certain is the difference?

Positive differences favor the selected forecast. Approximate 95% intervals use 5,000 paired resamples of seven consecutive days, keeping all markets together. Intervals that include zero allow for a reversal. Rare spikes limit how well this method represents future errors.

| Original comparator | Metric | Error reduction | 95% interval |
|---|---|---:|---:|
| Original Random Forest | MAE | +2.41 | +0.81 to +4.10 |
| Original Random Forest | RMSE | +1.03 | -0.38 to +5.09 |
| Original LSTM | MAE | +1.98 | +0.28 to +3.76 |
| Original LSTM | RMSE | -0.02 | -1.13 to +4.11 |

[Validation results](validation.csv) · [Learning curve](learning_curve.csv) · [All market scores](test_metrics.csv) · [All months](test_by_month.csv) · [Paired comparisons](paired.csv) · [December 1 estimates](next_day.csv)
