# Canada Job Bank postings

From 2024-01-01 through 2026-11-30, 2,549,649 postings advertised **3,900,059 vacancies**. Each posting can advertise multiple openings. The table contains 108 columns after feature engineering.

## Demand

- The median day had 3,788 vacancies. The highest count was 20,891 on 2026-10-31.
- Across 1,065 calendar days, employers posted an average of 2,394 listings per day. 8.3% appeared on weekends.
- Ontario accounted for 31.1% of postings. The three busiest provinces accounted for 70.4%.
- Toronto led cities with 111,454 postings.
- Among identified occupations, Cooks had the most vacancies (170,856).
- 85.6% of postings that stated a work type were full time.

![daily vacancies](figures/16_daily_vacancies.png)

![postings over time](figures/11_postings_over_time.png)

![demand by province](figures/08_demand_by_province.png)

![top cities](figures/09_top_cities.png)

![top occupations](figures/10_top_occupations.png)

![employment terms](figures/12_employment_terms.png)

![schedule conditions](figures/13_schedule_conditions.png)

## Missing information

External sources supplied 64.7% of listings. They often omit requirements and schedules. A missing requirement does not mean the employer waived it. Province totals exclude records without a province.

![missingness by source](figures/01_missingness_by_source.png)

## Advertised pay

These figures use annualized full-time equivalents in Canadian dollars. Hourly rates assume 2,080 hours per year. Missing and unresolved amounts are excluded.

- Median pay was **$52,000**. The middle half ranged from $41,600 to $71,510.
- Salary skewness was 5.5. The analysis kept 1,814 flagged outliers.
- Provincial and territorial medians ranged from Prince Edward Island ($41,600) to Nunavut ($72,800).
- Occupational group medians ranged from Natural resources and agriculture ($38,480) to Legislative and senior management ($114,400).

![salary distribution](figures/02_salary_distribution.png)

![salary by province](figures/03_salary_by_province.png)

![salary by occupation](figures/04_salary_by_occupation.png)

![salary by teer](figures/05_salary_by_teer.png)

![salary by requirements](figures/06_salary_by_requirements.png)

![salary province occupation](figures/07_salary_province_occupation.png)

### Salary differences across groups

| Test | Factor | p-value | Effect size |
|---|---|---|---|
| Kruskal-Wallis | province | <0.001 | 0.019 (epsilon squared) |
| Kruskal-Wallis | noc_broad_name | <0.001 | 0.292 (epsilon squared) |
| Kruskal-Wallis | noc_teer | <0.001 | 0.344 (epsilon squared) |
| Kruskal-Wallis | employment_term | <0.001 | 0.024 (epsilon squared) |
| Mann-Whitney U | external vs internal | <0.001 | 0.097 (rank-biserial) |

With millions of postings, small differences can yield tiny p-values. Use effect sizes to judge the size of each association. These comparisons cannot establish what caused the differences.

## Relationships

Strongest numeric correlations with pay (Spearman)

- `noc_teer` -0.58
- `education_level` +0.44
- `experience_years` +0.38
- `salary_range_pct` +0.23
- `unsocial_hours_score` -0.22

Strongest categorical associations (Cramér’s V)

- `province` and `official_language` 0.53
- `official_language` and `is_external` 0.45
- `noc_teer` and `education` 0.39
- `noc_broad_name` and `noc_teer` 0.36
- `noc_teer` and `salary_band` 0.33
- `education` and `salary_band` 0.33

![correlation numeric](figures/14_correlation_numeric.png)

![association categorical](figures/15_association_categorical.png)

## Forecasting considerations

- A vacancy belongs to both a location and an occupation when both are known. Summing the two views would count it twice.
- Keep each segment’s history separate. Only use information available before the day being predicted, plus known calendar information.
- Full-export rankings, salary comparisons and market shares are descriptive. Exclude them from time-based forecasts.
- A short history limits how reliably yearly patterns can be estimated.
