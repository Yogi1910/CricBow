"""Shared matplotlib/seaborn styling aligned with CricBow UI tokens."""

from __future__ import annotations

import matplotlib as mpl
import matplotlib.pyplot as plt
import seaborn as sns

# Match :root tokens in static/style.css
CB_PAPER = "#ffffff"
CB_INK = "#141a2e"
CB_MUTE = "#58627d"
CB_SIGNAL = "#ff8a1f"
CB_SIGNAL_DEEP = "#c25700"
CB_SIGNAL_SOFT = "#ffc58a"
CB_ALERT = "#ff4f7b"
CB_GRID = "#e4e8f2"

# Name kept for callers; now the orange signal ramp (soft -> deep).
CB_GREENS = [CB_SIGNAL_SOFT, CB_SIGNAL, CB_SIGNAL_DEEP, "#8f3f00"]
CB_PAIR = [CB_INK, CB_SIGNAL]
CB_HUE = [CB_SIGNAL, CB_INK, CB_SIGNAL_DEEP, CB_MUTE]


def apply_cb_theme() -> None:
    """Set global rcParams so new figures inherit the CricBow look."""
    sns.set_theme(style="white", font="DejaVu Sans")
    mpl.rcParams.update(
        {
            "figure.facecolor": CB_PAPER,
            "axes.facecolor": "#fafcfa",
            "axes.edgecolor": CB_GRID,
            "axes.labelcolor": CB_MUTE,
            "axes.titlesize": 14,
            "axes.titleweight": "bold",
            "axes.titlecolor": CB_INK,
            "axes.titlepad": 14,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": False,
            "axes.axisbelow": True,
            "grid.color": CB_GRID,
            "grid.linewidth": 0.8,
            "xtick.color": CB_MUTE,
            "ytick.color": CB_MUTE,
            "xtick.labelsize": 10,
            "ytick.labelsize": 10,
            "text.color": CB_INK,
            "legend.frameon": False,
            "legend.fontsize": 10,
            "font.size": 11,
            "savefig.facecolor": CB_PAPER,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.28,
        }
    )


def style_axes(ax=None, *, horizontal: bool = False) -> None:
    """Apply spine/tick polish to the current (or given) axes."""
    ax = ax or plt.gca()
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        if spine in ax.spines:
            ax.spines[spine].set_color(CB_GRID)
    ax.tick_params(colors=CB_MUTE, labelsize=10, length=0)
    if ax.get_title():
        ax.title.set_color(CB_INK)
        ax.title.set_fontsize(14)
        ax.title.set_fontweight("bold")
    ax.set_facecolor("#fafcfa")
    grid_axis = "x" if horizontal else "y"
    ax.grid(True, axis=grid_axis, color=CB_GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def label_bar_peaks(ax=None, *, fmt="{:.0f}", top_n: int = 1, color=CB_MUTE) -> None:
    """Annotate the tallest vertical bars (default: peak only)."""
    ax = ax or plt.gca()
    patches = [p for p in ax.patches if p.get_height() and p.get_height() > 0]
    if not patches:
        return
    ranked = sorted(patches, key=lambda p: p.get_height(), reverse=True)[: max(1, top_n)]
    for patch in ranked:
        h = patch.get_height()
        ax.annotate(
            fmt.format(h),
            (patch.get_x() + patch.get_width() / 2, h),
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color=color,
            xytext=(0, 3),
            textcoords="offset points",
        )


def save_cb_fig(path: str, dpi: int = 150, *, horizontal: bool = False) -> None:
    """Save the active figure with consistent padding and close it."""
    fig = plt.gcf()
    primary = fig.axes[0] if fig.axes else None
    for ax in fig.axes:
        # Twin / secondary axes: avoid double grids
        if primary is not None and ax is not primary and ax.bbox.bounds == primary.bbox.bounds:
            for spine in ("top", "left"):
                if spine in ax.spines:
                    ax.spines[spine].set_visible(False)
            ax.tick_params(colors=CB_MUTE, labelsize=10, length=0)
            ax.grid(False)
            continue
        style_axes(ax, horizontal=horizontal)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", pad_inches=0.28, facecolor=CB_PAPER)
    plt.close(fig)
