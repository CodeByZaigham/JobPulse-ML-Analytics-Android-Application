"""Exercise the actual ASGI routes with a tiny export and the bundled aggregate files."""
import json
from contextlib import asynccontextmanager

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi", reason="Install backend/requirements-py312.lock for the API")
httpx = pytest.importorskip("httpx")

from backend.app.main import create_app
from backend.app.repository import MARKETS, MODEL_NAMES, SALARY_GROUPS, load_snapshot
from backend.export_openapi import SCHEMA
from src.config import ROOT
from src.forecasting.metrics import scores

pytestmark = pytest.mark.anyio
V1 = "/api/v1"
PANEL = "data/processed/forecasts/ensemble/demand_counts.parquet"
TEST = "data/processed/forecasts/ensemble/test.parquet"


@pytest.fixture(scope="module")
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def client_for(root):
    app = create_app(root)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=transport, base_url="http://jobpulse.test") as client:
        yield client


def export(folder):
    """A leap day, a partial week, one missing province per day and zero demand."""
    daily, test, next_day = [], [], []
    for i, market in enumerate(MARKETS.values()):
        keys = dict(segment_type=market.segment_type, segment=market.name)
        for j, day in enumerate(pd.date_range("2024-02-25", "2024-03-05")):
            count = int(i != 0) if market.segment_type == "province" else (3 if i == 13 else 1)
            daily.append(dict(**keys, date=day, postings=count, vacancies=count * (j + 1)))
            estimates = dict(random_forest=2., lstm=3., rf_plus=4., lstm_plus=5., selected=4.5)
            if j >= 5:
                test.append(dict(**keys, date=day, vacancies=count * (j + 1), **estimates))
        next_day.append(dict(**keys, date="2024-03-06", **estimates))
    for path in [PANEL, TEST, "reports/eda/tables/a", "reports/ensemble/a",
                 "models/ensemble/a", "reports/cleaning/a"]:
        (folder / path).parent.mkdir(exist_ok=True, parents=True)
    panel, replay = pd.DataFrame(daily), pd.DataFrame(test)
    panel.sample(frac=1, random_state=4).to_parquet(folder / PANEL, index=False)
    replay.sample(frac=1, random_state=4).to_parquet(folder / TEST, index=False)
    report = folder / "reports"
    pd.DataFrame(next_day).to_csv(report / "ensemble/next_day.csv", index=False)
    scores(replay, estimates.keys()).to_csv(report / "ensemble/test_metrics.csv", index=False)
    (folder / "models/ensemble/metadata.json").write_text(json.dumps(dict(
        selected="enriched_mean", components=["rf_plus", "lstm_plus"], refit_through="2024-02-29")))
    (report / "cleaning/cleaning_summary.json").write_text('{"rows_in":150,"rows_out":130}')
    tables = report / "eda/tables"
    panel[panel.segment_type == "occupation"].groupby("date")[["postings","vacancies"]].sum().to_csv(
        tables / "daily_postings.csv")
    for key in SALARY_GROUPS.values():
        name = {"province": "Ontario", "noc_broad_name": "Health"}.get(key, "Sample")
        pd.DataFrame([{key: name, "postings": 10, "p25": 30000, "median": 45000,
                       "p75": 53000}]).to_csv(tables / f"salary_by_{key}.csv", index=False)
    return folder


@pytest.fixture(scope="module")
async def client(tmp_path_factory):
    async with client_for(export(tmp_path_factory.mktemp("api"))) as connection:
        yield connection


