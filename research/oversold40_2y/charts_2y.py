"""Charts for the 2-year Oversold-40F report. Run after study_2y.py:
    python research/oversold40_2y/charts_2y.py
"""
import sys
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
sys.path.insert(0, str(HERE.parent / "oversold40"))
import core  # noqa: E402

INK, INK2, GRID, AXIS, RANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d4d4d4"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
LAKH = FuncFormatter(lambda v, _: f"₹{v / 1e5:,.1f} L")
PCT = FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}{abs(v):.0%}")
PCT1 = FuncFormatter(lambda v, _: f"{'−' if v < -1e-12 else ''}{abs(v):.1%}")


def rupees(x: float) -> str:
    s = f"{abs(x):.0f}"
    head, tail = s[:-3], s[-3:]
    if head:
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'−' if x < 0 else ''}₹{s}"


def header(fig, title, sub):
    fig.text(0.02, 0.965, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)


def eq(tag):
    return pd.read_csv(RES / f"equity_{tag}.csv", index_col=0, parse_dates=True).equity


def equity_chart():
    main, shadow, nifty = eq("main"), eq("shadow"), eq("nifty")
    cash = 1e6 * 1.06 ** ((main.index - main.index[0]).days / 365.0)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 7.0), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[3, 1.6]))
    lines = [(main, "Oversold-40F (with filter)", C1, 2.0, "-"), (shadow, "Without the filter", C2, 1.4, "-"),
             (nifty, "Nifty 50 buy-and-hold", C3, 1.4, "-"), (pd.Series(cash, index=main.index), "Cash at 6 %", INK2, 1.1,
                                                              (0, (1, 2)))]
    ends = []
    for s, lab, col, lw, ls in lines:
        a1.plot(s.index, s.to_numpy(), color=col, lw=lw, ls=ls, zorder=3 if col == C1 else 2)
        ends.append([s.index[-1], float(s.iloc[-1]), float(s.iloc[-1]), f"{lab}: {rupees(s.iloc[-1])}"])
    a1.axhline(1e6, color=AXIS, lw=0.9, zorder=1)
    ends.sort(key=lambda e: e[1])
    lo, hi = a1.get_ylim()
    gap = (hi - lo) * 0.075
    for i in range(1, len(ends)):
        ends[i][2] = max(ends[i][2], ends[i - 1][2] + gap)
    for x, y, ylab, lab in ends:
        a1.annotate(lab, xy=(x, y), xytext=(x + pd.Timedelta(days=12), ylab), textcoords="data", color=INK,
                    fontsize=8.8, va="center", annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.7, shrinkA=0, shrinkB=2))
    a1.yaxis.set_major_formatter(LAKH)
    a1.grid(axis="y", color=GRID, lw=0.8)
    a1.set_axisbelow(True)
    for s, col, lab in ((main, C1, "Oversold-40F"), (nifty, C3, "Nifty 50")):
        dd = s / s.cummax() - 1
        a2.fill_between(dd.index, dd.to_numpy(), 0, color=col, alpha=0.18 if col == C3 else 0.35, lw=0)
        a2.plot(dd.index, dd.to_numpy(), color=col, lw=1.1)
        if col == C1:
            a2.annotate(f"{lab}: worst −{abs(dd.min()):.1%}", xy=(dd.idxmin(), dd.min()),
                        xytext=(pd.Timestamp("2025-08-25"), -0.105), textcoords="data", color=INK, fontsize=8.5,
                        va="center", arrowprops=dict(arrowstyle="-", color=INK2, lw=0.7, shrinkA=2, shrinkB=1))
        else:
            a2.annotate(f"{lab}: worst −{abs(dd.min()):.1%}", xy=(dd.idxmin(), dd.min()), xytext=(6, -2),
                        textcoords="offset points", color=INK, fontsize=8.5, va="top")
    a2.yaxis.set_major_formatter(PCT)
    a2.set_ylim(min(a2.get_ylim()[0], -0.19), 0.01)
    a2.grid(axis="y", color=GRID, lw=0.8)
    a2.set_axisbelow(True)
    a2.set_title("Drawdown from the previous high", loc="left", color=INK, fontsize=10)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    header(fig, f"₹10 lakh in Oversold-40F, 12 Dec 2024 to 11 Dec 2026: {rupees(main.iloc[-1])} at the end",
           "Daily equity, marked to market at each close, fresh Upstox data. The strategy's idle cash earns 6 % a year,"
           " which is most of its gain;\nwithout that interest it would have ended at ₹10,25,961.")
    fig.subplots_adjust(left=0.09, right=0.70, top=0.82, bottom=0.06, hspace=0.25)
    fig.savefig(RES / "equity_os40.png")
    plt.close(fig)


