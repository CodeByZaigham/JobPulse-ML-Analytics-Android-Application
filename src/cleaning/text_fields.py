"""Occupation codes, job titles and location fields."""
import pandas as pd

PROVINCE_ALIASES = {
    "quebec": "Québec", "québec": "Québec", "ontario": "Ontario",
    "british columbia": "British Columbia", "alberta": "Alberta",
    "saskatchewan": "Saskatchewan", "manitoba": "Manitoba",
    "nova scotia": "Nova Scotia", "new brunswick": "New Brunswick",
    "newfoundland and labrador": "Newfoundland and Labrador",
    "newfoundland": "Newfoundland and Labrador",
    "prince edward island": "Prince Edward Island", "yukon": "Yukon",
    "nunavut": "Nunavut", "northwest territories": "Northwest Territories",
}
# First letter of a Canadian postal code identifies the province or territory
POSTAL_PREFIXES = {
    "Newfoundland and Labrador": "A", "Nova Scotia": "B", "Prince Edward Island": "C",
    "New Brunswick": "E", "Québec": "GHJ", "Ontario": "KLMNP", "Manitoba": "R",
    "Saskatchewan": "S", "Alberta": "T", "British Columbia": "V",
    "Northwest Territories": "X", "Nunavut": "X", "Yukon": "Y",
}


def _squash_spaces(series: pd.Series) -> pd.Series:
    return series.str.replace(r"\s+", " ", regex=True).str.strip()


def clean_noc(frame: pd.DataFrame) -> pd.DataFrame:
    """Restore the leading zeros Excel removed: NOC 2016 has 4 digits, NOC 2021 has 5."""
    for column, width in (("noc2016_code", 4), ("noc21_code", 5)):
        digits = frame[column].str.extract(r"^(\d+)(?:\.0)?$", expand=False)
        frame[column] = digits.str.zfill(width)
    return frame


def clean_titles(frame: pd.DataFrame) -> pd.DataFrame:
    frame["job_title"] = _squash_spaces(frame["job_title"]).str.lower()
    frame["original_job_title"] = _squash_spaces(frame["original_job_title"])
    return frame


def clean_location(frame: pd.DataFrame) -> pd.DataFrame:
    province = _squash_spaces(frame["province"])
    frame["province"] = province.str.lower().map(PROVINCE_ALIASES).fillna(province)

    city = _squash_spaces(frame["city"])
    shouting = city.str.isupper() | city.str.islower()
    frame["city"] = city.where(~shouting.fillna(False), city.str.title())

    postal = frame["postal_code"].str.upper().str.replace(r"[\s-]", "", regex=True)
    frame["postal_code"] = postal.where(postal.str.fullmatch(r"[A-Z]\d[A-Z]\d[A-Z]\d"))

    expected = frame["province"].map(POSTAL_PREFIXES)
    mismatch = [
        None if pd.isna(code) or pd.isna(letters) else code[0] not in letters
        for code, letters in zip(frame["postal_code"], expected)
    ]
    frame["postal_province_mismatch"] = pd.array(mismatch, dtype="boolean")
    return frame
