"""Remove repeated postings across chunks.

Two rows are duplicates when every column except the snapshot id is identical.
Only a 64-bit hash per row is remembered, so memory stays small for 10 lakh rows.
"""
import pandas as pd


class Deduplicator:
    def __init__(self):
        self._seen_rows: set[int] = set()
        self._seen_ids: set[str] = set()
        self.removed_duplicate_ids = 0
        self.removed_duplicate_content = 0

    def __call__(self, frame: pd.DataFrame) -> pd.DataFrame:
        ids = frame["snapshot_id"]
        repeated_id = ids.duplicated() | ids.isin(self._seen_ids)
        self.removed_duplicate_ids += int(repeated_id.sum())
        frame = frame[~repeated_id]

        hashes = pd.util.hash_pandas_object(frame.drop(columns="snapshot_id"), index=False)
        repeated = hashes.duplicated() | hashes.isin(self._seen_rows)
        self.removed_duplicate_content += int(repeated.sum())

        self._seen_ids.update(frame["snapshot_id"])
        self._seen_rows.update(hashes)
        return frame[~repeated].reset_index(drop=True)
