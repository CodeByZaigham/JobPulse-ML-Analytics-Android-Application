"""Upload an export and watch the project process it from start to finish."""
import pandas as pd
import streamlit as st

from jobpulse_ui import charts, data, demo, layout, models, pipeline_run

layout.header("Run the pipeline",
              "Profile, clean, engineer features and analyse a Job Bank export, using the "
              "same code as run_pipeline.py.")

source = st.segmented_control("Input", ["Upload a file", "Made-up sample"],
                              default="Upload a file", required=True)
upload = None
if source == "Upload a file":
    upload = st.file_uploader("Job Bank export", type=["csv", "xlsx", "parquet"])
    st.caption("The file is processed on the machine running this dashboard, in a temporary "
               "folder that is deleted afterwards. The full multi-year export needs a lot of "
               "memory here, so use `python run_pipeline.py --input ...` for that.")
else:
    st.warning("The sample is **random, made-up data**. It shows that every stage works. "
               "Its charts and forecasts mean nothing.")
    st.download_button("Download the sample CSV", demo.sample_csv(), "made_up_sample.csv",
                       "text/csv")

clicked = st.button("Run pipeline", type="primary",
                    disabled=source == "Upload a file" and not upload)
# Always present, so the tabs below keep their place (and selection) between reruns
progress = st.container()
if clicked:
    name, content = ((upload.name, upload.getvalue()) if upload
                     else ("made_up_sample.csv", demo.sample_csv()))
    failure = None
    with progress:
        with st.status("Running...", expanded=True) as status:
            try:
                st.session_state["pipeline"] = pipeline_run.run(name, content, st.write)
                status.update(label="Finished", state="complete", expanded=False)
            except Exception as problem:
                failure = problem
                st.session_state.pop("pipeline", None)
                status.update(label="Stopped", state="error")
        if failure:  # outside the status box, which closes when it stops
            st.error(f"The file could not be processed: {failure}")

result = st.session_state.get("pipeline")
if not result:
    st.stop()

summary, features = result["cleaning"], result["features"]
st.subheader(f"Results for {result['name']}")
layout.metrics([
    ("Rows in", f"{summary['rows_in']:,}"),
    ("Rows kept", f"{summary['rows_out']:,}"),
    ("Duplicates removed",
     f"{summary['removed_duplicate_ids'] + summary['removed_duplicate_content']:,}"),
    ("Engineered features", features["engineered_features"]),
    ("Days in demand panel", f"{features['days']:,}"),
])
st.download_button("Download all reports (ZIP)", result["zip"], "jobpulse_reports.zip",
                   "application/zip")

profile, rows, demand, figures, report, forecast = st.tabs(
    ["Profile", "Cleaned rows", "Demand", "Charts", "Report", "Forecast"])

with profile:
    layout.table(result["columns"], "column_profile.csv", key="run-profile")
    st.json(summary, expanded=False)

with rows:
    st.caption(f"First {len(result['preview'])} rows after cleaning and feature engineering.")
    st.dataframe(result["preview"], width="stretch", hide_index=True)

with demand:
    panel = result["demand"]
    totals = panel[panel.segment_type == "occupation"].groupby("date")[["vacancies"]].sum()
    charts.lines([{"x": totals.index, "y": totals.vacancies, "name": "Vacancies"}],
                 y_title="Vacancies per day")
    layout.table(panel, "demand_daily.csv", key="run-demand")

with figures:
    if result["eda_problem"]:
        st.warning(f"The analysis stopped early ({result['eda_problem']}). Files with very "
                   "little data cannot fill every chart.")
    for name, image in result["figures"].items():
        st.image(image, caption=name[3:].replace("_", " "))

with report:
    if result["report"]:
        text = "\n".join(line for line in result["report"].splitlines()
                         if not line.startswith("!["))
        st.markdown(text)
        st.caption("The charts for this report are in the Charts tab.")
    else:
        st.info("No report was written for this file.")

with forecast:
    st.write("If the file covers all 24 markets for at least 30 days, and ends after the "
             "models' training period, they can forecast the following day.")
    if st.toggle("Forecast the day after this file ends"):
        loaded, meta = models.published()
        panel = result["demand"].copy()
        for column in ("segment_type", "segment"):
            panel[column] = panel[column].astype(str)
        found = {tuple(pair) for pair in
                 panel[["segment_type", "segment"]].drop_duplicates().values.tolist()}
        wanted = {tuple(pair) for pair in meta["segments"]}
        end, trained = panel.date.max(), pd.Timestamp(meta["refit_through"])
        if wanted - found:
            st.info("Missing markets: " + ", ".join(sorted(s for _, s in wanted - found)))
        elif found - wanted:
            st.info("Unknown markets: " + ", ".join(sorted(s for _, s in found - wanted)))
        elif panel.date.nunique() < 30:
            st.info("At least 30 days of history are needed.")
        elif end < trained:
            st.info(f"The file ends before {trained:%d %B %Y}, inside the training period.")
        else:
            output = models.next_day(panel, loaded, meta)
            st.success(f"Forecast for {end + pd.Timedelta(days=1):%A %d %B %Y}")
            layout.table(output.drop(columns="date").round(1).rename(
                             columns={"segment_type": "View", "segment": "Market", **data.MODELS}),
                         "forecast_from_file.csv", key="run-forecast")
