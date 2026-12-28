"""Daily hiring demand per province and per occupation category, for forecasting.

Lags and rolling statistics only look at earlier days, so a model trained on this
table never sees the value it is asked to predict.
"""
import pandas as pd

LAGS = (1, 7, 14)
WINDOWS = (7, 14)


def _panel(frame: pd.DataFrame, segment_column: str, segment_type: str) -> pd.DataFrame:
    daily = (frame.dropna(subset=["first_posting_date", segment_column])
             .groupby([segment_column, "first_posting_date"], observed=True)
             .agg(postings=("vacancy_count", "size"),
                  vacancies=("vacancy_count", "sum"),
                  median_annual_salary=("annual_salary_mid", "median")))
    calendar = pd.date_range(frame["first_posting_date"].min(),
                             frame["first_posting_date"].max(), freq="D")
    index = pd.MultiIndex.from_product(
        [daily.index.get_level_values(0).unique(), calendar], names=["segment", "date"])
    daily.index.names = ["segment", "date"]
    daily = daily.reindex(index)
    daily[["postings", "vacancies"]] = daily[["postings", "vacancies"]].fillna(0).astype("int64")

    by_segment = daily.groupby(level="segment")
    for lag in LAGS:
        daily[f"vacancies_lag_{lag}"] = by_segment["vacancies"].shift(lag)
    previous = by_segment["vacancies"].shift(1)
    for window in WINDOWS:
        rolling = previous.groupby(level="segment").rolling(window, min_periods=window)
        daily[f"vacancies_mean_{window}"] = rolling.mean().droplevel(0)
        daily[f"vacancies_std_{window}"] = rolling.std().droplevel(0)
    daily["median_salary_lag_1"] = by_segment["median_annual_salary"].shift(1)

    daily = daily.reset_index()
    daily.insert(0, "segment_type", segment_type)
    daily["day_of_week"] = daily["date"].dt.day_of_week
    daily["month"] = daily["date"].dt.month
    return daily


def build_demand_panel(frame: pd.DataFrame) -> pd.DataFrame:
    return pd.concat([_panel(frame, "province", "province"),
                      _panel(frame, "noc_broad_name", "occupation")],
                     ignore_index=True)
