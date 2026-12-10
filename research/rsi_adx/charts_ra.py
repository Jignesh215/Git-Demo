"""Charts for the RSI & ADX report, from the saved results. Run from the repository root after study_ra.py and
posthoc_ra.py:  python research/rsi_adx/charts_ra.py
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
ARM = {("short", "R0"): "Short: ADX crosses below 25", ("short", "R1"): "Short: + RSI below 70 (the image)",
       ("short", "R2"): "Short: + RSI was above 70 (chart)", ("long", "R0"): "Long: ADX crosses below 25",
       ("long", "R1"): "Long: + RSI above 30", ("long", "R2"): "Long: + RSI was below 30"}


def pct_fmt(d):
    return matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.{d}f}%")


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    s = s[(s["mode"] == "X1") & (s.universe == "stocks")]
    rows = [(side, arm) for side in ("short", "long") for arm in ("R0", "R1", "R2")][::-1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.7), dpi=200, sharey=True)
    for ax, tf, title, step, lim in ((axes[0], "T1", "Daily candles, 210 stocks", 0.0025, (-0.0105, 0.003)),
                                     (axes[1], "T2", "Hourly candles, 40 stocks", 0.0005, (-0.0024, 0.0003))):
        for i, (side, arm) in enumerate(rows):
            r = s[(s.tf == tf) & (s.side == side) & (s.arm == arm)].iloc[0]
            if arm == "R1":
                ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round", zorder=1)
            ax.plot([r.ci_lo, r.ci_hi], [i, i], color=INK2, lw=1.4, zorder=2)
            ax.plot(r.mean_gross, i, "o", ms=7, mfc="white", mec=C1, mew=1.6, zorder=3)
            ax.plot(r.mean_net, i, "o", ms=7.5, color=C1, mec="white", mew=1.2, zorder=4)
        ax.axvline(0, color=INK, lw=0.9)
        ax.axvline(-0.001, color=AXIS, lw=0.9, ls=(0, (3, 3)))
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([ARM[k] for k in rows], color=INK)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.set_xlim(*lim)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(step))
        ax.xaxis.set_major_formatter(pct_fmt(2))
        ax.set_title(title, loc="left", color=INK, fontsize=10.5)
        ax.set_xlabel("Return per trade (exit X1: stop or 2R target)")
    fig.text(0.02, 0.96, "Every version loses after costs, and the image's rule did no better than random entries",
             color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "Hollow dot: average per trade before costs. Solid dot: after costs, with its 95 % interval "
             "(calendar months resampled).\nGrey bar: middle 90 % of 1,000 runs of random entries with the same stop "
             "and target distances (after costs).\nDashed line: -0.10 %, the cost: a trade that makes zero before "
             "costs ends there.", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.235, right=0.975, top=0.75, bottom=0.11, wspace=0.08)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def growth():
    p = pd.read_csv(RES / "paths.csv", index_col=0, parse_dates=True)
    start = p.index[0] - pd.Timedelta(days=1)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.0), dpi=200, sharey=True)
    for ax, tf, bh, title in ((axes[0], "T1", "BH_210", "Daily candles, 210 stocks"),
                              (axes[1], "T2", "BH_40", "Hourly candles, 40 stocks")):
        lines = [(bh, "Buy and hold", INK2, (0, (4, 2))), (f"{tf}_stocks_short", "Short (the image)", C1, "-"),
                 (f"{tf}_stocks_long", "Long mirror", C2, "-")]
        ends = []
        for col, label, color, ls in lines:
            y = pd.concat([pd.Series([1.0], index=[start]), p[col]])
            ax.plot(y.index, y.values, color=color, lw=1.8, ls=ls)
            ends.append((y.iloc[-1], label, color))
        ends.sort()
        placed = []
        for v, label, color in ends:
            y = max(v, placed[-1] + 0.055) if placed else v
            placed.append(y)
            ax.annotate(f"{label}\n{v - 1:+.1%}", xy=(p.index[-1], v), xytext=(p.index[-1] + pd.Timedelta(days=15), y),
                        va="center", ha="left", color=INK, fontsize=9, annotation_clip=False, linespacing=1.2,
                        arrowprops=dict(arrowstyle="-", color=color, lw=1.0, shrinkA=0, shrinkB=0))
        ax.axhline(1.0, color=AXIS, lw=0.8)
        ax.set_xlim(start, p.index[-1])
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v - 1:+.0%}"))
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.set_title(title, loc="left", color=INK, fontsize=10.5)
    axes[0].set_ylabel("Return since 10 Dec 2024")
    fig.text(0.02, 0.96, "Small losses, because the money was in a trade only 3-5 % of the time", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "R1 entries, exit X1, an equal slice per stock that is never rebalanced; daily trades are "
             "marked at each close. Buy and hold: the same stocks, 0.30 % cost.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.87, top=0.8, bottom=0.09, wspace=0.42)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


def adx_by_move():
    u = pd.read_csv(RES / "posthoc_adx_by_move.csv")
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    x = np.arange(len(u))
    ax.bar(x, u.median_adx, width=0.62, color=C1, zorder=2)
    ax.axhline(25, color=INK, lw=0.9, ls=(0, (3, 3)), zorder=3)
    for i, v in zip(x, u.median_adx):
        ax.text(i, v + 0.5, f"{v:.0f}", ha="center", va="bottom", color=INK, fontsize=9.5, zorder=4,
                bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none"))
    ax.text(3.5, 25.5, "ADX 25, the image's threshold", ha="center", va="bottom", color=INK2, fontsize=9)
    ax.set_xticks(x)
    ax.set_xticklabels(u.bucket, color=INK)
    ax.tick_params(axis="x", length=0)
    ax.set_xlabel("The stock's move over the previous 20 trading days")
    ax.set_ylabel("Median ADX(14)")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylim(0, 37)
    fig.text(0.02, 0.96, "ADX is highest after the biggest falls, not lowest as the image draws it", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.9, f"210 stocks, every day from 10 Dec 2024 to 9 Dec 2026 ({u.days.sum():,} stock-days). ADX "
             "measures trend strength in either direction.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.14)
    fig.savefig(RES / "adx_by_move.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    growth()
    adx_by_move()
    print("charts written")
