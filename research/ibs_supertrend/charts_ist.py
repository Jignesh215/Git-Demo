"""Charts for the IBS and Supertrend report, from the saved results. Run from the repository root after study_ist.py:
    python research/ibs_supertrend/charts_ist.py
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
UNI = {"NIFTY": "Nifty 50", "BANKNIFTY": "Nifty Bank", "stocks": "210 stocks"}


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    s = s[s["mode"] == "E1"]
    panels = [("IBS, daily (image 1)", [("IBS", "D", u) for u in ("NIFTY", "BANKNIFTY", "stocks")], 0.01),
              ("Supertrend(10, 3) (image 2)", [("ST", "D", u) for u in ("NIFTY", "BANKNIFTY", "stocks")] +
               [("ST", "W", "stocks")], 0.05)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.0), dpi=200, gridspec_kw=dict(width_ratios=[1, 1.15]))
    for ax, (title, rows, step) in zip(axes, panels):
        rows = rows[::-1]
        for i, (strat, tf, uv) in enumerate(rows):
            r = s[(s.strat == strat) & (s.tf == tf) & (s.universe == uv)].iloc[0]
            ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round", zorder=1)
            ax.plot([r.ci_lo, r.ci_hi], [i, i], color=INK2, lw=1.4, zorder=2)
            ax.plot(r.mean_net, i, "o", ms=7.5, color=C1, mec="white", mew=1.2, zorder=4)
        ax.axvline(0, color=INK, lw=0.9)
        ax.set_yticks(range(len(rows)))
        labels = []
        for st, tf, u in rows:
            n = int(s[(s.strat == st) & (s.tf == tf) & (s.universe == u)].trades.iloc[0])
            when = "" if st == "IBS" else (", weekly" if tf == "W" else ", daily")
            labels.append(f"{UNI[u]}{when} ({n:,} trades)")
        ax.set_yticklabels(labels, color=INK)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(step))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.0f}%"))
        ax.set_title(title, loc="left", color=INK, fontsize=10.5)
        ax.set_xlabel("Return per trade after costs (fills at the close)")
    fig.text(0.02, 0.965, "Neither beats random timing: IBS slightly ahead, Supertrend well behind", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.91, "Dot: average per trade after costs, with its 95 % interval (calendar months resampled). Grey bar: "
             "middle 90 % of 1,000 runs\nof entries on random days of the same instrument, each held as long as a real "
             "trade.", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.18, right=0.98, top=0.79, bottom=0.12, wspace=0.72)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def growth():
    p = pd.read_csv(RES / "paths.csv", index_col=0, parse_dates=True)
    start = p.index[0] - pd.Timedelta(days=1)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.0), dpi=200)
    for ax, uv in zip(axes, ("NIFTY", "stocks")):
        lines = [(f"BH_{uv}", "Buy and hold", INK2, (0, (4, 2))), (f"IBS_D_{uv}", "IBS", C1, "-"),
                 (f"ST_D_{uv}", "Supertrend daily", C2, "-"), (f"ST_W_{uv}", "Supertrend weekly", C3, "-")]
        for col, label, color, ls in lines:
            y = pd.concat([pd.Series([1.0], index=[start]), p[col]])
            ax.plot(y.index, y.values, color=color, lw=1.7, ls=ls, label=f"{label}  {y.iloc[-1] - 1:+.1%}")
        if uv == "NIFTY":
            ax.set_ylim(0.87, 1.24)  # room for the legend above the lines
        leg = ax.legend(loc="upper left", frameon=False, fontsize=9, handlelength=2.2)
        for t in leg.get_texts():
            t.set_color(INK)
        ax.axhline(1.0, color=AXIS, lw=0.8)
        ax.set_xlim(start, p.index[-1])
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v - 1:+.0%}"))
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
        ax.set_title("Nifty 50 (fully invested in a trade)" if uv == "NIFTY" else "210 F&O stocks (equal slices)",
                     loc="left", color=INK, fontsize=10.5)
    fig.text(0.02, 0.96, "Smaller drawdowns, smaller gains: about what the time out of the market explains", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "After costs, fills at the signal close. Idle money earns nothing. Time in the market: IBS 38 % "
             "(Nifty) and 48 % (stocks); Supertrend 41-58 %.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.07, right=0.98, top=0.8, bottom=0.09, wspace=0.18)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    growth()
    print("charts written")
