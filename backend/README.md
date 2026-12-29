# JobPulse API v1

The service exposes historical Canada Job Bank aggregates and saved one-day
vacancy predictions. It runs on the development computer. The Android client
only needs HTTP and JSON. The [OpenAPI 3.1 contract](openapi.json) can be read
offline without access to the dataset.

## Start locally

Run all commands from the **repository root**. Use the project's Python 3.12
environment. See [Linux setup](../README.md#reproduce-on-linux) or
[Windows PowerShell setup](../README.md#reproduce-on-windows) for creating it.
On Windows repeat the session setup in each new PowerShell window to define
`$python` and set the project-local cache and temporary paths.

### Data prerequisites

The original export and model binaries are unnecessary for serving predictions.
Two generated aggregate files are **ignored by Git** and must be available on
the machine running the server.

| Path under the repository root | Purpose |
|---|---|
| `data/processed/demand_daily.parquet` | Daily postings and vacancies in all markets |
| `data/processed/forecasts/ensemble/test.parquet` | Historical test predictions and observed counts |

Use the two files from the same authorized project run as the tracked reports.
To regenerate them, follow the [pipeline and forecast instructions](../README.md#forecast-daily-vacancies)
in order, including the LSTM and ensemble steps. An Android developer connecting
to an existing server can skip local data preparation entirely.

The service also reads the cleaning summary, national daily counts, four
salary tables, ensemble metadata, next-day estimates and test metrics from
`reports/` and `models/ensemble/metadata.json`. It never opens the raw CSV,
the posting-level Parquet files or the trained binaries. A fresh clone without
the two local aggregates can still serve its schema and run the small test suite.

### Linux

```bash
bash scripts/local.sh uv pip install --python .venv/bin/python --only-binary :all: -r requirements-py312.lock -r backend/requirements-py312.lock
bash scripts/local.sh uv pip check
bash scripts/local.sh python -m pytest -q backend/tests
bash scripts/local.sh python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

### Windows PowerShell

```powershell
uv pip install --python $python --only-binary ':all:' -r requirements-py312.lock -r backend/requirements-py312.lock
uv pip check --python $python
& $python -m pytest -q backend/tests
& $python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers --no-access-log
```

### Verify the server

1. Check [health](http://127.0.0.1:8000/health) and [readiness](http://127.0.0.1:8000/ready).
   Wait for HTTP 200 and `{"status":"ready"}` before loading the dashboard.
2. Visit [Swagger UI](http://127.0.0.1:8000/docs) to try requests, or use
   [the live schema](http://127.0.0.1:8000/openapi.json). Swagger UI needs
   access to its CDN assets. JSON endpoints work offline.
3. Open [Ontario's forecast](http://127.0.0.1:8000/api/v1/forecasts/province/ON)
   and compare it to [the saved estimates](../reports/ensemble/next_day.csv).
4. Keep the terminal open during development. Stop Uvicorn with Ctrl+C.
   Restart after refreshing the data. Each process reads one snapshot at startup.

If readiness returns 503, inspect the server log, verify both files and the
matching reports, then restart. Startup rejects incomplete calendars, duplicate
keys, negative predictions, inconsistent selection, mismatched actuals or scores
and invalid salary summaries. A failed check leaves health and API documentation
available. Requests for data return 503 until a successful restart.

## Android Studio handoff

Use a trailing slash in the Retrofit base URL. The paths in the table below
are relative to that base URL. Keep the paths free of a leading slash so the
`api/v1/` prefix is preserved.

| Client | Base URL |
|---|---|
| Development computer | `http://127.0.0.1:8000/api/v1/` |
| Android Studio emulator on the same computer | `http://10.0.2.2:8000/api/v1/` |
| USB-connected device after port reversal | `http://127.0.0.1:8000/api/v1/` |

The [emulator host alias](https://developer.android.com/studio/run/emulator-networking-address)
reaches the computer's loopback interface. For a phone with USB debugging
authorized, run `adb reverse tcp:8000 tcp:8000` on the development computer.
Remove that mapping with `adb reverse --remove tcp:8000` when finished.
See [Android device port forwarding](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server).
For these checks use `/ready` at the host root, outside `api/v1/`.

The future client needs the [INTERNET permission](https://developer.android.com/develop/connectivity/network-ops/connecting).
Scope any [local HTTP allowance](https://developer.android.com/privacy-and-security/security-config)
to the debug build and the development host. Use HTTPS for deployed clients.
This server is designed for local use with a single worker. It has no user
accounts, write endpoints or public network protection. Keep the loopback
binding. Native HTTP clients require no browser CORS configuration.

### Client contract

- Start with `metadata`, `provinces`, `occupations` and `models`. Use returned IDs
  for requests and names for labels. Province codes include territories. Occupation
  IDs are NOC 2021 broad groups `"0"` through `"9"` and `"unclassified"`.
- Use Kotlin `String` for IDs and ISO dates, `Long` for counts and `Double` for
  predictions, salaries and scores. Preserve decimal precision until display.
  Map JSON snake_case names explicitly or configure the serializer accordingly.
- Keep `actual_vacancies` nullable for next-day forecasts. A null value is an
  unknown outcome. Zero is an observed count. In salary groups for education
  and experience, `segment_id` is null. Metrics can have null `r2` or `wape_pct`
  when the denominator is zero. Pooled scores have nullable market filters.
- Display dates as calendar dates without time zone conversion. The saved
  forecast follows `data_through` by one day. Show the provided date even when
  the device clock is later. Forecasts cover a single province or occupation.
  Combined province-by-occupation and multi-day forecasts are unsupported.
- Successful data responses carry `X-JobPulse-Snapshot`. Compare it with
  `metadata.snapshot_id` before mixing cached responses from different runs.
- Keep the base URL configurable per build. Handle timeouts, missing network,
  loading and empty states separately from actual counts. Limit retries to
  transient failures and use a delay. Avoid retrying invalid requests.

## Endpoint reference

All endpoints use GET. System paths are `/health` and `/ready`. The following
paths use the versioned base URL. Parameters in braces are path values.

| Path | Query parameters | Response |
|---|---|---|
| `metadata` | None | Observation, training, test and forecast dates, snapshot ID |
| `provinces` | None | Array of 13 province or territory IDs and names |
| `occupations` | None | Array of 11 broad group IDs and names |
| `dashboard` | None | National counts, coverage and missing-province count |
| `dashboard/top-provinces` | `limit` | Rankings by vacancies |
| `dashboard/top-occupations` | `limit` | Rankings by vacancies |
| `demand/{segment_type}/{segment_id}` | `start_date`, `end_date`, `interval` | Chronological points with postings and vacancies |
| `salaries/{dimension}` | None | CAD annual full-time equivalent quartiles and sample sizes |
| `forecasts/{segment_type}/{segment_id}` | `model` | Next-day forecast |
| `forecasts/compare` | Required `segment_type`, `segment_id` | All five estimates for the same market |
| `forecasts/history` | Required `segment_type`, `segment_id`. Optional `model`, `start_date`, `end_date` | Test predictions and actual counts |
| `models` | None | Array of supported model IDs, names and default flag |
| `models/metrics` | `model`, `segment_type`, `segment_id` | Test scores for all markets, one view or a single series |
| `models/comparison` | None | Pooled test scores for each model |

### Filters and units

- `segment_type` accepts `province` or `occupation`. For model metrics a
  `segment_id` requires its type. A province example is `province/ON`.
- `limit` defaults to 5, accepts 1–13 and returns at most the available groups.
- `interval` accepts `daily`, `weekly` (Monday through Sunday) or `monthly`
  (default). Dates are inclusive `YYYY-MM-DD`. Omitted bounds use the available
  dates. First and last buckets are clipped to the requested range. Demand
  requests cover up to 1,096 days. History uses only test dates.
- `dimension` accepts `provinces`, `occupations`, `education` or `experience`.
  The salary tables include groups with at least ten known annualized salaries.
  Quartiles are rounded to whole CAD. A missing group has no published result.
- `model` defaults to `ensemble`, the selected average of `rf_plus` and
  `lstm_plus`. `random_forest` and `lstm` identify the original models.
- Postings count ads. Vacancies count openings. National totals use the
  occupation view including unclassified ads. The province view excludes
  missing provinces. Never add these views together.
- MAE and RMSE are vacancy counts. Bias means prediction minus observation.
  WAPE is already a percentage. R² can be negative. The scores refer to
  historical forecasts with observed data through the previous day.

### Example responses

[GET forecasts/province/ON](http://127.0.0.1:8000/api/v1/forecasts/province/ON)
returns the saved ensemble estimate for this export.

```json
{
  "model": "ensemble",
  "predicted_vacancies": 1127.141583,
  "market": {"segment_type": "province", "segment_id": "ON", "name": "Ontario"},
  "data_through": "2026-11-30",
  "forecast_date": "2026-12-01",
  "forecast_horizon_days": 1,
  "actual_vacancies": null
}
```

Try [weekly demand in Québec](http://127.0.0.1:8000/api/v1/demand/province/QC?interval=weekly&start_date=2026-09-01&end_date=2026-09-30)
or [compare forecasts for health occupations](http://127.0.0.1:8000/api/v1/forecasts/compare?segment_type=occupation&segment_id=3).

A request for an unknown province such as `forecasts/province/XX` returns 404.

```json
{
  "error": {
    "code": "unknown_market",
    "message": "Choose an ID from the market list.",
    "fields": ["segment_id"]
  }
}
```

Parse the error body separately from the success type. Use the HTTP status
and stable `error.code` for branching. The API returns 404 for unknown resources,
405 for unsupported methods, 422 for invalid filters and date ranges, 503 for
unavailable data and 500 for unexpected errors. Debug information stays in the
server logs.

## Maintaining the contract

After changing an endpoint, regenerate [openapi.json](openapi.json) from the
repository root and rerun the backend tests.

```bash
bash scripts/local.sh python -m backend.export_openapi
bash scripts/local.sh python -m pytest -q backend/tests
```

```powershell
& $python -m backend.export_openapi
& $python -m pytest -q backend/tests
```

The tests use an isolated synthetic export and compare the live schema against
the exported contract. The integration test checks the real 24 markets and five
models when the two local Parquet files are present. It skips on a fresh clone
without them.
