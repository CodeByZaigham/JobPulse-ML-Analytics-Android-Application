"""Remove repeated postings across chunks.

Keep the first occurrence of each reported ID. Independently compare content
using all raw fields except the ID, including for postings without an ID.
"""
import pandas as pd

from src.config import MISSING_TOKENS


class Deduplicator:
    def __init__(self):
        self._seen_rows: set[int] = set()
        self._seen_ids: set[str] = set()
        self.removed_duplicate_ids = 0
        self.removed_duplicate_content = 0
        self.missing_ids = 0

    def __call__(self, frame: pd.DataFrame) -> pd.DataFrame:
        ids = frame["snapshot_id"].astype("string").str.strip()
        present = ids.notna() & ~ids.isin(MISSING_TOKENS)
        self.missing_ids += int((~present).sum())
        # Look up just this batch. isin(seen) rebuilds an index of millions of
        # historical values on every batch, making later months much slower.
        repeated_id = present & (ids.duplicated() | ids.map(self._seen_ids.__contains__))
        self._seen_ids.update(ids[present & ~repeated_id])
        self.removed_duplicate_ids += int(repeated_id.sum())
        frame = frame[~repeated_id]

        hashes = pd.util.hash_pandas_object(frame.drop(columns="snapshot_id"), index=False)
        repeated = hashes.duplicated() | hashes.map(self._seen_rows.__contains__)
        self.removed_duplicate_content += int(repeated.sum())

        self._seen_rows.update(hashes)
        return frame[~repeated].reset_index(drop=True)