def exposure_chart():
    d = pd.read_csv(RES / "equity_main.csv", index_col=0, parse_dates=True)
    cfg = core.load_config()
    n = pd.read_parquet(HERE.parent / "data_cache" / "os40_2y" / "nifty.parquet")
    up = core.market_up(n, cfg).reindex(d.index).fillna(False)
    fig, ax = plt.subplots(figsize=(10, 4.4), dpi=200)
    off = ~up.to_numpy()
    starts = np.flatnonzero(off & ~np.r_[False, off[:-1]])
    ends = np.flatnonzero(off & ~np.r_[off[1:], False])
    for s, e in zip(starts, ends):
        ax.axvspan(d.index[s], d.index[e], color=RANGE, alpha=0.55, lw=0, zorder=1)
    ax.fill_between(d.index, d.exposure.to_numpy(), 0, color=C1, alpha=0.25, lw=0, zorder=2, step="post")
    ax.plot(d.index, d.exposure.to_numpy(), color=C1, lw=1.1, zorder=3, drawstyle="steps-post")
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylim(0, 1.0)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    i = d.exposure.idxmax()
    ax.annotate(f"{d.exposure.max():.0%} invested, {int(d.positions.max())} positions ({i:%d %b %Y})",
                xy=(i, d.exposure.max()), xytext=(pd.Timestamp("2025-06-20"), 0.93), textcoords="data", color=INK,
                fontsize=8.5, va="center", ha="right", arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.8, shrinkA=2, shrinkB=2))
    header(fig, f"Share of the account invested: {d.exposure.mean():.0%} on average, the rest in cash",
           "Blue: money in open positions at each close. Grey bands: Nifty below its 200-day average, when the filter"
           f" blocks new entries ({1 - up.mean():.0%} of sessions).")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.81, bottom=0.08)
    fig.savefig(RES / "exposure_os40.png")
    plt.close(fig)


def sp(x, digits=1):
    """Signed percent with a true minus sign."""
    return f"{'−' if x < 0 else '+'}{abs(x):.{digits}%}"


def trades_chart():
    t = pd.read_csv(RES / "trades_main.csv")
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    bins = np.arange(-0.28, 0.14, 0.01)
    r, tm = t[t.why == "exit_rsi"].ret_net, t[t.why != "exit_rsi"].ret_net
    ax.hist([r, tm], bins=bins, stacked=True, color=[C1, C2], edgecolor="white", lw=0.6,
            label=[f"Exit on RSI5 above 50: {len(r)} trades, {(r > 0).mean():.0%} won, mean {sp(r.mean())}",
                   f"Exit after 10 sessions or at the end: {len(tm)} trades, {(tm > 0).mean():.0%} won, mean "
                   f"{sp(tm.mean())}"])
    ax.axvline(0, color=INK, lw=0.8)
    ax.xaxis.set_major_formatter(PCT)
    ax.set_xlabel("Net return of the trade after 0.30 % costs")
    ax.set_ylabel("Trades")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=8.8, labelcolor=INK)
    w = t.nsmallest(2, "ret_net")
    for k, row in enumerate(w.itertuples()):
        ax.annotate(f"{row.sym} {sp(row.ret_net, 0)}", xy=(row.ret_net, 1), xytext=(-4, 14 + 12 * k),
                    textcoords="offset points", ha="left", color=INK2, fontsize=8)
    wins, losses = t[t.pnl_rs > 0], t[t.pnl_rs <= 0]
    header(fig, f"{len(t)} trades: {(t.pnl_rs > 0).mean():.0%} won, but the losers were bigger",
           f"Average win {rupees(wins.pnl_rs.mean())} ({sp(wins.ret_net.mean())}), average loss "
           f"{rupees(losses.pnl_rs.mean())} ({sp(losses.ret_net.mean())}). The losses sit in the time-stop exits: "
           "the rules have no price stop.")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.82, bottom=0.12)
    fig.savefig(RES / "trades_os40.png")
    plt.close(fig)


def monthly_chart():
    m = pd.read_csv(RES / "monthly.csv", index_col=0)
    x = pd.to_datetime(m.index + "-15")
    v = m["40F"].to_numpy()
    fig, ax = plt.subplots(figsize=(10, 4.4), dpi=200)
    ax.bar(x, v, width=20, color=[C1 if y > 0 else C2 for y in v], zorder=3)
    ax.axhline(0, color=INK, lw=0.7)
    ax.axhline(1.06 ** (1 / 12) - 1, color=INK2, lw=0.9, ls=(0, (1, 2)), zorder=2)
    ax.text(x[-1] + pd.Timedelta(days=16), 1.06 ** (1 / 12) - 1, "cash\n6 %", color=INK2, fontsize=8.5, va="center")
    ax.yaxis.set_major_formatter(PCT1)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for i in (int(np.argmin(v)), int(np.argmax(v))):
        ax.annotate(f"{v[i]:+.1%}".replace("-", "−"), xy=(x[i], v[i]), xytext=(0, 4 if v[i] > 0 else -12),
                    textcoords="offset points", ha="center", color=INK, fontsize=8.5)
    pos = (v > 0).sum()
    header(fig, f"Monthly return of Oversold-40F: {pos} of {len(v)} months positive",
           "Blue: month gained; orange: month lost (December 2024 and 2026 are part-months). The dotted line is what "
           "cash earns in a month;\nmost months sit close to it, because the account is mostly in cash.")
    fig.subplots_adjust(left=0.08, right=0.94, top=0.80, bottom=0.08)
    fig.savefig(RES / "monthly_os40.png")
    plt.close(fig)


def main():
    equity_chart()
    exposure_chart()
    trades_chart()
    monthly_chart()


if __name__ == "__main__":
    main()
