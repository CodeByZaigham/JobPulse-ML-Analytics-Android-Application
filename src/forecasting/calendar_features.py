"""Known calendar effects for the target day. No vacancy data is consulted."""
from functools import lru_cache

import holidays
import numpy as np
import pandas as pd

REGIONS = {
    "Alberta": "AB", "British Columbia": "BC", "Manitoba": "MB",
    "New Brunswick": "NB", "Newfoundland and Labrador": "NL", "Nova Scotia": "NS",
    "Northwest Territories": "NT", "Nunavut": "NU", "Ontario": "ON",
    "Prince Edward Island": "PE", "Québec": "QC", "Saskatchewan": "SK", "Yukon": "YT",
}


@lru_cache(maxsize=16)
def _calendar(year):
    # Include adjacent years to handle observed dates over New Year.
    flags = {}
    for name, code in REGIONS.items():
        dates = holidays.CA(years=[year - 1, year, year + 1], subdiv=code, expand=False)
        flags[name] = pd.Series(1., index=pd.to_datetime(list(dates)))
    table = pd.DataFrame(flags).fillna(0.)
    table["national_share"] = table.mean(axis=1)
    return table


def calendar_features(frame):
    dates = frame["date"]
    result = pd.DataFrame(index=frame.index)
    angle = 2 * np.pi * (dates.dt.day_of_year - 1) / (365 + dates.dt.is_leap_year.astype(int))
    result["annual_sin"] = np.sin(angle)
    result["annual_cos"] = np.cos(angle)
    regions = frame.segment.where(frame.segment_type == "province", "national_share")
    if not regions.isin([*REGIONS, "national_share"]).all():
        raise ValueError("Unexpected province or territory")
    for name, offset in [("holiday", 0), ("previous_day_holiday", -1),
                         ("next_day_holiday", 1), ("last_week_holiday", -7)]:
        days = dates + pd.Timedelta(days=offset)
        flags = pd.Series(0., index=frame.index)
        for year, index in days.groupby(days.dt.year).groups.items():
            table = _calendar(year)
            values = table.reindex(pd.DatetimeIndex(days.loc[index]), fill_value=0.)
            columns = table.columns.get_indexer(regions.loc[index])
            flags.loc[index] = values.to_numpy()[np.arange(len(index)), columns]
        result[name] = flags
    return result
