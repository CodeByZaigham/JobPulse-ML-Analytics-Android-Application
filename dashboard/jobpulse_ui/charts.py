"""One chart style for the whole dashboard, with colour-blind safe colours.

Series colours are assigned in a fixed order and follow the thing they stand
for, so a model or market keeps its colour when a filter changes.
"""
import plotly.graph_objects as go
import streamlit as st

LIGHT = {"series": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17",
                    "#6a4ce2", "#ec4647"],
         "ink": "#191919", "muted": "#8a8a8a", "middle": "#efefef", "surface": "#ffffff",
         "faded": "#c2c2c2"}
DARK = {"series": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23",
                   "#9887ef", "#eb6263"],
        "ink": "#efefef", "muted": "#8a8a8a", "middle": "#383838", "surface": "#0e1117",
        "faded": "#55585f"}
MODEL_SLOTS = {"random_forest": 0, "lstm": 1, "rf_plus": 2, "lstm_plus": 3, "ensemble": 6}


def palette() -> dict:
    theme = getattr(st.context, "theme", None)
    return DARK if getattr(theme, "type", None) == "dark" else LIGHT


def color(slot: int) -> str:
    return palette()["series"][slot]


def model_color(model: str) -> str:
    return color(MODEL_SLOTS[model]) if model in MODEL_SLOTS else palette()["muted"]


def _finish(fig, height, y_title="", x_title="", legend=None, unified=False):
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=36 if legend else 8, b=8),
                      showlegend=bool(legend),
                      legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title=""),
                      hovermode="x unified" if unified else "closest")
    fig.update_xaxes(title_text=x_title, automargin=True)
    fig.update_yaxes(title_text=y_title, automargin=True)
    return fig


def show(fig, key=None):
    st.plotly_chart(fig, width="stretch", key=key, config={"displaylogo": False})


def lines(series, *, y_title="", height=340, log=False, key=None):
    """`series` is a list of dicts: x, y, name and optional color, dash, width, mode."""
    fig = go.Figure()
    for index, item in enumerate(series):
        tone = item.get("color") or color(index % 8)
        fig.add_trace(go.Scatter(
            x=item["x"], y=item["y"], name=item["name"], mode=item.get("mode", "lines"),
            opacity=item.get("opacity", 1.0),
            line=dict(color=tone, width=item.get("width", 2), dash=item.get("dash")),
            marker=dict(color=tone, size=9),
            hovertemplate="%{y:,.1f}<extra>%{fullData.name}</extra>"))
    _finish(fig, height, y_title, legend=len(series) > 1, unified=True)
    if log:
        fig.update_yaxes(type="log")
    show(fig, key)


def columns(x, series, *, y_title="", x_title="", height=320, fmt=",.0f", key=None):
    """Vertical bars; more than one series is drawn side by side."""
    fig = go.Figure()
    for index, (name, values, tone) in enumerate(series):
        fig.add_trace(go.Bar(x=x, y=values, name=name, marker_color=tone or color(index % 8),
                             hovertemplate=f"%{{x}}<br>%{{y:{fmt}}}<extra>{name}</extra>"))
    fig.update_layout(barmode="group", barcornerradius=4, bargap=0.25, bargroupgap=0.08)
    _finish(fig, height, y_title, x_title, legend=len(series) > 1)
    show(fig, key)


def bars(labels, values, *, fmt=",.0f", x_title="", highlight=None, height=None, prefix="",
         suffix="", key=None):
    """Horizontal bars in the order given, top to bottom, each labelled with its value."""
    labels = [str(label) for label in labels]
    tones = [color(0) if highlight is None or label == highlight else palette()["faded"]
             for label in labels]
    fig = go.Figure(go.Bar(
        x=list(values), y=labels, orientation="h", marker_color=tones, cliponaxis=False,
        texttemplate=f"{prefix}%{{x:{fmt}}}{suffix}", textposition="outside",
        hovertemplate=f"%{{y}}<br>{prefix}%{{x:{fmt}}}{suffix}<extra></extra>"))
    fig.update_layout(barcornerradius=4, bargap=0.3)
    _finish(fig, height or 30 * len(labels) + 60, x_title=x_title)
    fig.update_layout(margin_r=48)  # room for the value labels on narrow screens
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(tickangle=0, nticks=4)
    values = [v for v in values if v == v]
    if values:
        low, high = min(0, min(values)), max(0, max(values))
        pad = (high - low) * 0.16 or 1
        fig.update_xaxes(range=[low - (pad if low < 0 else 0), high + pad])
    show(fig, key)


def ranges(labels, low, middle, high, *, x_title="", prefix="$", height=None, key=None):
    """A dot for the median on a line from the 25th to the 75th percentile."""
    labels = [str(label) for label in labels]
    fig = go.Figure()
    for label, start, end in zip(labels, low, high):
        fig.add_trace(go.Scatter(x=[start, end], y=[label, label], mode="lines",
                                 line=dict(color=color(0), width=4), opacity=0.35,
                                 hoverinfo="skip"))
    fig.add_trace(go.Scatter(
        x=list(middle), y=labels, mode="markers", marker=dict(color=color(0), size=11),
        customdata=list(zip(low, high)),
        hovertemplate=(f"%{{y}}<br>median {prefix}%{{x:,.0f}}<br>middle half "
                       f"{prefix}%{{customdata[0]:,.0f}} to {prefix}%{{customdata[1]:,.0f}}"
                       "<extra></extra>")))
    _finish(fig, height or 30 * len(labels) + 80, x_title=x_title)
    fig.update_yaxes(autorange="reversed")
    pad = (max(high) - min(low)) * 0.03 or 1
    fig.update_xaxes(range=[min(low) - pad, max(high) + pad])
    show(fig, key)


def heatmap(z, x, y, *, diverging=False, zmin=None, zmax=None, fmt=".2f", text=True,
            height=480, key=None):
    tones = palette()
    scale = ([[0, color(0)], [0.5, tones["middle"]], [1, color(7)]] if diverging
             else [[0, "#e8f2fe"], [0.5, "#6aabf1"], [1, "#0e3d7e"]])
    fig = go.Figure(go.Heatmap(
        z=z, x=[str(v) for v in x], y=[str(v) for v in y], colorscale=scale,
        zmin=zmin, zmax=zmax, xgap=2, ygap=2, texttemplate=f"%{{z:{fmt}}}" if text else None,
        hovertemplate=f"%{{y}}<br>%{{x}}<br>%{{z:{fmt}}}<extra></extra>"))
    _finish(fig, height)
    fig.update_yaxes(autorange="reversed")
    show(fig, key)
