"""Charts for the EMA-system report, from the saved results. Run from the repository root:
    python research/ema_system/charts_ema.py
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
RANGE = "#d4d4d4"

plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})


def growth():
    eq = pd.read_csv(RES / "equity_paths.csv", index_col=0, parse_dates=True)
    r = 1.06 ** (1 / 252) - 1
    cash = pd.Series((1 + r) ** np.arange(1, len(eq) + 1), index=eq.index)
    start = eq.index[0] - pd.Timedelta(days=1)
    lines = [("BH", "Buy and hold, same 210 stocks", C1, "-"),
             ("S4", "Complete EMA system", C2, "-"),
             ("NIFTY_BH", "Nifty 50, buy and hold", C3, "-")]
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=200)
    ends = []
    for col, label, color, ls in lines:
        y = pd.concat([pd.Series([1.0], index=[start]), eq[col]])
        ax.plot(y.index, y.values, color=color, lw=1.8, ls=ls, solid_capstyle="round")
        ends.append((y.iloc[-1], label, color))
    yc = pd.concat([pd.Series([1.0], index=[start]), cash])
    ax.plot(yc.index, yc.values, color=INK2, lw=1.2, ls=(0, (4, 3)))
    ends.append((yc.iloc[-1], "Cash at 6 % a year", INK2))
    ends.sort()
    placed = []
    for v, label, color in ends:  # keep labels at least 0.018 apart
        y = max(v, placed[-1] + 0.022) if placed else v
        placed.append(y)
        ax.annotate(f"{label}  {v - 1:+.1%}", xy=(eq.index[-1], v), xytext=(eq.index[-1] + pd.Timedelta(days=12), y),
                    va="center", ha="left", color=INK, fontsize=9.5, annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=color, lw=1.0, shrinkA=0, shrinkB=0))
    ax.axhline(1.0, color=AXIS, lw=0.8)
    ax.set_xlim(start, eq.index[-1])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v - 1:+.0%}"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_ylabel("Return since 10 Dec 2024")
    ax.set_title("The complete EMA system lagged buy-and-hold and cash over the last two years",
                 loc="left", color=INK, fontsize=12.5, pad=24)
    ax.text(0, 1.03, "Growth since 10 December 2024. Equal slices across 210 F&O stocks, 0.30 % round-trip cost, "
            "idle money in the system earns nothing.", transform=ax.transAxes, color=INK2, fontsize=9.5)
    fig.subplots_adjust(left=0.08, right=0.72, top=0.86, bottom=0.08)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


def null_chart():
    s = pd.read_csv(RES / "summary_stocks.csv").set_index("system")
    bh = s.loc["BH", "total"]
    order = ["S1", "S2", "S3", "S4", "S5"]
    names = {"S1": "9/21", "S2": "21/50", "S3": "50/200", "S4": "Complete system", "S5": "Pair chosen by volatility"}
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    for i, k in enumerate(order[::-1]):
        r = s.loc[k]
        ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round")
        ax.plot([r.null_median, r.null_median], [i - 0.22, i + 0.22], color=INK2, lw=1.6)
        ax.plot(r.total, i, "o", ms=8.5, color=C1, mec="white", mew=1.5, zorder=3)
        ax.annotate(f"{r.total:+.1%}  (p = {r.p_null:.2f})", xy=(r.total, i), xytext=(0, 11),
                    textcoords="offset points", ha="center", color=INK, fontsize=9)
    ax.axvline(bh, color=INK, lw=1.0, ls=(0, (4, 3)))
    ax.annotate(f"Buy and hold {bh:+.1%}", xy=(bh, len(order) - 0.45), xytext=(4, 0), textcoords="offset points",
                color=INK, fontsize=9, va="center")
    ax.axvline(0, color=AXIS, lw=0.8)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels([names[k] for k in order[::-1]], color=INK)
    ax.set_ylim(-0.6, len(order) - 0.2)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0%}"))
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.set_xlabel("Total return, 10 Dec 2024 to 9 Dec 2026 (0.30 % cost)")
    fig.text(0.02, 0.945, "Random timing with the same exposure did better than every system", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.885, "Dot: the system. Grey bar: middle 90 % of 457 copies shifted in time, with the same "
             "exposure and trades. Tick: their median.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.2, right=0.97, top=0.8, bottom=0.14)
    fig.savefig(RES / "timing_vs_random.png")
    plt.close(fig)


if __name__ == "__main__":
    growth()
    null_chart()
    print("charts written")
