# JobPulse

JobPulse is a university Big Data project exploring Canada Job Bank postings and forecasting daily hiring demand. It covers data quality, cleaning, feature engineering, exploratory analysis, four forecasting baselines, Random Forest and LSTM. A read-only FastAPI backend serves the analytics and forecasts, and a [Streamlit dashboard](dashboard/README.md) shows each stage interactively. A native Kotlin and Jetpack Compose [Android app](frontend/README.md) reads the same API.

[Run the published models](#run-the-published-models) · [Linux setup](#reproduce-on-linux) · [Windows PowerShell setup](#reproduce-on-windows) · [Forecasting](#forecast-daily-vacancies) · [FastAPI](#fastapi-backend) · [Dashboard](#streamlit-dashboard) · [Android app](frontend/README.md)

**Running the app backend?** A fresh clone includes the [FastAPI inputs](data/README.md)
and the [three final model files](#run-the-published-models). Follow the
[backend quick start](backend/README.md#start-locally) to serve all 16 endpoints
without the raw export or model training. The full pipeline instructions below
are for rebuilding the analysis.

## Full export results

The local CSV covers **January 1, 2024 through November 30, 2026**. The pipeline retained **2,549,649 postings advertising 3,900,059 vacancies**.

| Stage | Result | Evidence |
|---|---|---|
| Raw profile | 2,673,581 rows and 65 columns | [Field profile](reports/data_quality/column_profile.csv) |
| Cleaning | 417,959 missing IDs, 0 duplicate IDs removed, 123,932 content duplicates removed | [Cleaning summary](reports/cleaning/cleaning_summary.json) and [monthly audit](reports/cleaning/monthly_audit.csv) |
| Posting features | 56 cleaned columns and 52 additional features | [Feature summary](reports/features/feature_summary.json) |
| Daily demand | 1,065 days across 13 provinces and territories and 11 occupation groups, including unclassified | [Feature catalogue](docs/feature_catalogue.md) |
| Forecast preparation | 24,840 examples with a 30-day history and next-day vacancy target | [Split dates and inputs](reports/features/demand_examples.json) |

[Read the full exploratory analysis](reports/eda/EDA_REPORT.md) or view the [daily counts](reports/eda/tables/daily_postings.csv).

![Daily vacancies and seven-day average](reports/eda/figures/16_daily_vacancies.png)

### Data quality and interpretation

- The June–September 2024 records lack snapshot IDs. Treating blank IDs as duplicates removed almost four months of history. The corrected pipeline checks reported IDs only and compares content for all records. It retains 417,955 more postings than the previous rule.
- October 2024 alone accounts for 50,143 duplicate-content removals. A match means all fields except the ID were identical. Without employer identifiers we cannot tell whether every such match represented the same underlying job.
- The two largest daily vacancy counts occurred July 1, 2026 (13,200) and October 31, 2026 (20,891). On July 1, 120 postings each advertised 100 vacancies. On October 31, external Québec postings titled “harvesting labourers” accounted for 14,010 openings. Both days remain in the data. Large batches can dominate forecasting errors and may reflect publication timing.
- The province view excludes 706 postings with missing province. Occupation totals include these postings. The views overlap and must be analysed separately.
- The [salary rule](docs/data_dictionary.md#salary-periods) leaves 307 previously estimated pay periods unresolved because multiple periods fit. All 307 postings still count toward demand. Salary values are excluded from the vacancy models.

## Reproduce on Linux

Place the original CSV in `data/raw/`. See [local files](data/README.md) and the [data dictionary](docs/data_dictionary.md). Run the following from the repository root. The project wrapper uses the current drive for the managed Python installation, virtual environment, package caches, temporary files and plot configuration. It leaves OS swap settings unchanged.

With `uv` available, run these setup commands **only for a fresh checkout**.

```bash
bash scripts/local.sh uv python install 3.12 --no-bin
bash scripts/local.sh uv venv --python 3.12 --managed-python .venv
bash scripts/local.sh uv pip install --python .venv/bin/python --only-binary :all: -r requirements-py312.lock
```

The lock file records the versions tested with Python 3.12.16 on Linux. The broader dependency ranges remain in `requirements.txt`. For an existing environment, start here.

```bash
bash scripts/local.sh uv pip check
bash scripts/local.sh python -m pytest -q
bash scripts/local.sh python run_pipeline.py --input data/raw/Canada_Job_Postings_2024_2026.csv --chunksize 50000
bash scripts/local.sh python -m src.features.prepare_demand
bash scripts/local.sh python -m scripts.verify_export
```

The pipeline refreshes the generated reports and Parquet files. Forecast preparation is a separate data-only step. Its default split dates apply to this export. The final audit independently reads the CSV, compares daily counts against the saved tables and checks every history window. It expects the full named export.

Continue with [Forecast daily vacancies](#forecast-daily-vacancies) using the Linux commands.

## Reproduce on Windows

Use **64-bit Windows (x86-64)** with PowerShell and `uv` available on your PATH.
Open PowerShell in the folder containing `run_pipeline.py`. Place the original
CSV at `data\raw\Canada_Job_Postings_2024_2026.csv`. See [local files](data/README.md)
for the expected input and outputs.

**1. Set up each new PowerShell session.** These settings keep the managed
Python installation, virtual environment, package cache, temporary files and
Matplotlib configuration under `.jobpulse\windows` on the project drive. The
Windows environment is separate from the Linux `.venv`. Keep this window open
for the remaining commands.

```powershell
uv --version
$state = Join-Path $PWD.Path '.jobpulse\windows'
$python = Join-Path $state 'venv\Scripts\python.exe'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $state 'python'
$env:UV_CACHE_DIR = Join-Path $state 'cache'
$env:UV_LINK_MODE = 'copy'
$env:MPLCONFIGDIR = Join-Path $state 'matplotlib'
$env:TEMP = Join-Path $state 'tmp'
$env:TMP = $env:TEMP
$env:PYTHONUTF8 = '1'
$env:OPENBLAS_NUM_THREADS = '2'
$env:OMP_NUM_THREADS = '2'
New-Item -ItemType Directory -Force -Path $env:TEMP, $env:MPLCONFIGDIR | Out-Null
```

**2. Create the environment once per checkout.** The commands use the
environment's Python executable directly, so activation is optional.

```powershell
uv python install 3.12.16 --no-bin --no-registry
uv venv --python 3.12.16 --managed-python "$state\venv"
uv pip install --python $python --only-binary ':all:' -r requirements-py312.lock
uv pip check --python $python
& $python --version
```

**3. Test and prepare the data.** Run each command in order and stop if one
fails. The pipeline reads the original CSV and refreshes generated data and
reports. The audit expects the full export named above.

```powershell
& $python -m pytest -q
& $python .\run_pipeline.py --input .\data\raw\Canada_Job_Postings_2024_2026.csv --chunksize 50000
& $python -m src.features.prepare_demand
& $python -m scripts.verify_export
```

The audit should confirm 2,549,649 cleaned postings, 25,560 daily panel rows
and 24,840 forecasting examples. Continue with the **Windows PowerShell** blocks
below. If the prepared data is already current, repeat step 1 in a new window
and resume at the desired forecasting stage.

## Forecast daily vacancies

[View the latest comparison and error analysis](reports/ensemble/FORECAST_COMPARISON.md).
The combined forecast reduced the average miss to **79.95 vacancies** on the
July–November replay. Its RMSE of **542.20** was effectively tied with the
original LSTM's 542.18. Three dates accounted for 93.8% of its squared error.

[Read the forecasting report](reports/forecasting/FORECAST_REPORT.md) or
[compare the test results by segment](reports/forecasting/test_metrics.csv).

The revised Random Forest reduced mean absolute error from 89.25 to **82.36
vacancies per segment-day** on the July–November 2026 replay. The strongest
simple forecast had an error of 92.31. All dates were retained. Large hiring
spikes still dominate squared error. This period had been examined in the
initial analysis, so future data will be needed for a fresh test.

The target is the number of vacancies advertised on the next day for one
province, territory or occupational group. The four benchmarks use yesterday,
last week, the preceding seven-day mean or the median of the last four matching
weekdays. All methods receive the same 30-day history and target dates.

For an older environment, rerun the base dependency installation command for
your OS. After preparing the data, run the blocks for your OS in order, starting
with the baselines and Random Forest.

**Linux**

```bash
bash scripts/local.sh python -m src.forecasting.train
bash scripts/local.sh python -m src.forecasting.evaluate
bash scripts/local.sh python -m src.forecasting.predict
bash scripts/local.sh python -m src.forecasting.report
```

**Windows PowerShell**

```powershell
& $python -m src.forecasting.train
& $python -m src.forecasting.evaluate
& $python -m src.forecasting.predict
& $python -m src.forecasting.report
```

1. Training checks every training and validation window against the source panel.
   It compares the original forest with two alternatives across three expanding
   training periods. All three use identical tree settings. The [validation
   scores](reports/forecasting/rolling_validation.csv) cover March 2025 through
   June 2026. The selected forest is then refitted through June 2026.
   To reproduce the earlier 19-configuration search as well, append
   `--repeat-initial-search` to the training command.
   The fitted one-hot encoder and estimator are bundled in
   `models/random_forest/model.joblib`. Only load trusted local artifacts.
   [Metadata](models/random_forest/metadata.json) includes the version, settings,
   cutoff and checksum. The binary stays local.
2. Evaluation checks test windows and scores the frozen model. Actual counts
   through yesterday are available for each prediction. The forest weights stay
   fixed from July through November. Keep those dates out of future tuning.
3. Prediction uses the latest 30 observed days in each series. The
   [next-day file](reports/forecasting/next_day.csv) is dated relative to the end
   of this export. It is a historical estimate without a verified outcome.
4. Reporting regenerates the Markdown comparison and charts from saved results.

The forest uses one-hot segment identifiers, 30 daily lags, 7- and 14-day means
and standard deviations, change between the last two weeks, four-week weekday
statistics, weekday, month, day of month and days until month end. These are
recomputed from the date and history at prediction time. No same-day posting
counts, salary statistics or full-export shares enter the model. The selected
version also uses annual seasonality and holiday flags. It scales the history
and training target by the median of the last four weekly averages, floored
at one, and converts predictions back to vacancies before scoring.

### LSTM forecasts

The [LSTM report](reports/lstm/LSTM_REPORT.md) compares the same 3,672
next-day forecasts. Mean absolute error was **81.93 vacancies** for LSTM and
**82.36** for Random Forest. The difference is too small to establish a
reliable lead. Both models struggled with large, infrequent hiring batches.

For a fresh clone with the trained files, skip to [Run the published models](#run-the-published-models).
For retraining, run the Random Forest steps above first to generate the validation and test
forecasts used for comparison. Install the optional CPU packages separately
so the PyTorch index is only used for the additional dependencies. The base
lock file supplies version constraints for this step.

**Linux**

```bash
bash scripts/local.sh uv pip install --python .venv/bin/python --only-binary :all: --index https://download.pytorch.org/whl/cpu -r requirements-lstm-py312.lock -c requirements-py312.lock
bash scripts/local.sh uv pip check
bash scripts/local.sh python -m pytest -q
bash scripts/local.sh python -m src.forecasting.lstm.train
bash scripts/local.sh python -m src.forecasting.lstm.evaluate
bash scripts/local.sh python -m src.forecasting.lstm.predict
bash scripts/local.sh python -m src.forecasting.lstm.report
bash scripts/local.sh python -m src.forecasting.lstm.explain
```

**Windows PowerShell**

```powershell
uv pip install --python $python --only-binary ':all:' --index https://download.pytorch.org/whl/cpu -r requirements-lstm-py312.lock -c requirements-py312.lock
uv pip check --python $python
& $python -m pytest -q
& $python -m src.forecasting.lstm.train
& $python -m src.forecasting.lstm.evaluate
& $python -m src.forecasting.lstm.predict
& $python -m src.forecasting.lstm.report
& $python -m src.forecasting.lstm.explain
```

Training selects the network and epoch count using three chronological
validation periods, then refits through June 30, 2026. Each 30-day input starts
with empty memory. The frozen model predicts one day at a time using observed
history through yesterday. The [December 1 forecasts](reports/lstm/next_day.csv)
have no observed outcomes in this export.

Open `reports/lstm/forecast_explorer.html` locally to step through 30 days
of memory updates for any of the 24 series on seven selected dates. The
explorer and the model weights in `models/lstm/vacancies.pt` stay local.

### Run the published models

The default FastAPI forecast comes from the validation-selected ensemble.
The three trained components and their weights are included in Git.

| File | Weight in the final forecast |
|---|---:|
| [Improved Random Forest](models/random_forest/rf_plus.joblib) | 50% |
| [Improved LSTM, seed 42](models/lstm/lstm_plus_42.pt) | 25% |
| [Improved LSTM, seed 43](models/lstm/lstm_plus_43.pt) | 25% |

Use a trusted checkout. The [ensemble metadata](models/ensemble/metadata.json)
records the architecture, versions and checksums. The ensemble averages the
predictions in code and needs no fourth binary. The original comparison
checkpoints stay local.

To run the saved models, start in the repository root with `uv` available.
Skip the raw CSV, pipeline and training steps. If you only need the API, use
the [backend quick start](backend/README.md#start-locally) and skip PyTorch.

**Linux** — run the first two commands only when creating a new environment.

```bash
bash scripts/local.sh uv python install 3.12.16 --no-bin
bash scripts/local.sh uv venv --python 3.12.16 --managed-python .venv
bash scripts/local.sh uv pip install --python .venv/bin/python --only-binary :all: -r requirements-py312.lock
bash scripts/local.sh uv pip install --python .venv/bin/python --only-binary :all: --index https://download.pytorch.org/whl/cpu -r requirements-lstm-py312.lock -c requirements-py312.lock
bash scripts/local.sh uv pip check
bash scripts/local.sh python -m src.forecasting.ensemble.predict --selected-only
bash scripts/local.sh python -m pytest -q tests/test_ensemble.py -k published
```

**Windows PowerShell** — complete steps 1 and 2 of [Windows setup](#reproduce-on-windows)
once. Repeat step 1 in each new PowerShell window before running these commands.

```powershell
uv pip install --python $python --only-binary ':all:' --index https://download.pytorch.org/whl/cpu -r requirements-lstm-py312.lock -c requirements-py312.lock
uv pip check --python $python
& $python -m src.forecasting.ensemble.predict --selected-only
& $python -m pytest -q tests/test_ensemble.py -k published
```

Expect 24 rows for December 1, 2026 and two passing tests. The tests compare
the updated forest, the LSTM pair and their average against the API's 3,672
historical rows and 24 next-day estimates. The combined forecast is the
`selected` column.

Keep `--selected-only` on a fresh clone. It verifies the three files and leaves
the [five-model report](reports/ensemble/next_day.csv) unchanged. Running without
that flag also requires the original comparison checkpoints (`model.joblib` and
`vacancies.pt`) and the full demand panel from the training workflow.

### Combined forecasts using posting history

Run the following after the original Random Forest and LSTM steps. These
commands replace local copies of the updated model files and reports. They
preserve the original comparison checkpoints and scores. Both updated models
require the number of ads and vacancies through yesterday for all 24 markets.
The national posting counts come from the occupation view to avoid counting
openings twice. Only the 30 days preceding the forecast are used.

**Linux**

```bash
bash scripts/local.sh python -m src.forecasting.ensemble.reference
bash scripts/local.sh python -m src.forecasting.ensemble.validation
bash scripts/local.sh python -m src.forecasting.ensemble.train
bash scripts/local.sh python -m src.forecasting.ensemble.evaluate
bash scripts/local.sh python -m src.forecasting.ensemble.predict
bash scripts/local.sh python -m src.forecasting.ensemble.report
```

**Windows PowerShell**

```powershell
& $python -m src.forecasting.ensemble.reference
& $python -m src.forecasting.ensemble.validation
& $python -m src.forecasting.ensemble.train
& $python -m src.forecasting.ensemble.evaluate
& $python -m src.forecasting.ensemble.predict
& $python -m src.forecasting.ensemble.report
```

The first two commands rebuild all three validation periods. Training selects
the lowest pooled RMSE subject to consistency and MAE checks. The selected
forecast averages the updated forest and the mean of two updated LSTM fits.
It gives each model family equal weight. Evaluation checks the frozen models
against the original forecasts and replays the first and last days with all
later observations withheld. The `selected` column in the [next-day file](reports/ensemble/next_day.csv)
contains the combined prediction. Actual values for that date are unavailable.

## Streamlit dashboard

Explore the preprocessing, analysis, models and forecasts in a browser, run the
pipeline on an uploaded export and try the API. See the
[dashboard guide](dashboard/README.md) for setup. It uses its own virtual
environment.

## FastAPI backend

Follow the [backend guide](backend/README.md) for Linux and Windows commands,
the bundled data files and Android Studio connection settings.
With dependencies and the aggregate data in place, start the server from the
repository root.

**Linux**

```bash
bash scripts/local.sh python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

**Windows PowerShell** after [session setup](#reproduce-on-windows)

```powershell
& $python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

Check [readiness](http://127.0.0.1:8000/ready), open [Swagger UI](http://127.0.0.1:8000/docs)
or inspect the [OpenAPI contract](backend/openapi.json). All forecast dates are
relative to the data cutoff. The API serves saved predictions without training
models or reading individual job postings.

## Source layout

| Directory | Purpose |
|---|---|
| `src/data/` and `src/quality/` | Load the export, standardize headers and profile raw values |
| `src/cleaning/` | Remove duplicates across batches and normalize fields |
| `src/features/` | Compute population statistics, engineer posting features in batches and prepare daily histories |
| `src/forecasting/` | Select, fit, score and compare one-day-ahead vacancy forecasts |
| `src/eda/` | Generate figures, tables and the report |
| `backend/` | Serve the versioned analytics and forecast API, its contract and backend tests |
| `dashboard/` | Streamlit pages over the reports, models, pipeline and API |
| `frontend/` | Android app in Kotlin and Jetpack Compose, with its own tests |
| `tests/` | Check cleaning, batch consistency, timeline boundaries and future-data isolation |
