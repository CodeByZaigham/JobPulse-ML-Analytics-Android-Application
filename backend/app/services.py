"""Small bounded lookups and analytics over the validated in-memory snapshot."""
from datetime import date, timedelta

from . import schemas as s
from .repository import MARKETS, Key, Snapshot


class Problem(Exception):
    def __init__(self, status: int, code: str, message: str, *fields: str):
        super().__init__(message)
        self.status = status
        self.detail = s.ErrorDetail(code=code, message=message, fields=list(fields))


def market_key(kind: s.Kind, code: str) -> Key:
    key = kind, code.upper() if kind == "province" else code.lower()
    if key not in MARKETS:
        raise Problem(404, "unknown_market", "Choose an ID from the market list.", "segment_id")
    return key


def date_bounds(query: s.DateRange, first: date, last: date) -> tuple[date, date]:
    start, end = query.start_date or first, query.end_date or last
    if not first <= start <= end <= last:
        raise Problem(422, "invalid_range", f"Use ordered dates from {first} through {last}.",
                      "start_date", "end_date")
    return start, end


def trend(data: Snapshot, key: Key, query: s.TrendQuery) -> s.Trend:
    first = data.metadata.data_from
    start, end = date_bounds(query, first, data.metadata.data_through)
    if (end - start).days >= 1096:
        raise Problem(422, "range_too_long", "Request at most 1,096 days.", "start_date", "end_date")
    points = []
    day = start
    while day <= end:
        if query.interval == "weekly":
            stop = day + timedelta(days=6 - day.weekday())
        elif query.interval == "monthly":
            following = (day.replace(day=28) + timedelta(days=4)).replace(day=1)
            stop = following - timedelta(days=1)
        else:
            stop = day
        stop = min(stop, end)
        rows = data.demand[key][(day - first).days:(stop - first).days + 1]
        points.append(s.Period(start_date=day, end_date=stop,
                               postings=sum(r[0] for r in rows), vacancies=sum(r[1] for r in rows)))
        day = stop + timedelta(days=1)
    return s.Trend(market=MARKETS[key], interval=query.interval,
                   start_date=start, end_date=end, points=points)


def forecast_info(data: Snapshot, key: Key) -> dict:
    return dict(market=MARKETS[key], data_through=data.metadata.data_through,
                forecast_date=data.metadata.forecast_date, forecast_horizon_days=1,
                actual_vacancies=None)


def history(data: Snapshot, query: s.HistoryQuery) -> s.History:
    key = market_key(query.segment_type, query.segment_id)
    first = data.metadata.test_from
    start, end = date_bounds(query, first, data.metadata.test_through)
    points = data.history[key][query.model][(start - first).days:(end - first).days + 1]
    return s.History(market=MARKETS[key], model=query.model, start_date=start,
                     end_date=end, points=list(points))


def model_score(data: Snapshot, query: s.ScoreQuery) -> s.ModelScore:
    kind, code = query.segment_type, query.segment_id
    if code is not None:
        if kind is None:
            raise Problem(422, "missing_segment_type", "Supply segment_type with segment_id.",
                          "segment_type")
        kind, code = market_key(kind, code)
    return s.ModelScore(segment_type=kind, segment_id=code, test_from=data.metadata.test_from,
                        test_through=data.metadata.test_through,
                        metrics=data.metrics[kind, code, query.model])
