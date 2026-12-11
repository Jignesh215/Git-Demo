"""Charts for the Nifty Alpha Edge benchmark report, from the saved results. Run after study_nae.py:
    python research/nifty_alpha_edge/charts_nae.py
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
ARMS = [("B", "Always bearish (bear call spread)", C1), ("V", "VIX rule (bearish below 12.5)", C3),
        ("L", "Always bullish (bull put spread)", C2)]
LAKH = 1e5


def lakh(v, _=None):
    """Axis ticks: whole lakh, minus sign before the rupee sign."""
    return f"{'−' if v < 0 else ''}₹{abs(v) / LAKH:,.0f} L"


def lakh1(v):
    """Labels: one decimal."""
    return f"{'−' if v < 0 else ''}₹{abs(v) / LAKH:,.1f} L"


def equity(window: str, title: str, sub: str, fname: str) -> None:
    band = pd.read_csv(RES / f"null_band_{window}.csv", parse_dates=["d"])
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
    ax.fill_between(band.d, 1e6 + band.p05, 1e6 + band.p95, step="post", color=RANGE, alpha=0.55, lw=0, zorder=1)
    ax.plot(band.d, 1e6 + band.p50, drawstyle="steps-post", color=INK2, lw=1.0, ls=(0, (3, 2)), zorder=2)
    ax.axhline(1e6, color=AXIS, lw=0.9, zorder=0)
    ends = []
    for arm, lab, col in ARMS:
        eq = pd.read_csv(RES / f"equity_{window}_{arm}.csv", index_col=0, parse_dates=True).iloc[:, 0]
        ax.plot(eq.index, eq.to_numpy(), color=col, lw=1.6 if arm == "V" else 2.4, zorder=4 if arm == "V" else 3,
                label=lab)
        ends.append((eq.iloc[-1], lab.split(" (")[0], col, eq.index[-1]))
        if (eq < 0).any():
            d0 = eq[eq < 0].index.min()
            ax.annotate(f"Below ₹0 from {d0:%-d %b %Y}: a real account\nwould have been stopped there",
                        xy=(d0, 0), xytext=(-150, -38), textcoords="offset points", color=INK, fontsize=8.5,
                        arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    lo = min(e[0] for e in ends)
    if lo < 0:
        ax.axhline(0, color=INK, lw=0.8, zorder=0)
    # direct labels at line ends, nudged apart
    ends.sort(key=lambda e: e[0])
    span = ax.get_ylim()[1] - ax.get_ylim()[0]
    placed = []
    for v, lab, col, x in ends:
        y = v
        for p in placed:
            if abs(y - p) < 0.06 * span:
                y = p + 0.06 * span
        placed.append(y)
        ax.annotate(f"{lab}  {lakh1(v)}", xy=(x, v), xytext=(8, (y - v) / span * 330), textcoords="offset points",
                    color=INK, fontsize=9, va="center")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lakh))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    fig.text(0.02, 0.965, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.915, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.09, right=0.80, top=0.80, bottom=0.08)
    fig.savefig(RES / fname)
    plt.close(fig)


def skill() -> None:
    sk = pd.read_csv(RES / "skill.csv")
    sk = sk[sk.window == "W2"]
    ctx = pd.read_csv(RES / "context.csv").set_index("window")
    cash = 1e6 * ctx.loc["W2", "cash_ret"]
    acc = pd.read_csv(RES / "accuracy.csv")
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=200)
    x = sk.p.to_numpy() * 100
    ax.fill_between(x, sk.total_p05, sk.total_p95, color=RANGE, alpha=0.6, lw=0)
    ax.plot(x, sk.total_p50, color=INK, lw=1.8, marker="o", ms=5)
    ax.axhline(0, color=INK, lw=0.8)
    ax.axhline(cash, color=AXIS, lw=1.0, ls=(0, (4, 3)))
    ax.text(70.8, cash, f"cash at 6.5 % a year\n({lakh1(cash)} over the period)", color=INK2, fontsize=8.5,
            va="center")
    offsets = {"B": ((-12, 10), "right", "bottom"), "V": ((12, -6), "left", "top"), "L": ((12, 6), "left", "bottom")}
    for arm, lab, col in ARMS:
        r = acc[(acc.window == "W2") & (acc.arm == arm)].iloc[0]
        ax.plot(r.accuracy * 100, r.net, "o", ms=9, color=col, mec="white", mew=1.4, zorder=5)
        off, ha, va = offsets[arm]
        ax.annotate(f"{lab.split(' (')[0]}\n{r.accuracy:.1%} right, {lakh1(r.net)}", xy=(r.accuracy * 100, r.net),
                    xytext=off, textcoords="offset points", color=INK, fontsize=8.5, ha=ha, va=va)
    ax.set_xlim(45, 76)
    ax.set_ylim(-12 * LAKH, 20 * LAKH)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f} %"))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lakh))
    ax.set_xlabel("Share of weeks in which the signal picks the side that did better")
    ax.set_ylabel("Net profit over the 2 years")
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.965, "A signal must be right about 6 weeks in 10 to make this trade worth it", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.915, "Black line: median of 1,000 runs at each accuracy; grey band: middle 90 % of runs. "
             "Dots: the three simple rules tested,\nat their actual accuracy and result. Same 102 weeks, ₹10 lakh, "
             "8 units, all costs.", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.10, right=0.86, top=0.82, bottom=0.11)
    fig.savefig(RES / "skill_curve.png")
    plt.close(fig)


def weekly() -> None:
    s = pd.read_csv(RES / "selected_trades.csv", parse_dates=["d", "exit_t"])
    s = s[s.window == "W2"]
    fig, axes = plt.subplots(3, 1, figsize=(10, 7.4), dpi=200, sharex=True, sharey=True)
    for ax, (arm, lab, col) in zip(axes, ARMS):
        g = s[s.arm == arm]
        ax.axvspan(pd.Timestamp("2026-06-08"), pd.Timestamp("2026-12-10"), color=RANGE, alpha=0.25, lw=0)
        ax.bar(g.d, g.net / 1e3, width=5, color=col, lw=0)
        ax.axhline(0, color=INK, lw=0.7)
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _: f"{'−' if v < 0 else ''}₹{abs(v):,.0f}k"))
        wins = (g.net > 0).mean()
        ax.set_title(f"{lab}: won {wins:.0%} of weeks, average win ₹{g.net[g.net > 0].mean() / 1e3:,.0f}k, "
                     f"average loss ₹{-g.net[g.net <= 0].mean() / 1e3:,.0f}k", loc="left", color=INK, fontsize=10)
    axes[-1].xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    for ax in axes:
        ax.text(pd.Timestamp("2026-09-08"), ax.get_ylim()[1], "last 6 months", color=INK2, fontsize=8, ha="center",
                va="bottom", clip_on=False)
    fig.text(0.02, 0.985, "Net profit or loss each week, 2 years (₹ thousand, ₹10 lakh account, 8 units)", color=INK,
             fontsize=12.5, va="top")
    fig.subplots_adjust(left=0.09, right=0.98, top=0.90, bottom=0.05, hspace=0.35)
    fig.savefig(RES / "weekly_pnl.png")
    plt.close(fig)


def main() -> None:
    equity("W2", "2 years from ₹10 lakh: always bearish and the VIX rule gained about half; always bullish lost everything",
           "Daily marked-to-market equity, after charges and slippage (0.25 point per leg per fill). Grey band: middle "
           "90 % of 1,000 runs with a\nrandom direction each week; dashed line: their median. 102 weeks, 26 Dec 2024 to "
           "8 Dec 2026.", "equity_W2.png")
    equity("W6", "Last 6 months from ₹10 lakh: the VIX rule +59 %, always bullish +23 %, always bearish −23 %",
           "Same rules and costs, starting fresh with ₹10 lakh on 10 June 2026. 26 weeks to 8 Dec 2026: too few "
           "to tell skill from luck.", "equity_W6.png")
    skill()
    weekly()


if __name__ == "__main__":
    main()
