"""Load the three published model files and forecast with them.

PyTorch and the model libraries are imported only when a page needs them, so the
rest of the dashboard works without them.
"""
import pandas as pd
import streamlit as st

import jobpulse_ui  # noqa: F401


@st.cache_resource(show_spinner="Loading the published models...")
def _load():
    from src.forecasting.ensemble import predict

    return predict.load(selected_only=True)


def published():
    """Return (models, metadata). Show why and stop the page if they cannot load."""
    try:
        return _load()
    except Exception as problem:  # missing package, other version or changed file
        st.warning(f"The published models could not be loaded: {problem}")
        st.markdown("Install the exact versions they were saved with, then restart. Saved "
                    "forecasts and scores on the other pages do not need this.")
        st.code("python -m pip install -r dashboard/requirements.txt", language="bash")
        st.stop()


def next_day(panel: pd.DataFrame, models, meta) -> pd.DataFrame:
    """Forecast the day after the panel ends for all 24 markets."""
    from src.forecasting.ensemble import predict

    result = predict.next_day(panel, models, meta)
    return result.rename(columns={"selected": "ensemble"})
