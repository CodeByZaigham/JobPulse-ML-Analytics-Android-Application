"""Stable v1 endpoints for Android. Request handlers perform no disk or network I/O."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response

from . import schemas as s
from . import services
from .repository import MARKETS, MODELS, MODEL_NAMES, Snapshot
from .services import Problem, market_key

ERRORS = {
    404: {"model": s.ErrorResponse, "description": "Unknown market or resource"},
    422: {"model": s.ErrorResponse, "description": "Invalid parameter or unsupported filter"},
    500: {"model": s.ErrorResponse, "description": "Internal service error"},
    503: {"model": s.ErrorResponse, "description": "Snapshot unavailable"},
}


async def reject_repeated_filters(request: Request):
    params = request.query_params
    if len(params.multi_items()) != len(params):
        raise Problem(422, "duplicate_parameter", "Send each query parameter once.")


async def snapshot(request: Request, response: Response) -> Snapshot:
    data = getattr(request.app.state, "snapshot", None)
    if data is None:
        raise Problem(503, "data_unavailable", "The JobPulse data is not ready.")
    response.headers["X-JobPulse-Snapshot"] = data.metadata.snapshot_id
    return data


Data = Annotated[Snapshot, Depends(snapshot)]
NoFilters = Annotated[s.Schema, Query()]
router = APIRouter(prefix="/api/v1", dependencies=[Depends(reject_repeated_filters)], responses=ERRORS)


@router.get("/metadata", tags=["Catalog"])
async def metadata(data: Data, filters: NoFilters) -> s.Metadata:
    """Discover the observation, forecast and historical test dates before requesting charts."""
    return data.metadata


@router.get("/provinces", tags=["Catalog"])
async def provinces(data: Data, filters: NoFilters) -> list[s.Market]:
    """Canadian provinces and territories with stable two-letter IDs."""
    return [market for market in MARKETS.values() if market.segment_type == "province"]


@router.get("/occupations", tags=["Catalog"])
async def occupations(data: Data, filters: NoFilters) -> list[s.Market]:
    """NOC 2021 broad groups. Keep the IDs as strings, including 0 and unclassified."""
    return [market for market in MARKETS.values() if market.segment_type == "occupation"]


@router.get("/dashboard", tags=["Dashboard"])
async def dashboard(data: Data, filters: NoFilters) -> s.Dashboard:
    """Full export totals. Each opening contributes once to national demand."""
    return data.dashboard


def ranking(data: Snapshot, kind: s.Kind, limit: int) -> s.Rankings:
    return s.Rankings(data_from=data.metadata.data_from, data_through=data.metadata.data_through,
                      items=data.rankings[kind][:limit])


@router.get("/dashboard/top-provinces", tags=["Dashboard"])
async def top_provinces(data: Data, filters: Annotated[s.RankQuery, Query()]) -> s.Rankings:
    """Rank provinces and territories by total advertised vacancies."""
    return ranking(data, "province", filters.limit)


@router.get("/dashboard/top-occupations", tags=["Dashboard"])
async def top_occupations(data: Data, filters: Annotated[s.RankQuery, Query()]) -> s.Rankings:
    """Rank broad occupation groups by total advertised vacancies."""
    return ranking(data, "occupation", filters.limit)


@router.get("/demand/{segment_type}/{segment_id}", tags=["Analytics"])
async def demand(data: Data, segment_type: s.Kind, segment_id: s.Identifier,
                 filters: Annotated[s.TrendQuery, Query()]) -> s.Trend:
    """Inclusive totals per day, Monday–Sunday week or calendar month. Edge periods are clipped."""
    return services.trend(data, market_key(segment_type, segment_id), filters)


@router.get("/salaries/{dimension}", tags=["Analytics"])
async def salaries(data: Data, dimension: s.Dimension, filters: NoFilters) -> s.Salaries:
    """Full-time equivalent CAD quartiles. Includes groups with at least ten known salaries."""
    return data.salaries[dimension]


@router.get("/forecasts/compare", tags=["Forecasts"])
async def compare_forecasts(data: Data, filters: Annotated[s.MarketQuery, Query()]) -> s.Comparison:
    """Compare all five estimates for one market on the day after the export."""
    key = market_key(filters.segment_type, filters.segment_id)
    return s.Comparison(**services.forecast_info(data, key), estimates=[
        s.Estimate(model=name, predicted_vacancies=data.forecasts[key][name]) for name in MODEL_NAMES
    ])


@router.get("/forecasts/history", tags=["Forecasts"])
async def forecast_history(data: Data, filters: Annotated[s.HistoryQuery, Query()]) -> s.History:
    """Frozen one-day test predictions and observed counts in chronological order."""
    return services.history(data, filters)


@router.get("/forecasts/{segment_type}/{segment_id}", tags=["Forecasts"])
async def forecast(data: Data, segment_type: s.Kind, segment_id: s.Identifier,
                   filters: Annotated[s.ForecastQuery, Query()]) -> s.Forecast:
    """Read a saved next-day forecast. The date follows the data cutoff, not the device clock."""
    key = market_key(segment_type, segment_id)
    return s.Forecast(**services.forecast_info(data, key), model=filters.model,
                      predicted_vacancies=data.forecasts[key][filters.model])


@router.get("/models", tags=["Models"])
async def models(data: Data, filters: NoFilters) -> list[s.Model]:
    """Supported model identifiers and display names."""
    return MODELS


@router.get("/models/metrics", tags=["Models"])
async def model_metrics(data: Data, filters: Annotated[s.ScoreQuery, Query()]) -> s.ModelScore:
    """Test scores for one model across all forecasts, one market type or a single market."""
    return services.model_score(data, filters)


@router.get("/models/comparison", tags=["Models"])
async def compare_models(data: Data, filters: NoFilters) -> s.ModelComparison:
    """Compare all models over the same test dates. Bias is prediction minus actual."""
    return s.ModelComparison(test_from=data.metadata.test_from, test_through=data.metadata.test_through,
                             metrics=[data.metrics[None, None, name] for name in MODEL_NAMES])
