# Data

The datasets are not committed. Put the raw Canadian job market export in `data/raw/`
(`.xlsx`, `.csv` or `.parquet`).

| Folder | Content | Created by |
|--------|---------|------------|
| `data/raw/` | original export, never edited | you |
| `data/interim/` | cleaned postings (`jobs_clean.parquet`) | cleaning step |
| `data/processed/` | `jobs_features.parquet`, `demand_daily.parquet` | feature step |

For 10 lakh rows prefer CSV or Parquet: reading a million-row Excel sheet is several
times slower than reading the same data as CSV.
