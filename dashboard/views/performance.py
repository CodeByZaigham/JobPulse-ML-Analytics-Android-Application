"""Results on the July to November 2026 replay."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from jobpulse_ui import charts, data, layout

SCORES = {"MAE": ("mae", ".2f"), "RMSE": ("rmse", ".2f"), "WAPE (%)": ("wape_pct", ".2f"),
          "R²": ("r2", ".3f"), "Bias": ("bias", ".2f")}

rows = data.test_rows()
model_scores = data.read_csv("ensemble/test_metrics.csv")
baseline_scores = data.read_csv("forecasting/test_metrics.csv")
baseline_scores = baseline_scores[baseline_scores.model.isin(data.BASELINES)]
every = pd.concat([baseline_scores, model_scores], ignore_index=True)

layout.header("Test performance",
              f"{len(rows):,} one-day-ahead forecasts, "
              f"{rows.date.min():%d %b %Y} to {rows.date.max():%d %b %Y}, 24 markets. Models "
              "stayed frozen and saw real counts up to the previous day.")

overall, monthly, market, actual, errors = st.tabs(
    ["All models", "By month", "By market", "Actual vs predicted", "Where errors come from"])

with overall:
    label = st.segmented_control("Score", list(SCORES), default="MAE", required=True)
    column, fmt = SCORES[label]
    table = every[every.segment_type == "all"].copy()
    table["Model"] = table.model.map(data.MODEL_LABELS)
    table = table.sort_values(column, ascending=column != "r2")
    charts.bars(table.Model, table[column], fmt=fmt, highlight="Combined forecast",
                x_title=label)
    st.caption("Bias is prediction minus actual, so a negative value means under-forecasting."
               if column == "bias" else
               "R² is higher when better." if column == "r2" else "Lower is better.")
    layout.table(table[["Model", "n", "mae", "rmse", "wape_pct", "r2", "bias"]],
                 "test_scores.csv")
    st.markdown("**Is the combined forecast's lead real?** Approximate 95% intervals from "
                "5,000 resamples of 7-day blocks. An interval touching zero could reverse.")
    paired = data.read_csv("ensemble/paired.csv")
    names = paired.baseline.map(data.MODEL_LABELS) + " · " + paired.metric.str.upper()
    fig = go.Figure(go.Scatter(
        x=paired.reduction, y=names, mode="markers",
        marker=dict(size=11, color=charts.color(0)),
        error_x=dict(type="data", symmetric=False, array=paired.upper_95 - paired.reduction,
                     arrayminus=paired.reduction - paired.lower_95),
        hovertemplate="%{y}<br>error reduced by %{x:.2f}<extra></extra>"))
    fig.add_vline(x=0, line_dash="dash", line_color=charts.palette()["muted"])
    fig.update_layout(height=240, margin=dict(l=8, r=8, t=8, b=8),
                      xaxis_title="Error reduction in vacancies (right of zero is better)")
    charts.show(fig)

with monthly:
    label = st.segmented_control("Score", list(SCORES), default="MAE", required=True,
                                 key="month-score")
    column, _ = SCORES[label]
    by_month = data.read_csv("ensemble/test_by_month.csv")
    wide = by_month.pivot(index="month", columns="model", values=column)
    charts.lines([{"x": wide.index, "y": wide[key], "name": name, "mode": "lines+markers",
                   "color": charts.model_color(key)}
                  for key, name in data.MODELS.items()], y_title=label)
    layout.table_view(by_month, "test_by_month.csv")

with market:
    a, b, c = st.columns(3)
    view = a.selectbox("View", list(data.VIEWS), format_func=data.VIEWS.get)
    model = b.selectbox("Model", list(data.MODELS), index=4, format_func=data.MODELS.get)
    label = c.selectbox("Score", list(SCORES))
    column, fmt = SCORES[label]
    table = every[(every.segment_type == view) & (every.segment != "all")
                  & (every.model == model)].sort_values(column)
    charts.bars(table.segment, table[column], fmt=fmt, x_title=label)
    st.caption("MAE and RMSE are in vacancies, so large markets have larger values. "
               "Use WAPE to compare markets of different sizes.")
    layout.table_view(table.drop(columns="segment_type"), f"test_by_{view}.csv")

with actual:
    a, b = st.columns(2)
    view = a.selectbox("View", list(data.VIEWS), format_func=data.VIEWS.get, key="av-view")
    names = sorted(rows.loc[rows.segment_type == view, "segment"].unique())
    segment = b.selectbox("Market", names,
                          index=names.index("Ontario") if "Ontario" in names else 0)
    picked = st.multiselect("Models", list(data.MODELS), default=["ensemble"],
                            format_func=data.MODELS.get)
    series = rows[(rows.segment_type == view) & (rows.segment == segment)].sort_values("date")
    start, end = st.slider("Dates", series.date.min().date(), series.date.max().date(),
                           (series.date.min().date(), series.date.max().date()),
                           format="DD MMM")
    series = series[series.date.between(pd.Timestamp(start), pd.Timestamp(end))]
    charts.lines([{"x": series.date, "y": series.vacancies, "name": "Actual",
                   "color": charts.palette()["ink"]}]
                 + [{"x": series.date, "y": series[key], "name": data.MODELS[key],
                     "color": charts.model_color(key)} for key in picked],
                 y_title="Vacancies", height=420)
    if picked:
        st.dataframe(pd.DataFrame(
            [{"Model": data.MODELS[key],
              "MAE on these dates": round((series[key] - series.vacancies).abs().mean(), 2),
              "Bias": round((series[key] - series.vacancies).mean(), 2)} for key in picked]),
            width="stretch", hide_index=True)
    layout.table_view(series[["date", "vacancies", *data.MODELS]], "actual_vs_predicted.csv")

with errors:
    model = st.selectbox("Model", list(data.MODELS), index=4, format_func=data.MODELS.get,
                         key="error-model")
    error = rows[model] - rows.vacancies
    by_day = (error ** 2).groupby(rows.date).sum().sort_values(ascending=False)
    top = by_day.head(3)
    rmse = np.sqrt((error ** 2).mean())
    rest = error[~rows.date.isin(top.index)]
    layout.metrics([
        ("Share of squared error from 3 days", f"{top.sum() / by_day.sum():.1%}",
         ", ".join(f"{d:%d %b}" for d in top.index)),
        ("RMSE, all days", f"{rmse:.1f}"),
        ("RMSE without those days", f"{np.sqrt((rest ** 2).mean()):.1f}",
         "For understanding only. Every date stays in the reported scores."),
    ])
    st.markdown("**Largest single misses**")
    worst = rows.assign(predicted=rows[model], error=error).loc[
        error.abs().sort_values(ascending=False).head(15).index,
        ["date", "segment_type", "segment", "vacancies", "predicted", "error"]]
    st.dataframe(worst.assign(date=worst.date.dt.date), width="stretch", hide_index=True)
    st.markdown("**Average miss by day**")
    daily = error.abs().groupby(rows.date).mean()
    charts.lines([{"x": daily.index, "y": daily.values, "name": "MAE"}],
                 y_title="Vacancies", log=st.toggle("Log scale", value=True))
