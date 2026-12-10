"""Charts for the OI + CPR + EMA 20 report, from the saved results. Run from the repository root after
study_oicpr.py:  python research/oi_cpr/charts_oicpr.py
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
C1, C2, C3, C4 = "#257de0", "#f47230", "#00b894", "#f2a600"
RANGE = "#d4d4d4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
ARM = {"C0": "CPR + EMA only", "C1": "+ OI, image's reading", "C1r": "+ OI, opposite reading"}


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), dpi=200, sharey=True)
    rows = [(side, arm) for side in ("long", "short") for arm in ("C0", "C1", "C1r")]
    for ax, mode, title in ((axes[0], "X1", "Exit on a close through EMA 20 (primary)"),
                            (axes[1], "X2", "Exit at R2/S2 target")):
        for i, (side, arm) in enumerate(rows[::-1]):
            r = s[(s.arm == arm) & (s.side == side) & (s["mode"] == mode)]
            if not len(r) or not r.trades.iloc[0]:
                continue
            r = r.iloc[0]
            if arm == "C1" and mode == "X1" and np.isfinite(r.null_p05):
                ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round", zorder=1)
            if np.isfinite(r.ci_lo):
                ax.plot([r.ci_lo, r.ci_hi], [i, i], color=INK2, lw=1.4, zorder=2)
            ax.plot(r.mean_gross, i, "o", ms=7, mfc="white", mec=C1, mew=1.6, zorder=3)
            ax.plot(r.mean_net, i, "o", ms=7.5, color=C1, mec="white", mew=1.2, zorder=4)
            ax.annotate(f"{int(r.trades)} trades", xy=(1.0, i), xycoords=("axes fraction", "data"), xytext=(-2, 9),
                        textcoords="offset points", ha="right", color=INK2, fontsize=8)
        ax.axvline(0, color=INK, lw=0.9)
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([f"{ARM[a]}, {sd}" for sd, a in rows[::-1]], color=INK)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.001))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.1f}%"))
        ax.set_title(title, loc="left", color=INK, fontsize=10.5)
        ax.set_xlabel("Return per trade (cost 0.05 %)")
    fig.text(0.02, 0.96, "OI + CPR + EMA 20 on Nifty: no version has a reliable edge", color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "Hollow dot: average per trade before costs. Solid dot: after costs, with its 95 % interval.\n"
             "Grey bar: middle 90 % of 1,000 runs of random entries on the same side of EMA 20 (their average after "
             "costs).", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.22, right=0.98, top=0.76, bottom=0.12, wspace=0.08)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def growth():
    p = pd.read_csv(RES / "paths.csv", index_col=0, parse_dates=True)
    lines = [("NIFTY", "Nifty 50, buy and hold", C1), ("C0", "CPR + EMA only", C2),
             ("C1r", "+ OI, opposite reading", C3), ("C1", "+ OI, image's reading", C4)]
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
        y = max(v, placed[-1] + 0.03) if placed else v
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
    fig.text(0.02, 0.96, "Trading the setup lost money while Nifty rose", color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "Long and short trades together, exit on a close through EMA 20, 0.05 % cost per round trip, "
             "full position per trade.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.7, top=0.84, bottom=0.08)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


def oi_balance():
    q = pd.read_csv(RES / "posthoc_oi_balance.csv")
    fig, ax = plt.subplots(figsize=(9, 4.6), dpi=200)
    x = np.arange(len(q))
    colors = [C2 if v < 0 else C1 for v in q["mean"]]
    ax.bar(x, q["mean"] * 100, color=colors, width=0.62, edgecolor="white")
    for i, (v, n) in enumerate(zip(q["mean"], q["count"])):
        ax.annotate(f"{v * 100:+.2f}%", xy=(i, v * 100), xytext=(0, 4 if v >= 0 else -12), textcoords="offset points",
                    ha="center", color=INK, fontsize=9)
    lo, hi = q["mean"].min() * 100, q["mean"].max() * 100
    ax.set_ylim(min(lo * 1.35, -0.02), max(hi * 1.6, 0.02))
    ax.axhline(0, color=INK, lw=0.9)
    ax.set_xticks(x)
    ax.set_xticklabels([b.replace(" ", "\n", 1) for b in q["bucket"]], color=INK)
    ax.tick_params(axis="x", length=0)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.02))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.2f}%"))
    ax.set_ylabel("Nifty, 10:35 to 15:15")
    fig.text(0.02, 0.96, "The 10:30 OI balance did not predict the rest of Nifty's day", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.905, "Sessions split into fifths by call OI change minus put OI change at 10:30. Post-hoc check, "
             "not pre-registered.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.1, right=0.97, top=0.82, bottom=0.17)
    fig.savefig(RES / "oi_balance.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    growth()
    oi_balance()
    print("charts written")
