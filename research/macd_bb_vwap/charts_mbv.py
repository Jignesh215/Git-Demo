"""Charts for the MACD + Bollinger + VWAP report, from the saved results. Run from the repository root after
study_mbv.py:  python research/macd_bb_vwap/charts_mbv.py
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RES = Path(__file__).resolve().parent / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
RANGE = "#d4d4d4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
ARM = {"A0": "MACD crossover only", "A1": "MACD + VWAP", "A2": "MACD + middle band", "A3": "All three (the image)"}


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    s = s[s["mode"] == "X1"]
    rows = [(side, arm) for side in ("long", "short") for arm in ("A0", "A1", "A2", "A3")]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), dpi=200, sharey=True)
    for ax, uv, title in ((axes[0], "stocks", "40 large caps (cost 0.10 %)"),
                          (axes[1], "futures", "Nifty and Bank Nifty futures (cost 0.05 %)")):
        for i, (side, arm) in enumerate(rows[::-1]):
            r = s[(s.universe == uv) & (s.side == side) & (s.arm == arm)].iloc[0]
            if arm == "A3":
                ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round", zorder=1)
            ax.plot([r.ci_lo, r.ci_hi], [i, i], color=INK2, lw=1.4, zorder=2)
            ax.plot(r.mean_gross, i, "o", ms=7, mfc="white", mec=C1, mew=1.6, zorder=3)
            ax.plot(r.mean_net, i, "o", ms=7.5, color=C1, mec="white", mew=1.2, zorder=4)
        ax.axvline(0, color=INK, lw=0.9)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([f"{ARM[a]}, {sd}" for sd, a in rows[::-1]], color=INK)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.0005 if uv == "stocks" else 0.0002))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.2f}%"))
        ax.set_title(title, loc="left", color=INK, fontsize=10.5)
        ax.set_xlabel("Return per trade (the image's exit)")
    fig.text(0.02, 0.96, "Every combination earns about zero before costs", color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "Hollow dot: average per trade before costs. Solid dot: after costs, with its 95 % interval.\n"
             "Grey bar: middle 90 % of 1,000 runs of random entries already above VWAP and the middle band (their "
             "average after costs).", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.22, right=0.98, top=0.78, bottom=0.11, wspace=0.08)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def growth():
    p = pd.read_csv(RES / "paths.csv", index_col=0, parse_dates=True)
    lines = [("NIFTY_FUT_BH", "Nifty futures, buy and hold", C1), ("futures_short", "Index futures, short", C2),
             ("futures_long", "Index futures, long", C3), ("stocks_long", "Stocks, long", C4),
             ("stocks_short", "Stocks, short", C5)]
    start = p.index[0] - pd.Timedelta(days=1)
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ends = []
    for col, label, color in lines:
        y = pd.concat([pd.Series([1.0], index=[start]), p[col]])
        ax.plot(y.index, y.values, color=color, lw=1.8)
        ends.append((y.iloc[-1], label, color))
    ends.sort()
    placed = []
    for v, label, color in ends:
        y = max(v, placed[-1] + 0.04) if placed else v
        placed.append(y)
        ax.annotate(f"{label}  {v - 1:+.1%}", xy=(p.index[-1], v), xytext=(p.index[-1] + pd.Timedelta(days=12), y),
                    va="center", ha="left", color=INK, fontsize=9.5, annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=color, lw=1.0, shrinkA=0, shrinkB=0))
    ax.axhline(1.0, color=AXIS, lw=0.8)
    ax.set_xlim(start, p.index[-1])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v - 1:+.0%}"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_ylabel("Return since 10 Dec 2024")
    fig.text(0.02, 0.96, "About one trade a day per instrument turned zero edge into steady losses", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "The image's full setup and exits, equal slices per instrument, full position per trade, "
             "flat every day by 15:15.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.7, top=0.84, bottom=0.08)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    growth()
    print("charts written")
