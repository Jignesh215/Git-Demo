"""Charts for the iron condor report. Run after study_ic.py:
    python research/iron_condor/charts_ic.py
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
NAE = HERE.parent / "nifty_alpha_edge" / "results"
INK, INK2, GRID, AXIS, RANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d4d4d4"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
LAKH = FuncFormatter(lambda v, _: f"₹{v / 1e5:,.0f} L")
K = FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}₹{abs(v):,.0f}k")


def rupees(x: float) -> str:
    s = f"{abs(x):,.0f}"
    # Indian grouping: last three digits, then pairs
    head, tail = s.replace(",", "")[:-3], s.replace(",", "")[-3:]
    if head:
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'−' if x < 0 else ''}₹{s}"


def header(fig, title: str, sub: str) -> None:
    fig.text(0.02, 0.965, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)


def equity_chart(S: pd.DataFrame) -> None:
    series = [("primary_real", "Iron condor, real prices", C1, 2.0),
              ("primary_slip", "Iron condor, 0.25 pt slippage", C1, 1.2),
              ("vix_spread", "VIX-direction spread, real prices", C2, 1.6)]
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ends = []
    for tag, lab, col, lw in series:
        if tag == "vix_spread":
            eq = pd.read_csv(NAE / "equity_2y_vix_real.csv", index_col=0, parse_dates=True).equity
        else:
            eq = pd.read_csv(RES / f"equity_{tag}.csv", index_col=0, parse_dates=True).equity
        ls = (0, (4, 2)) if tag == "primary_slip" else "-"
        ax.plot(eq.index, eq.to_numpy(), color=col, lw=lw, ls=ls, zorder=3)
        ends.append([eq.index[-1], float(eq.iloc[-1]), float(eq.iloc[-1]), f"{lab}: {rupees(eq.iloc[-1])}"])
    base = pd.read_csv(RES / "equity_primary_real.csv", index_col=0, parse_dates=True).equity
    cash = 1e6 * 1.065 ** ((base.index - base.index[0]).days / 365.0)
    ax.plot(base.index, cash, color=INK2, lw=1.1, ls=(0, (1, 2)), zorder=2)
    ends.append([base.index[-1], float(cash[-1]), float(cash[-1]), f"Cash at 6.5 %: {rupees(cash[-1])}"])
    ax.axhline(1e6, color=AXIS, lw=0.9, zorder=1)
    # labels at the right end, nudged apart so they do not collide; the line ends stay where they are
    ends.sort(key=lambda e: e[1])
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * 0.06
    for i in range(1, len(ends)):
        ends[i][2] = max(ends[i][2], ends[i - 1][2] + gap)
    for x, y, ylab, lab in ends:
        ax.annotate(lab, xy=(x, y), xytext=(x + pd.Timedelta(days=12), ylab), textcoords="data", color=INK,
                    fontsize=8.8, va="center", annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.7, shrinkA=0, shrinkB=2))
    ax.yaxis.set_major_formatter(LAKH)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    p = S[(S.variant == "primary") & (S.fills == "real prices")].iloc[0]
    header(fig, f"₹10 lakh in the weekly iron condor, {p.trades:.0f} weeks: {rupees(p.final)} at the end",
           "Daily equity, marked to market at each close. Solid blue: fills at the traded price; dashed blue: every "
           "fill 0.25 point worse.\nOrange: the earlier VIX-direction credit spread on the same weeks. Dotted grey: "
           "cash at 6.5 % a year.")
    fig.subplots_adjust(left=0.08, right=0.70, top=0.80, bottom=0.08)
    fig.savefig(RES / "equity_ic.png")
    plt.close(fig)


def weekly_chart() -> None:
    t = pd.read_csv(RES / "trades_primary_real.csv", parse_dates=["d", "exit_t"])
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    win = t.net > 0
    ax.bar(t.d[win], t.net[win] / 1e3, width=4.5, color=C1, label=f"Winning week ({int(win.sum())})")
    ax.bar(t.d[~win], t.net[~win] / 1e3, width=4.5, color=C2, label=f"Losing week ({int((~win).sum())})")
    ax.axhline(0, color=INK, lw=0.7)
    ax.yaxis.set_major_formatter(K)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=INK)
    worst = t.nsmallest(3, "net").sort_values("d")
    prev = None
    for r in worst.itertuples():
        ha, dx = "center", 0
        if prev is not None and (r.d - prev).days < 70:
            ha, dx = "left", 3                       # the earlier neighbour is pushed left below
        nxt = worst[worst.d > r.d].d.min()
        if pd.notna(nxt) and (nxt - r.d).days < 70:
            ha, dx = "right", -3
        ax.annotate(f"{r.d:%d %b %y}", xy=(r.d, r.net / 1e3), xytext=(dx, -11), textcoords="offset points",
                    ha=ha, color=INK2, fontsize=8)
        prev = r.d
    ax.set_ylim(t.net.min() / 1e3 * 1.12, t.net.max() / 1e3 * 1.15)
    lo = t.nsmallest(5, "net").net.sum()
    header(fig, "Net profit or loss of each week (primary run, real prices)",
           f"Bars: one week each, after charges. The five worst weeks lost {rupees(-lo)} together; all "
           f"{int(win.sum())} winning weeks made {rupees(t.net[win].sum())}.")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.83, bottom=0.08)
    fig.savefig(RES / "weekly_ic.png")
    plt.close(fig)


def variants_chart(S: pd.DataFrame) -> None:
    order = ["closer 0.75 SD", "primary", "further 1.25 SD", "stop at 2x credit"]
    names = ["Shorts at 0.75 SD", "Shorts at 1.0 SD\n(primary)", "Shorts at 1.25 SD", "1.0 SD with stop\nat 2× credit"]
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    x = np.arange(len(order))
    wdt = 0.36
    for j, (sname, col, lab) in enumerate((("real prices", C1, "Real prices"),
                                           ("slippage 0.25", C2, "0.25 point slippage per fill"))):
        v = [float(S[(S.variant == o) & (S.fills == sname)].net_pnl.iloc[0]) for o in order]
        xs = x + (j - 0.5) * (wdt + 0.03)
        ax.bar(xs, np.array(v) / 1e3, width=wdt, color=col, label=lab)
        for xi, vi in zip(xs, v):
            ax.annotate(rupees(vi), xy=(xi, vi / 1e3), xytext=(0, 4 if vi >= 0 else -12), textcoords="offset points",
                        ha="center", color=INK, fontsize=8.3)
    ax.axhline(0, color=INK, lw=0.7)
    ax.set_xticks(x, names)
    ax.yaxis.set_major_formatter(K)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    lo_, hi_ = ax.get_ylim()
    ax.set_ylim(lo_ * 1.1, hi_ * 1.12)
    ax.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=INK)
    header(fig, "Net profit over two years for each version of the condor",
           "₹10 lakh, 8 units, 200-point wings, same weeks. Each version was fixed before any result was seen.")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.83, bottom=0.12)
    fig.savefig(RES / "variants_ic.png")
    plt.close(fig)


def payoff_chart() -> None:
    m = pd.read_csv(RES / "primary_moves.csv", parse_dates=["d"])
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    win = m.net > 0
    ax.scatter(m.move_sd[win], m.net[win] / 1e3, s=34, color=C1, edgecolor="white", lw=0.8, zorder=3,
               label="Winning week")
    ax.scatter(m.move_sd[~win], m.net[~win] / 1e3, s=34, color=C2, edgecolor="white", lw=0.8, zorder=3,
               label="Losing week")
    for v in (-1, 1):
        ax.axvline(v, color=INK, lw=0.8, ls=(0, (4, 3)), zorder=1)
    ax.axhline(0, color=AXIS, lw=0.8, zorder=1)
    ymax = ax.get_ylim()[1]
    ax.text(-1, ymax, " short put ", ha="right", va="top", color=INK2, fontsize=8.5)
    ax.text(1, ymax, " short call", ha="left", va="top", color=INK2, fontsize=8.5)
    ax.yaxis.set_major_formatter(K)
    ax.set_xlabel("Nifty's move from entry to exit, in implied standard deviations (VIX-based)")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="lower center", frameon=False, fontsize=9, labelcolor=INK, ncol=2)
    inside = ((m.move_sd.abs() <= 1)).mean()
    header(fig, "Week's net result against how far Nifty moved",
           f"Each dot is one week. Nifty finished within ±1 implied SD in {inside:.0%} of weeks; the dashed lines are "
           "roughly where the short strikes sat\n(strikes were rounded to 50 points, so a few weeks sit slightly off "
           "these lines).")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.80, bottom=0.12)
    fig.savefig(RES / "payoff_ic.png")
    plt.close(fig)


def main() -> None:
    S = pd.read_csv(RES / "summary.csv")
    equity_chart(S)
    weekly_chart()
    variants_chart(S)
    payoff_chart()


if __name__ == "__main__":
    main()
