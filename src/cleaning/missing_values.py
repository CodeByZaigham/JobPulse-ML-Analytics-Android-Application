"""Missing tokens, Yes/No flags and the posting source indicator."""
import pandas as pd

from src.config import MISSING_TOKENS
from src.data.schema import YES_NO_COLUMNS


def normalise_missing(frame: pd.DataFrame) -> pd.DataFrame:
    """Trim every cell and turn all spellings of "no data" into a real missing value."""
    frame = frame.apply(lambda s: s.astype(str).str.strip())
    return frame.mask(frame.isin(MISSING_TOKENS))


def parse_flags(frame: pd.DataFrame) -> pd.DataFrame:
    """Yes/No -> nullable boolean. Missing stays missing: "not reported" is not "No"."""
    mapping = {"yes": True, "no": False}
    for column in YES_NO_COLUMNS:
        frame[column] = frame[column].str.lower().map(mapping).astype("boolean")
    source = pd.to_numeric(frame["is_external"], errors="coerce")
    frame["is_external"] = source.map({0: False, 1: True}).astype("boolean")
    return frame
