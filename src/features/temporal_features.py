"""Calendar features of the posting date. Sine and cosine keep cycles continuous."""
import numpy as np
import pandas as pd


def add_temporal_features(frame: pd.DataFrame) -> pd.DataFrame:
    posted = frame["first_posting_date"]
    frame["posting_year"] = posted.dt.year.astype("Int16")
    frame["posting_month"] = posted.dt.month.astype("Int8")
    frame["posting_week"] = posted.dt.isocalendar().week.astype("Int8")
    frame["posting_day_of_week"] = posted.dt.dayofweek.astype("Int8")
    frame["posting_week_of_month"] = ((posted.dt.day - 1) // 7 + 1).astype("Int8")
    frame["is_weekend_posting"] = (posted.dt.dayofweek >= 5).astype("int8")
    frame["days_since_first_posting"] = (posted - posted.min()).dt.days

    for name, value, period in (("day_of_week", posted.dt.dayofweek, 7),
                                ("month", posted.dt.month - 1, 12)):
        angle = 2 * np.pi * value / period
        frame[f"{name}_sin"], frame[f"{name}_cos"] = np.sin(angle), np.cos(angle)
    return frame
