# JobPulse dashboard

An interactive Streamlit dashboard over everything the project builds: data
quality, cleaning, feature engineering, exploratory analysis, model results,
forecasts and the API. It reads the files already in the repository, so a fresh
clone works without the raw export or any training.

## Start it

Use Python 3.12 on 64-bit Linux or Windows. The dashboard has its own virtual
environment because Streamlit needs an older `pyarrow` than the root lock file
pins. Run these from the repository root.

**Linux**

```bash
uv venv --python 3.12 --seed .jobpulse/dashboard-venv
.jobpulse/dashboard-venv/bin/python -m pip install -r dashboard/requirements.txt
.jobpulse/dashboard-venv/bin/python -m streamlit run dashboard/app.py
```

**Windows PowerShell**

```powershell
uv venv --python 3.12 --seed .jobpulse\dashboard-venv
.jobpulse\dashboard-venv\Scripts\python.exe -m pip install -r dashboard\requirements.txt
.jobpulse\dashboard-venv\Scripts\python.exe -m streamlit run dashboard\app.py
```

Then open <http://localhost:8501>.

## Pages

| Page | What it shows or does |
|---|---|
| Overview | Headline totals, the project flow and vacancies per day |
| Data quality | Missing and distinct values for every raw column |
| Cleaning | Rows removed, monthly audit, and a form that cleans one posting you type in |
| Feature engineering | Added features, date splits and any 30-day model input window |
| Job market | Provinces, cities, occupations, contracts, schedules and timing |
| Salaries | Pay by province, occupation, education and experience |
| Relationships | Numeric and categorical associations |
| Demand explorer | Daily postings or vacancies for the markets and dates you pick |
| Model development | Baselines, Random Forest, LSTM, model selection and published files |
| Test performance | Scores by model, month and market, and actual against predicted |
| Next-day forecasts | The saved forecasts the API serves |
| Run the models | Live forecasts from the published files, checked against the saved ones |
| Run the pipeline | Upload an export and get cleaned rows, features, demand, charts and a report |
| API explorer | Call any endpoint and copy the Retrofit base URL for Android |
| Reports and figures | Written reports, saved figures and result files |

Most tables can be downloaded as CSV.

## Things to know

- **Dates follow the data.** The saved export ends on November 30, 2026, so the
  next-day forecasts are for December 1, 2026.
- **Run the pipeline** works on a file you upload, inside a temporary folder. It
  does not change `data/` or `reports/`. The full multi-year export needs a lot
  of memory there, so use `run_pipeline.py` for it.
- **The sample on that page is random, made-up data.** It only shows that each
  stage runs.
- **Run the models** needs the same PyTorch, scikit-learn and holidays versions
  the models were saved with. `requirements.txt` pins them. Other pages still
  work if they cannot load.
- Only load model files from a trusted checkout.

## Tests

```bash
.jobpulse/dashboard-venv/bin/python -m pytest -q dashboard/tests
```

The tests open every page, compare headline numbers with the saved reports,
clean a typed posting, run the pipeline on the made-up sample and check the live
forecasts against the saved ones.
