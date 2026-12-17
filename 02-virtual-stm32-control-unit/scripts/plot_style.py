"""Shared matplotlib style for every figure in this repository.

Palette validated with the dataviz validator (light mode, all-pairs):
series 1 #2F6FB0 (blue), 2 #C8662A (orange), 3 #1E9E7A (teal):
CVD worst dE 9.9, normal-vision worst dE 18.4, all >= 3:1 contrast on white.
Text uses ink colours, never series colours. One y-axis per panel.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402

SERIES = ["#2F6FB0", "#C8662A", "#1E9E7A"]
INK, INK_SOFT, GRID, AXIS = "#2B2F36", "#5A6270", "#E3E6EA", "#C9CED6"
NEUTRAL = "#8A929E"
HIGHLIGHT_BG = "#FFF6D6"


def apply() -> None:
    family = "Inter" if any("Inter" in f.name for f in font_manager.fontManager.ttflist) else "DejaVu Sans"
    plt.rcParams.update({
        "font.family": family, "font.size": 9, "axes.titlesize": 10, "axes.labelsize": 9,
        "axes.titleweight": "semibold", "axes.titlelocation": "left", "axes.titlecolor": INK,
        "text.color": INK, "axes.labelcolor": INK_SOFT, "xtick.color": INK_SOFT, "ytick.color": INK_SOFT,
        "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "axes.grid": True, "grid.color": GRID,
        "grid.linewidth": 0.6, "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False,
        "lines.linewidth": 2.0, "lines.markersize": 4, "legend.frameon": False, "legend.fontsize": 8,
        "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight", "savefig.facecolor": "white",
        "axes.prop_cycle": matplotlib.cycler(color=SERIES),
    })


def save(fig, path) -> None:
    fig.savefig(path)
    plt.close(fig)
