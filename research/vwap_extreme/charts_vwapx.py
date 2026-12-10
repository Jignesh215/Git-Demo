"""Charts for the Extreme Distance from VWAP report, from the saved results. Run from the repository root after
study_vwapx.py:  python research/vwap_extreme/charts_vwapx.py
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RES = Path(__file__).resolve().parent / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2 = "#257de0", "#f47230"
RANGE = "#d4d4d4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
ARM = {"B0": "Fade every 2σ stretch", "B1": "+ reversal candle", "B2": "+ volume (the image)"}


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.2), dpi=200)
    for ax, tf, title, cost, step in ((axes[0], "T1", "Intraday, session VWAP", 0.001, 0.0005),
                                      (axes[1], "T2", "Positional, 20-day VWAP", 0.003, 0.0025)):
        rows = [(side, arm) for side in ("long", "short") for arm in ("B0", "B1", "B2")]
        for i, (side, arm) in enumerate(rows[::-1]):
            r = s[(s.tf == tf) & (s.side == side) & (s.arm == arm)].iloc[0]
            if arm == "B2":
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
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(step))
        dec = 2
        ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _, dec=dec: f"{v * 100:+.{dec}f}%"))
        ax.set_title(f"{title} (cost {cost:.2%})", loc="left", color=INK, fontsize=10.5)
        ax.set_xlabel("Return per trade")
    axes[1].set_yticklabels([])
    fig.text(0.02, 0.96, "Fading extreme distance from VWAP lost money in every version", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.905, "Hollow dot: average per trade before costs. Solid dot: after costs, with its 95 % interval.\n"
             "Grey bar: middle 90 % of 1,000 runs of random entries with the same stop and target (their average "
             "after costs).", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.22, right=0.98, top=0.76, bottom=0.12, wspace=0.08)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def win_rate_trap():
    t = pd.read_csv(RES / "trades_B2.csv")
    t = t[(t.tf == "T2") & (t.side == 1)]
    x = np.clip(t.net.to_numpy() * 100, -14.75, 9.75)
    bins = np.arange(-15, 10.5, 0.5)
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    h, e = np.histogram(x, bins=bins)
    for k in range(len(h)):
        ax.bar(e[k], h[k], width=0.5, align="edge", color=C1 if e[k] >= 0 else C2, edgecolor="white", linewidth=1)
    mean, med, win = t.net.mean() * 100, t.net.median() * 100, (t.net > 0).mean()
    top = h.max()
    ax.set_ylim(0, top * 1.22)
    for v, lab, dy in ((med, f"Median trade {med:+.2f} %", 1.13), (mean, f"Average trade {mean:+.2f} %", 0.86)):
        ax.axvline(v, color=INK, lw=1.0, ls=(0, (4, 3)))
        ax.annotate(lab, xy=(v, top * dy), xytext=(6 if v > 0 else -6, 0), textcoords="offset points",
                    ha="left" if v > 0 else "right", va="center", color=INK, fontsize=9.5)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlim(-15, 10)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    ax.set_xlabel("Net return per trade (outer bars collect everything beyond −14.5 % and +9.5 %)")
    ax.set_ylabel("Trades")
    fig.text(0.02, 0.96, f"Positional longs won {win:.0%} of the time and still lost money", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.905, f"{len(t)} trades of the image's setup on a 20-day VWAP, 0.30 % cost. Small wins (blue) to "
             "VWAP; fewer but larger losses (orange) at the stop.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.82, bottom=0.13)
    fig.savefig(RES / "win_rate_trap.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    win_rate_trap()
    print("charts written")
