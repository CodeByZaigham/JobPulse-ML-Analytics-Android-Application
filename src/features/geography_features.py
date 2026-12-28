"""Location features: macro region, rural or urban, and how busy each market is."""
import pandas as pd

REGION_GROUPS = {
    "Newfoundland and Labrador": "Atlantic", "Prince Edward Island": "Atlantic",
    "Nova Scotia": "Atlantic", "New Brunswick": "Atlantic",
    "Québec": "Central", "Ontario": "Central",
    "Manitoba": "Prairies", "Saskatchewan": "Prairies", "Alberta": "Prairies",
    "British Columbia": "West Coast",
    "Yukon": "North", "Northwest Territories": "North", "Nunavut": "North",
}
# A city holding at least this share of all postings counts as a major market
MAJOR_CITY_SHARE = 0.01


def add_geography_features(frame: pd.DataFrame) -> pd.DataFrame:
    frame["region_group"] = frame["province"].map(REGION_GROUPS)

    postal = frame["postal_code"].astype("string")
    frame["fsa"] = postal.str[:3]
    # Canada Post marks rural areas with a 0 as the second character
    frame["is_rural"] = postal.str[1].eq("0").astype("Int8")

    return frame
