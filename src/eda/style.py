"""One visual style for every chart, so the report reads as a single piece.

The colours are a colour-blind-safe set: blue for a single series, blue and orange
for two, a one-hue ramp for magnitude and blue/grey/red for correlation.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap

BLUE, ORANGE = "#257de0", "#f47230"
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQUENTIAL = LinearSegmentedColormap.from_list("blues", ["#e8f2fe", "#6aabf1", "#0e3d7e"])
DIVERGING = LinearSegmentedColormap.from_list("blue_red", ["#257de0", "#efefef", "#ec4647"])

plt.rcParams.update({
    "figure.facecolor": "white", "savefig.facecolor": "white", "axes.facecolor": "white",
    "axes.edgecolor": AXIS, "axes.spines.top": False, "axes.spines.right": False,
    "axes.titlesize": 12, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlecolor": INK, "axes.labelcolor": MUTED, "axes.axisbelow": True,
    "xtick.color": MUTED, "ytick.color": MUTED, "grid.color": GRID, "grid.linewidth": 0.8,
    "font.size": 10, "legend.frameon": False,
})


def shorten(label, width: int = 60) -> str:
    text = str(label)
    return text if len(text) <= width else text[: width - 1].rstrip() + "…"


def horizontal_bars(ax, labels, values, fmt="{:,.0f}", color=BLUE, title="", xlabel=""):
    """Sorted bars read top to bottom in the order given, each labelled with its value."""
    positions = range(len(labels))
    bars = ax.barh(positions, values, color=color, height=0.72)
    ax.set_yticks(list(positions), [shorten(x) for x in labels])
    ax.invert_yaxis()
    ax.bar_label(bars, labels=[fmt.format(v) for v in values], padding=4, color=INK, fontsize=9)
    ax.margins(x=0.14)
    ax.set_title(title)
    ax.set_xlabel(xlabel)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)


def save(figure, folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.png"
    figure.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(figure)
    return path
