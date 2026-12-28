"""Chunked readers, so a 10 lakh row export never has to fit in memory as text.

Every reader yields DataFrames whose cells are plain strings and whose columns are
already renamed, which lets the cleaning code ignore the source file format.
"""
import codecs
from datetime import date, datetime, time
from pathlib import Path
from typing import Iterator

import pandas as pd

from src.config import CHUNK_SIZE
from src.data.schema import RAW_TO_CLEAN, REQUIRED_COLUMNS


def _cell_to_text(value) -> str:
    """Turn an Excel cell into the same text a CSV export would contain."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, (date, time)):
        return value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _detect_encoding(path: Path) -> str:
    """UTF-8 if the whole file decodes as such, otherwise Windows-1252 (Excel default)."""
    decoder = codecs.getincrementaldecoder("utf-8")()
    with open(path, "rb") as handle:
        try:
            while block := handle.read(1 << 20):
                decoder.decode(block)
            decoder.decode(b"", final=True)
        except UnicodeDecodeError:
            return "cp1252"
    return "utf-8-sig"


def _iter_excel(path: Path, chunksize: int) -> Iterator[pd.DataFrame]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        rows = workbook.worksheets[0].iter_rows(values_only=True)
        header = [_cell_to_text(c) for c in next(rows)]
        batch = []
        for row in rows:
            if all(c is None for c in row):
                continue
            batch.append([_cell_to_text(c) for c in row])
            if len(batch) == chunksize:
                yield pd.DataFrame(batch, columns=header)
                batch = []
        if batch:
            yield pd.DataFrame(batch, columns=header)
    finally:
        workbook.close()


def _iter_parquet(path: Path, chunksize: int) -> Iterator[pd.DataFrame]:
    import pyarrow.parquet as pq

    for batch in pq.ParquetFile(path).iter_batches(batch_size=chunksize):
        frame = batch.to_pandas()
        yield frame.astype(object).where(frame.notna(), "").map(_cell_to_text)


def standardise_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Rename raw headers, check required ones and add absent optional ones as blanks."""
    frame = frame.rename(columns=lambda c: RAW_TO_CLEAN.get(str(c).strip(), str(c).strip()))
    missing_required = [c for c in REQUIRED_COLUMNS if c not in frame.columns]
    if missing_required:
        raise ValueError(f"Input is missing required columns: {missing_required}")
    for column in RAW_TO_CLEAN.values():
        if column not in frame.columns:
            frame[column] = ""
    return frame[list(RAW_TO_CLEAN.values())]


def iter_chunks(path, chunksize: int = CHUNK_SIZE) -> Iterator[pd.DataFrame]:
    """Yield the export at `path` in chunks of at most `chunksize` rows."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        chunks = _iter_excel(path, chunksize)
    elif suffix == ".csv":
        chunks = pd.read_csv(path, dtype=str, keep_default_na=False,
                             chunksize=chunksize, encoding=_detect_encoding(path))
    elif suffix in {".parquet", ".pq"}:
        chunks = _iter_parquet(path, chunksize)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")

    try:
        for chunk in chunks:
            yield standardise_columns(chunk).reset_index(drop=True)
    finally:
        chunks.close()
