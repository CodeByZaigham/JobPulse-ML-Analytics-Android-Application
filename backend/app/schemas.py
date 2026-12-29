"""JSON contract. All calendar fields are ISO dates without times or time zones."""
import re
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, NonNegativeInt, PositiveInt

Kind = Literal["province", "occupation"]
Interval = Literal["daily", "weekly", "monthly"]
Dimension = Literal["provinces", "occupations", "education", "experience"]
ModelId = Literal["random_forest", "lstm", "rf_plus", "lstm_plus", "ensemble"]
Amount = Annotated[float, Field(ge=0, allow_inf_nan=False)]
Identifier = Annotated[str, Field(min_length=1, max_length=20, pattern=r"^[A-Za-z0-9_]+$")]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, frozen=True)


def _iso(value):
    if isinstance(value, str) and not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Use YYYY-MM-DD")
    return value


DateInput = Annotated[date, BeforeValidator(_iso)]


class DateRange(Schema):
    start_date: DateInput | None = Field(None, description="First date, inclusive (YYYY-MM-DD)")
    end_date: DateInput | None = Field(None, description="Last date, inclusive (YYYY-MM-DD)")


class TrendQuery(DateRange):
    interval: Interval = "monthly"


class RankQuery(Schema):
    limit: int = Field(5, ge=1, le=13)


class ForecastQuery(Schema):
    model: ModelId = "ensemble"


class MarketQuery(Schema):
    segment_type: Kind
    segment_id: Identifier


class HistoryQuery(MarketQuery, ForecastQuery, DateRange):
    pass


class ScoreQuery(ForecastQuery):
    segment_type: Kind | None = None
    segment_id: Identifier | None = None


class ErrorDetail(Schema):
    code: str
    message: str
    fields: list[str]


class ErrorResponse(Schema):
    error: ErrorDetail


class Status(Schema):
    status: Literal["ok", "ready"]


class Market(Schema):
    segment_type: Kind
    segment_id: Identifier
    name: str


class Coverage(Schema):
    data_from: date
    data_through: date


class Metadata(Coverage):
    source: str
    forecast_date: date
    forecast_horizon_days: Literal[1]
    test_from: date
    test_through: date
    training_through: date
    default_model: ModelId
    snapshot_id: str


class Counts(Schema):
    postings: NonNegativeInt
    vacancies: NonNegativeInt


class Dashboard(Coverage, Counts):
    raw_rows: PositiveInt
    days: PositiveInt
    province_count: PositiveInt
    occupation_count: PositiveInt
    postings_without_province: NonNegativeInt


class Ranking(Counts):
    market: Market


class Rankings(Coverage):
    items: list[Ranking]


class Period(Counts):
    start_date: date
    end_date: date


class Trend(Schema):
    market: Market
    interval: Interval
    start_date: date
    end_date: date
    points: list[Period]


class Salary(Schema):
    segment_id: Identifier | None
    name: str
    postings_with_salary: PositiveInt
    p25: Amount
    median: Amount
    p75: Amount


class Salaries(Coverage):
    dimension: Dimension
    currency: Literal["CAD"]
    basis: Literal["annual_full_time_equivalent"]
    items: list[Salary]


class Model(Schema):
    id: ModelId
    name: str
    is_default: bool


class Estimate(Schema):
    model: ModelId
    predicted_vacancies: Amount


class ForecastInfo(Schema):
    market: Market
    data_through: date
    forecast_date: date
    forecast_horizon_days: Literal[1]
    actual_vacancies: NonNegativeInt | None


class Forecast(ForecastInfo, Estimate):
    pass


class Comparison(ForecastInfo):
    estimates: list[Estimate]


class Observation(Schema):
    forecast_date: date
    actual_vacancies: NonNegativeInt
    predicted_vacancies: Amount


class History(Schema):
    market: Market
    model: ModelId
    start_date: date
    end_date: date
    points: list[Observation]


class Metrics(Schema):
    model: ModelId
    n: PositiveInt
    mae: Amount
    rmse: Amount
    wape_pct: Amount | None
    r2: float | None
    bias: float


class ModelScore(Schema):
    segment_type: Kind | None
    segment_id: Identifier | None
    test_from: date
    test_through: date
    metrics: Metrics


class ModelComparison(Schema):
    test_from: date
    test_through: date
    metrics: list[Metrics]
