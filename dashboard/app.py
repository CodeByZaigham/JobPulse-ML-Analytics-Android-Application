"""JobPulse dashboard. Run from the repository root:

    python -m streamlit run dashboard/app.py
"""
import streamlit as st

import jobpulse_ui  # noqa: F401  (puts the repository root on the import path)

st.set_page_config(page_title="JobPulse", page_icon=":material/monitoring:", layout="wide")


def page(file, title, icon, **kwargs):
    return st.Page(f"views/{file}.py", title=title, icon=f":material/{icon}:", **kwargs)


pages = {
    "Project": [
        page("overview", "Overview", "dashboard", default=True),
    ],
    "Data preparation": [
        page("data_quality", "Data quality", "fact_check"),
        page("cleaning", "Cleaning", "cleaning_services"),
        page("features", "Feature engineering", "construction"),
    ],
    "Exploratory analysis": [
        page("market", "Job market", "map"),
        page("salaries", "Salaries", "payments"),
        page("relationships", "Relationships", "hub"),
        page("demand", "Demand explorer", "timeline"),
    ],
    "Models and predictions": [
        page("models", "Model development", "model_training"),
        page("performance", "Test performance", "speed"),
        page("forecasts", "Next-day forecasts", "event_upcoming"),
        page("live", "Run the models", "play_circle"),
    ],
    "System": [
        page("pipeline", "Run the pipeline", "upload_file"),
        page("api", "API explorer", "api"),
        page("reports", "Reports and figures", "library_books"),
    ],
}

st.navigation(pages).run()
