"""Which features move together."""
import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, layout

spearman = data.read_csv("eda/tables/spearman_correlation.csv", index_col=0)
cramers = data.read_csv("eda/tables/cramers_v.csv", index_col=0)


def strongest(matrix: pd.DataFrame, count: int = 8) -> pd.DataFrame:
    pairs = [(a, b, matrix.loc[a, b]) for i, a in enumerate(matrix.index)
             for b in matrix.columns[i + 1:] if pd.notna(matrix.loc[a, b])]
    pairs.sort(key=lambda pair: -abs(pair[2]))
    return pd.DataFrame(pairs[:count], columns=["First", "Second", "Strength"])


layout.header("Relationships", "Associations between features (src/eda/relationships.py).")
numeric, categorical = st.tabs(["Numeric (Spearman)", "Categorical (Cramér's V)"])

with numeric:
    st.write("Rank correlation, because salary and vacancy counts are skewed. Blue is "
             "negative, red is positive, grey is none.")
    charts.heatmap(spearman.values, spearman.columns, spearman.index, diverging=True,
                   zmin=-1, zmax=1, height=600)
    st.dataframe(strongest(spearman), width="stretch", hide_index=True)
    layout.table_view(spearman, "spearman_correlation.csv", hide_index=False)

with categorical:
    st.write("Bias-corrected Cramér's V: 0 means no association and 1 means one decides "
             "the other.")
    charts.heatmap(cramers.values, cramers.columns, cramers.index, zmin=0, zmax=1, height=560)
    st.dataframe(strongest(cramers), width="stretch", hide_index=True)
    layout.table_view(cramers, "cramers_v.csv", hide_index=False)