async def get(client, path, **params):
    response = await client.get(V1 + path, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["X-JobPulse-Snapshot"]
    return response.json()


async def test_lifespan_catalog_and_openapi(client):
    assert (await client.get("/health")).json() == {"status": "ok"}
    assert (await client.get("/ready")).json() == {"status": "ready"}
    assert "Swagger UI" in (await client.get("/docs")).text
    schema = (await client.get("/openapi.json")).json()
    assert schema == json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert len({ops["get"]["operationId"] for ops in schema["paths"].values()}) == 16
    assert all(set(ops) == {"get"} for ops in schema["paths"].values())
    meta = await get(client, "/metadata")
    assert meta["forecast_date"] == "2024-03-06"
    assert meta["data_through"] == "2024-03-05"
    assert meta["training_through"] == "2024-02-29"
    assert meta["test_from"] == "2024-03-01"
    assert meta["snapshot_id"] == (await client.get("/ready")).headers["X-JobPulse-Snapshot"]
    provinces = await get(client, "/provinces")
    assert len(provinces) == 13
    assert next(p for p in provinces if p["segment_id"] == "QC")["name"] == "Québec"
    assert {m["segment_id"] for m in await get(client, "/occupations")} == set("0123456789") | {
        "unclassified"}


async def test_dashboard_rankings_and_salaries(client):
    summary = await get(client, "/dashboard")
    assert (summary["postings"], summary["vacancies"], summary["postings_without_province"]) == (
        130, 715, 10)
    for group in ("provinces", "occupations"):
        rows = (await get(client, f"/dashboard/top-{group}", limit=3))["items"]
        assert len(rows) == 3
        assert rows == sorted(rows, key=lambda r: (-r["vacancies"], r["market"]["segment_id"]))
    for dimension, code in zip(SALARY_GROUPS, ["ON", "3", None, None], strict=True):
        info = await get(client, f"/salaries/{dimension}")
        assert info["currency"] == "CAD" and info["basis"] == "annual_full_time_equivalent"
        assert info["items"][0]["segment_id"] == code and info["items"][0]["median"] == 45000


@pytest.mark.parametrize("interval,ends", [
    ("weekly", ["2024-02-25", "2024-03-03", "2024-03-04"]),
    ("monthly", ["2024-02-29", "2024-03-04"]),
    ("daily", pd.date_range("2024-02-25", "2024-03-04").strftime("%Y-%m-%d").tolist()),
])
async def test_clipped_periods_and_calendar_boundaries(client, interval, ends):
    response = await get(client, "/demand/province/on", interval=interval, end_date="2024-03-04")
    points = response["points"]
    assert response["market"]["segment_id"] == "ON"
    assert [r["end_date"] for r in points] == ends
    assert sum(r["postings"] for r in points) == 9
    assert sum(r["vacancies"] for r in points) == 45


async def test_comparison_history_metrics_and_zero_denominators(client):
    catalog = await get(client, "/models")
    assert [m["id"] for m in catalog if m["is_default"]] == ["ensemble"]
    market = dict(segment_type="occupation", segment_id="0")
    comparison = await get(client, "/forecasts/compare", **market)
    assert len(comparison["estimates"]) == len(catalog) == 5
    for estimate in comparison["estimates"]:
        result = await get(client, "/forecasts/occupation/0", model=estimate["model"])
        assert result["actual_vacancies"] is None
        assert result["predicted_vacancies"] == estimate["predicted_vacancies"]
    history = await get(client, "/forecasts/history", **market, start_date="2024-03-03",
                        end_date="2024-03-03")
    assert history["points"] == [{"forecast_date": "2024-03-03", "actual_vacancies": 24,
                                  "predicted_vacancies": 4.5}]
    summary = await get(client, "/models/comparison")
    assert len(summary["metrics"]) == 5 and all(m["n"] == 120 for m in summary["metrics"])
    metrics = await get(client, "/models/metrics", segment_type="province")
    assert metrics["metrics"]["n"] == 65
    zero = await get(client, "/models/metrics", segment_type="province", segment_id="AB")
    assert zero["metrics"]["wape_pct"] is None and zero["metrics"]["r2"] is None


@pytest.mark.parametrize("path,status,code", [
    ("/forecasts/province/XX", 404, "unknown_market"),
    ("/forecasts/occupation/ON", 404, "unknown_market"),
    ("/forecasts/province/ON?model=other", 422, "invalid_parameters"),
    ("/forecasts/province/ON?horizon=30", 422, "invalid_parameters"),
    ("/forecasts/province/ON?occupation=6", 422, "invalid_parameters"),
    ("/forecasts/compare?segment_type=province", 422, "invalid_parameters"),
    ("/forecasts/history?segment_type=province&segment_id=ON&start_date=2024-02-29", 422, "invalid_range"),
    ("/models/metrics?segment_id=QC", 422, "missing_segment_type"),
    ("/models/metrics?model=lstm&model=ensemble", 422, "duplicate_parameter"),
    ("/dashboard?secretInput=password", 422, "invalid_parameters"),
    ("/dashboard/top-provinces?limit=2000", 422, "invalid_parameters"),
    ("/demand/province/ON?start_date=2024-02-30", 422, "invalid_parameters"),
    ("/demand/province/ON?start_date=1709164800", 422, "invalid_parameters"),
    ("/demand/province/ON?start_date=2024-03-03&end_date=2024-03-01", 422, "invalid_range"),
    ("/demand/province/ON?interval=yearly", 422, "invalid_parameters"),
    ("/missing", 404, "not_found"),
])
async def test_errors(client, path, status, code):
    response = await client.get(V1 + path)
    assert response.status_code == status
    detail = response.json()["error"]
    assert detail["code"] == code and set(detail) == {"code", "fields", "message"}
    assert "secretInput" not in response.text and "password" not in response.text


async def test_read_only(client):
    response = await client.post(V1 + "/dashboard")
    assert response.status_code == 405 and "GET" in response.headers["Allow"]
    assert response.json()["error"]["code"] == "method_not_allowed"


async def test_unavailable_and_recovery(tmp_path):
    async with client_for(tmp_path) as offline:
        assert (await offline.get("/health")).status_code == 200
        for path in ("/ready", V1 + "/dashboard", V1 + "/models"):
            response = await offline.get(path)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "data_unavailable"
            assert str(tmp_path) not in response.text
    async with client_for(export(tmp_path)) as recovered:
        assert (await recovered.get("/ready")).status_code == 200
        # Requests use the startup snapshot even when a subsequent export is incomplete.
        (tmp_path / PANEL).unlink()
        assert (await get(recovered, "/dashboard"))["days"] == 10


@pytest.mark.parametrize("issue", ["missing_market", "duplicate", "mismatched_actual",
                                   "bad_date", "negative", "wrong_average", "stale_metrics"])
def test_reject_inconsistent_exports(tmp_path, issue):
    root = export(tmp_path)
    if issue in ("missing_market", "duplicate", "mismatched_actual"):
        path = root / TEST
        df = pd.read_parquet(path)
        if issue == "missing_market":
            df = df[df.segment != "Ontario"]
        elif issue == "duplicate":
            df = pd.concat([df, df.head(1)])
        else:
            df.iloc[0, df.columns.get_loc("vacancies")] += 1
        df.to_parquet(path, index=False)
    else:
        name = "test_metrics" if issue == "stale_metrics" else "next_day"
        path = root / f"reports/ensemble/{name}.csv"
        frame = pd.read_csv(path)
        key, value = {"bad_date": ("date", "2024-03-07"), "negative": ("lstm", -1.),
                      "wrong_average": ("selected", 99.), "stale_metrics": ("rmse", 99.)}[issue]
        frame.loc[0, key] = value
        frame.to_csv(path, index=False)
    with pytest.raises(ValueError):
        load_snapshot(root)


async def test_full_export():
    assert set(pd.read_parquet(ROOT / PANEL)) == {
        "segment_type", "segment", "date", "postings", "vacancies"}
    assert set(pd.read_parquet(ROOT / TEST)) == {
        "segment_type", "segment", "date", "vacancies", "random_forest", "lstm",
        "rf_plus", "lstm_plus", "selected"}
    async with client_for(ROOT) as real:
        dashboard = await get(real, "/dashboard")
        assert dashboard["postings"] == 2549649 and dashboard["vacancies"] == 3900059
        assert dashboard["postings_without_province"] == 706
        summary = await get(real, "/models/comparison")
        assert all(r["n"] == 3672 for r in summary["metrics"])
        expected = pd.read_csv(ROOT / "reports/ensemble/next_day.csv")
        for market in MARKETS.values():
            kind, code = market.segment_type, market.segment_id
            row = expected[expected.segment == market.name].iloc[0]
            for model in MODEL_NAMES:
                point = await get(real, f"/forecasts/{kind}/{code}", model=model)
                assert point["predicted_vacancies"] == row["selected" if model == "ensemble" else model]
            history = await get(real, "/forecasts/history", segment_type=kind, segment_id=code)
            values = history["points"]
            assert len(values) == 153
            actual = np.array([x["actual_vacancies"] for x in values])
            pred = np.array([x["predicted_vacancies"] for x in values])
            score = await get(real, "/models/metrics", segment_type=kind, segment_id=code)
            assert score["metrics"]["mae"] == pytest.approx(np.mean(abs(pred - actual)))
            assert score["metrics"]["rmse"] == pytest.approx(np.sqrt(np.mean((pred - actual)**2)))
