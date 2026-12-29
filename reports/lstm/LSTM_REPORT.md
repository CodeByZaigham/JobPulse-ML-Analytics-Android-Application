# JobPulse · LSTM vacancy forecasts

On 3,672 next-day forecasts from 2026-07-01 through 2026-11-30, the LSTM had a mean absolute error of **81.93 vacancies**. Random Forest scored 82.36. Lower errors are better.

[Build the offline memory explorer](../../README.md#lstm-forecasts) · [See all 24 next-day estimates](next_day.csv)

![Model comparison](figures/comparison.png)

| Method | Validation MAE | Validation RMSE | Test MAE | Test RMSE | Test WAPE | Test R² |
|---|---:|---:|---:|---:|---:|---:|
| Yesterday | 124.35 | 260.85 | 191.75 | 784.26 | 69.17% | -0.511 |
| Last week | 73.90 | 174.96 | 129.72 | 754.06 | 46.79% | -0.397 |
| 7-day mean | 118.57 | 215.11 | 174.97 | 595.49 | 63.11% | 0.129 |
| 4-week weekday median | 56.97 | 135.70 | 92.31 | 544.46 | 33.30% | 0.272 |
| Random Forest | 50.45 | 121.07 | 82.36 | 543.23 | 29.71% | 0.275 |
| LSTM | 50.17 | 122.62 | 81.93 | 542.18 | 29.55% | 0.278 |

MAE is the average absolute miss per market and day. RMSE gives more weight to large misses. WAPE is total absolute error divided by total observed counts. R² compares squared errors with variation around the mean. The two market views overlap, so adding all 24 series would double-count many vacancies.

The LSTM had lower MAE than the forest in 14 of 24 series. The difference in pooled MAE (forest minus LSTM) was +0.43 vacancies. A paired 7-day circular block bootstrap with 5,000 draws gave an approximate 95% interval of -1.35 to +2.40. The interval includes zero. The small lead could reverse on new dates.

## A forecast from start to finish

![Previous 30 days in Ontario and the next day](figures/ontario.png)

On Monday, November 30, Ontario advertised **1,154** vacancies. The LSTM forecast was **1,140.0**, an absolute miss of 14.0. The four preceding Mondays had 1,298, 1,348, 1,159, 1,269 vacancies. Their median was 1,283.5.

1. Read 30 days from oldest to newest. Divide counts by the median of four recent weekly averages (minimum one), then use log(1 + relative count) as a daily input.
2. Start each window with empty memory. Each of 24 cells computes a forget gate for earlier memory and an input gate for a proposed update. The output gate controls how much of the updated state becomes a signal to the next step.
3. Combine the final signals and the average signals from the four matching weekdays with a learned market identifier, the weekday median, scale and calendar features. Convert the result back to nonnegative vacancy counts. The model never sees the target day's observed demand when predicting it.

The explorer replays the real saved weights on five month ends and the three largest squared-error dates. Overlapping dates appear once. Gate values explain the calculation, not the economic causes of hiring.

## Where the models struggle

Three dates (Jul 01, Oct 31, Nov 27) accounted for 93.5% of LSTM squared error. The largest miss was Québec on 2026-10-31. The observed count was 20,178 and the LSTM predicted 138.1. Overall signed error averaged -36.05 vacancies (prediction minus actual). All observed spikes remain in the scores.

## Training and validation

![Training loss and validation error](figures/learning.png)

Two small networks predicted normalized demand directly or learned a correction to the median of the previous four matching weekdays. Each uses a single 24-unit LSTM, a four-dimensional market embedding, a 32-unit hidden layer and 10% dropout. The loss uses smooth L1 on normalized counts weighted by the square root of each window’s scale. The optimizer is AdamW with gradient clipping.

The selected **direct** network has 5,377 parameters. Both designs were checked across the same three expanding validation periods as Random Forest. The training loop stopped after seven epochs without an improvement or at 40 epochs. The lowest pooled validation MAE was 50.64 at epoch 28. The table above reports the last validation period only (February through June 2026).

After selection, weights were fit from scratch on 21,168 examples through 2026-06-30. Weights stayed fixed during testing. Forecasts assume yesterday's actual demand is available. The same later dates were previously examined for Random Forest. Future data is needed to confirm generalization.

[Validation windows](validation_folds.csv) · [Training history](learning_curves.csv) · [Test scores by segment](test_metrics.csv) · [Test scores by month](test_by_month.csv) · [Paired comparisons](paired_mae.json)
