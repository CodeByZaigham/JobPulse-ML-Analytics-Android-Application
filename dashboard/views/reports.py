"""Every written report, chart and result file in the repository."""
import streamlit as st

from jobpulse_ui import ROOT, data, layout

DOCUMENTS = {
    "Exploratory data analysis": "reports/eda/EDA_REPORT.md",
    "Forecast report: baselines and Random Forest": "reports/forecasting/FORECAST_REPORT.md",
    "LSTM report": "reports/lstm/LSTM_REPORT.md",
    "Improved forecasts and final comparison": "reports/ensemble/FORECAST_COMPARISON.md",
    "Data dictionary": "docs/data_dictionary.md",
    "Feature catalogue": "docs/feature_catalogue.md",
    "Project README": "README.md",
    "API guide": "backend/README.md",
}
FIGURES = {"Exploratory analysis": "eda/figures", "Random Forest": "forecasting/figures",
           "LSTM": "lstm/figures", "Combined forecast": "ensemble"}

layout.header("Reports and figures", "The project's own outputs, as saved in the repository.")
documents, gallery, files = st.tabs(["Reports", "Figure gallery", "Result files"])

with documents:
    title = st.selectbox("Report", list(DOCUMENTS))
    path = ROOT / DOCUMENTS[title]
    st.download_button("Download Markdown", path.read_bytes(), path.name, "text/markdown")
    with st.container(border=True):
        layout.markdown_report(path)

with gallery:
    group = st.segmented_control("Stage", list(FIGURES), default="Exploratory analysis",
                                 required=True)
    for image in sorted((data.REPORTS / FIGURES[group]).glob("*.png")):
        name = image.stem.split("_", 1)[1] if image.stem[:2].isdigit() else image.stem
        st.image(str(image), caption=name.replace("_", " ").capitalize())

with files:
    found = sorted(p for p in data.REPORTS.rglob("*")
                   if p.suffix in {".csv", ".json"} and p.name != "suspicious_salaries.csv")
    chosen = st.selectbox("File", found, format_func=lambda p: p.relative_to(ROOT).as_posix())
    if chosen.suffix == ".csv":
        layout.table(data.read_csv(chosen.relative_to(data.REPORTS).as_posix()), chosen.name,
                     key="result-file")
    else:
        st.json(data.read_json(chosen.relative_to(ROOT).as_posix()))
        st.download_button("Download JSON", chosen.read_bytes(), chosen.name,
                           "application/json")
