# Feature catalogue

Built by `src/features/`. Missing inputs usually remain unknown. Postings without an occupation code enter the `Not classified` group.

## Salary (all derived from pay: exclude when predicting salary)

| Feature | Meaning |
|---------|---------|
| `annual_salary_min`, `_max`, `_mid` | full-time equivalent in CAD (2080 hours a year) |
| `hourly_salary_mid` | annual midpoint divided by 2080 |
| `salary_outlier` | annual midpoint outside 20k to 400k (kept, only flagged) |
| `has_salary_range`, `salary_range_width`, `salary_range_pct` | whether and how widely a range is advertised |
| `log_annual_salary` | log of the midpoint, for the right skew |
| `salary_band` | five fixed bands from under 35k to 100k+ |
| `salary_vs_noc_median`, `salary_vs_province_median` | pay relative to the group (groups of 10 or more) |
| `salary_pct_rank_in_noc` | percentile inside the occupation |
| `weekly_pay_estimate` | hourly midpoint times weekly hours |

## Occupation and title

| Feature | Meaning |
|---------|---------|
| `noc_broad_code`, `noc_broad_name` | first digit of the NOC 2021 code |
| `noc_major_group` | first two digits |
| `noc_teer` | second digit: 0 management to 5 no formal education |
| `title_seniority` | intern, management, supervisory, senior, junior or unspecified |
| `title_looks_french` | heuristic on accents and common French words |
| `title_word_count` | words in the standard title |
| `noc_posting_share` | share of all postings in this occupation |

## Geography

| Feature | Meaning |
|---------|---------|
| `region_group` | Atlantic, Central, Prairies, West Coast, North |
| `fsa`, `is_rural` | first half of the postal code; rural if its second character is 0 |
| `province_posting_share`, `city_posting_share`, `economic_region_posting_share` | size of the local market |
| `is_major_city` | city holds at least 1% of postings |
| `postal_province_mismatch` | postal code disagrees with the province |

## Requirements, contract and schedule

| Feature | Meaning |
|---------|---------|
| `education_level` | ordinal 0 (none) to 7 (doctorate) |
| `experience_years` | midpoint of the experience bracket |
| `is_entry_level` | no experience and at most high school |
| `is_full_time`, `is_permanent`, `is_seasonal` | contract type |
| `term_duration_days`, `days_until_start` | from the term dates |
| `weekly_hours_mid`, `is_full_time_hours`, `shift_length_hours` | working time |
| `schedule_option_count`, `unsocial_hours_score` | number of schedule flags; evening, night and weekend |
| `requires_french`, `is_bilingual` | language requirement |
| `log_vacancy_count`, `is_bulk_hiring` | hiring volume; bulk means 10 or more |
| `posting_completeness` | share of optional fields that were filled |

## Time

`posting_year`, `posting_month`, `posting_week`, `posting_day_of_week`,
`posting_week_of_month`, `is_weekend_posting`, `days_since_first_posting` and
sine/cosine pairs for weekday and month.

## Demand panel (`demand_daily.parquet`)

One row per day for each province and each occupational category, with postings,
vacancies, lags of 1, 7 and 14 days, and rolling mean and standard deviation over 7
and 14 days. Lags and rolling values use earlier days only. `median_annual_salary`
and `postings` describe the same day as `vacancies`, so do not use them as inputs to
forecast it (use `median_salary_lag_1`).

## Before modelling

The `*_posting_share` and group-median features are computed on the whole dataset. For an
honest test score, recompute them from the training split only.

## Forecast examples (`demand_examples.parquet`)

Run `python -m src.features.prepare_demand` after generating the daily panel.
This independent preparation step assumes the previous day’s totals are available
before each new day. It creates examples without fitting any model or scaler.

- `date` is the target day. `vacancies` is its label. Use `segment_type` and
  `segment` together to identify the series.
- `vacancies_lag_30` through `vacancies_lag_1` are the 30 most recent complete
  days in oldest-to-newest order. The first 30 days of each series supply history.
- The remaining six numeric inputs are the 7- and 14-day means and sample standard
  deviations of those earlier counts, target weekday (Monday = 0) and month.
- The raw panel retains missing historical values and missing salaries. The
  examples exclude salary, same-day postings, global posting statistics and
  any rows without a complete history. A segment with no postings on a covered
  day has zero recorded demand. A day missing across the export needs investigation.
- Province and occupation totals overlap. The occupation view includes the
  unclassified group. The province view excludes 706 postings with no province.
  Do not add these views together.
- `split` is assigned by target date for all series. Training ends January 31,
  2026. Validation runs February through June 2026. Testing runs July through
  November 2026. Change cutoffs with `--validation-start` and `--test-start`.
- This supports rolling **one-day-ahead** evaluation. During validation and testing,
  only already observed days can enter the next window. A multi-day forecast
  from a single date cannot use later actual values.
- Keep the test period separate from model selection. Fit any future scaling
  only on training data. Never use the split name or target as a predictor.

See [the exact input names and split counts](../reports/features/demand_examples.json).
