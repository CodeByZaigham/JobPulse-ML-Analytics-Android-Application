# Canada Job Bank data dictionary

The local export contains 2,673,581 rows and 65 columns. It covers January 1,
2024 through November 30, 2026. The [raw profile](../reports/data_quality/column_profile.csv)
lists counts for every column. The [schema](../src/data/schema.py) maps original
headers to the names used by Python.

| Group | Source fields | Interpretation |
|---|---|---|
| Identity | WIC Job Location Snapshot ID | 2,255,622 distinct reported IDs. Missing on 417,959 rows. |
| Titles | Job Title, Original Job Title | Standard title and employer wording in English or French |
| Occupation | NOC 2016 and NOC21 codes and names | Restore leading zeros to four and five digits respectively |
| Source | External Indicator | 1 for external postings, 0 for internal |
| Demand | First Posting Date, Vacancy Count | Date first advertised and number of openings in a posting. Raw counts range from 1 to 999. |
| Requirements | Official Language, Education LOS, Experience Level, Government Type, Placement Agency, NAICS | Missingness depends on the posting source |
| Geography | Province/Territory, City, Work Location Postal Code, Economic Region, Various Location | Province totals exclude postings without a province |
| Employment | Employment Type, Employment Term and dates | Work type, contract and expected dates |
| Schedule | Employment Term flags | Twelve Yes/No fields for working patterns |
| Pay | Salary Condition Detail, Salary Per, Salary Minimum and Maximum | Annualized full-time equivalents use 2,080 hours per year. Ambiguous periods stay unresolved. |
| Other compensation | Benefit flags, Commission PER, Commission Type | Benefits and commission details where reported |
| Hours | Hours Per, Hours Minimum and Maximum, Work Hours and times | Weekly equivalents and shift length where available |

## Missing values and duplicates

The loader reads text literally. Cleaning recognizes empty strings, `NA`, `*No data`
and other [configured tokens](../src/config.py). Education and schedule flags
are absent on external postings. A blank flag is unknown, not a negative answer.
See [missingness by source](../reports/data_quality/missingness_by_source.csv).

From June through September 2024 snapshot IDs were blank. Only reported IDs
participate in the first duplicate check. A separate check compares all 64
other raw fields before normalizing their values, across all batches. This rule
retains the first occurrence of identical content even if the IDs differ.
Distinct employers advertising identical details may be indistinguishable
under this rule. Counts refer to retained postings, not unique employers.
See the [monthly reconciliation](../reports/cleaning/monthly_audit.csv).

## Salary periods

Keep the reported period when both pay amounts fit its [configured range](../src/config.py).
For a missing or inconsistent period, check the entire pay range against all six
periods. Infer a replacement only when exactly one period fits and that period
is hourly or annual. A single amount counts as both ends of the range.

For example, CAD 90 with no period could be hourly or daily. Its salary stays
unresolved. A stated hourly rate of CAD 90 remains valid. The [cleaning
summary](../reports/cleaning/cleaning_summary.json) counts unresolved salaries
separately from missing amounts. Both groups still contribute to posting and
vacancy counts.
