# Data dictionary

Observed on the first export sample: **6,611 rows, 65 columns**, all first posted in
January 2026. Numbers below describe that sample and will move on the full data.

| Group | Raw columns | Notes |
|-------|-------------|-------|
| Identity | `WIC Job Location Snapshot ID` | unique per row |
| Title | `Job Title`, `Original Job Title` | standardised title vs. employer wording (mixed English/French and casing) |
| Occupation | `NOC 2016 Code`/`Name`, `NOC21 Code`/`Name` | Excel drops leading zeros (`0112` arrives as `112`) |
| Source | `External Indicator` | 1 = externally sourced posting (58.9%) |
| Posting | `First Posting Date`, `Vacancy Count` | vacancies range 1 to 100 |
| Employer / requirement | `Official Language`, `Education LOS`, `Experience Level`, `Government Type`, `Placement Agency`, `NAICS` | only filled for non-external postings (except language) |
| Location | `Province/Territory`, `City`, `Work Location Postal Code`, `Economic Region`, `Various Location` | `Various Location` is always `No` in the sample |
| Employment | `Employment Type`, `Employment Term`, start and end dates | |
| Schedule | 12 `Employment Term *` Yes/No flags | non-external postings only |
| Salary | `Salary Condition Detail`, `Salary Per`, `Salary Minimum`, `Salary Maximum` | some pay periods are mislabelled (see cleaning) |
| Benefits | 17 `Salary Condition *` / `Condition Vision Care` flags | only `No` or missing in the sample |
| Commission | `Commission PER`, `Commission Type` | 99.7% missing |
| Hours | `Hours Per`, `Hours Minimum`, `Hours Maximum` | weekly, bi-weekly, monthly or yearly |
| Work hours | `Work Hours`, `Work Hours From Time`, `Work Hours To Time` | times present for 1.7% of rows |

## Missing values

The export writes missing values as the strings `NA` and `*No data`, not as empty cells.

Missingness is **structural**: education, experience, industry, placement agency and all
schedule and benefit flags are missing for 100% of external postings and about 0% of the
others. Filling those with the mode would invent data for most of the dataset, so the
pipeline keeps them as "not reported".
