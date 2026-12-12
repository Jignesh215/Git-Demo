"""Charts for the VWAP + 10 EMA pullback report. Run after study_v10.py."""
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
INK, INK2, GRID, AXIS, RANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d4d4d4"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
PCT = FuncFormatter(lambda v, _: f"{'−' if v < -1e-12 else ''}{abs(v):.0%}")


def sgn(x, d=2, unit=""):
    return f"{'−' if x < 0 else '+'}{abs(x):.{d}f}{unit}"


def rupees(x):
    s = f"{abs(x):.0f}"
    head, tail = s[:-3], s[-3:]
    if head:
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'−' if x < 0 else ''}₹{s}"


def header(fig, title, sub):
    fig.text(0.02, 0.965, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)


def equity_chart():
    e10 = pd.read_csv(RES / "equity_primary.csv", index_col=0, parse_dates=True).equity
    e20 = pd.read_csv(RES / "equity_primary_20k.csv", index_col=0, parse_dates=True).equity
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.6), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[3, 1.5]))
    g10, g20 = e10 / 1e6 - 1, e20 / 2e4 - 1
    a1.plot(g10.index, g10.to_numpy(), color=C1, lw=1.8, label=f"₹10 lakh account: {rupees(e10.iloc[-1])} at the end")
    a1.plot(g20.index, g20.to_numpy(), color=C2, lw=1.4, label=f"₹20,000 account: {rupees(e20.iloc[-1])} at the end")
    a1.axhline(0, color=INK, lw=0.7)
    a1.yaxis.set_major_formatter(PCT)
    a1.set_ylabel("Gain or loss on starting capital")
    a1.grid(axis="y", color=GRID, lw=0.8)
    a1.set_axisbelow(True)
    a1.legend(loc="lower left", frameon=False, fontsize=9, labelcolor=INK)
    for s, col in ((e10, C1), (e20, C2)):
        dd = s / s.cummax().clip(lower=s.iloc[0]) - 1
        a2.plot(dd.index, dd.to_numpy(), color=col, lw=1.1)
    a2.yaxis.set_major_formatter(PCT)
    a2.grid(axis="y", color=GRID, lw=0.8)
    a2.set_axisbelow(True)
    a2.set_title("Drawdown from the previous high", loc="left", color=INK, fontsize=10)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    t = pd.read_csv(RES / "trades_primary.csv")
    header(fig, f"The video's strategy, all rules, January 2022 to December 2026: {len(t)} trades",
           "Upstox 5-minute data, 17 stocks named in the video, 5x intraday margin as described, real charges and "
           "0.02 % slippage.\nBlue: ₹10 lakh. Orange: ₹20,000, the video's title amount (the flat ₹20 brokerage "
           "weighs more on small orders).")
    fig.subplots_adjust(left=0.1, right=0.97, top=0.84, bottom=0.06, hspace=0.25)
    fig.savefig(RES / "equity_v10.png")
    plt.close(fig)


def variants_chart():
    v = pd.read_csv(RES / "summary_variants.csv", index_col=0).T
    v = v.iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 6.0), dpi=200)
    y = np.arange(len(v))
    m = v.mean_net_r.astype(float).to_numpy()
    lo = v.net_r_ci_lo.astype(float).to_numpy()
    hi = v.net_r_ci_hi.astype(float).to_numpy()
    cols = [C1 if n.startswith("A ") else INK2 for n in v.index]
    for yi, a, b, mm, c in zip(y, lo, hi, m, cols):
        ax.plot([a, b], [yi, yi], color=c, lw=2.0, solid_capstyle="round")
        ax.scatter([mm], [yi], s=42, color=c, zorder=3, edgecolor="white", lw=0.8)
        ax.annotate(f"{sgn(mm)} R", xy=(b, yi), xytext=(6, 0), textcoords="offset points", va="center",
                    fontsize=8.3, color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(y, [f"{n}  ({int(float(t))} trades)" for n, t in zip(v.index, v.trades)], fontsize=8.6)
    ax.set_xlabel("Mean net result per trade, in units of the amount risked (R), with 95 % interval")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "Each rule of the video switched off or changed, one at a time",
           "Dot: mean net R per trade after charges and slippage (₹10 lakh account). Line: 95 % interval from "
           "resampling whole days.\nA line crossing zero means that version's edge cannot be told apart from zero.")
    fig.subplots_adjust(left=0.36, right=0.93, top=0.84, bottom=0.09)
    fig.savefig(RES / "variants_v10.png")
    plt.close(fig)


def null_chart():
    null = np.load(RES / "null_means.npy")
    t = pd.read_csv(RES / "trades_primary.csv")
    act = t.net_r.mean()
    fig, ax = plt.subplots(figsize=(10, 4.4), dpi=200)
    ax.hist(null, bins=40, color=RANGE, edgecolor="white", lw=0.6)
    ax.axvline(act, color=C1, lw=2.0)
    ax.annotate(f"The video's entries: {sgn(act)} R", xy=(act, ax.get_ylim()[1] * 0.92), xytext=(6, 0),
                textcoords="offset points", color=INK, fontsize=9)
    ax.axvline(np.percentile(null, 95), color=INK2, lw=0.9, ls=(0, (3, 2)))
    ax.annotate("95th percentile of chance", xy=(np.percentile(null, 95), ax.get_ylim()[1] * 0.75), xytext=(6, 0),
                textcoords="offset points", color=INK2, fontsize=8.5)
    ax.set_xlabel("Mean net R per trade")
    ax.set_ylabel("Random-entry runs")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    pct = (null < act).mean()
    header(fig, f"Against random timing: the video's entries beat {pct:.0%} of 1,000 random-entry runs",
           "Grey: each run enters every trade on a random candle of the same stock, day, direction and VWAP side, "
           "with the same stop distance,\nsize and 2R target. The setup adds value only if the blue line sits beyond "
           "the dashed line.")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.8, bottom=0.12)
    fig.savefig(RES / "null_v10.png")
    plt.close(fig)


def stocks_chart():
    s = pd.read_csv(RES / "by_stock.csv").sort_values("mean_r")
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
    y = np.arange(len(s))
    hl = {"BAJFINANCE", "BAJAJFINSV", "DIXON"}
    for yi, r in zip(y, s.itertuples()):
        c = C2 if r.sym in hl else INK2
        if np.isfinite(r.ci_lo):
            ax.plot([r.ci_lo, r.ci_hi], [yi, yi], color=c, lw=1.8, solid_capstyle="round")
        ax.scatter([r.mean_r], [yi], s=36, color=c, zorder=3, edgecolor="white", lw=0.8)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(y, [f"{r.sym} ({int(r.trades)})" for r in s.itertuples()], fontsize=8.6)
    ax.set_xlabel("Mean net R per trade, with 95 % interval (number of trades in brackets)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "Result by stock (primary rules)",
           "Orange: the stocks the video singles out (Bajaj Finance and Bajaj Finserv as the most consistent, "
           "Dixon as fitting every example).")
    fig.subplots_adjust(left=0.18, right=0.97, top=0.85, bottom=0.09)
    fig.savefig(RES / "stocks_v10.png")
    plt.close(fig)


def gap_chart():
    g = pd.read_csv(RES / "gap_claim.csv")
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    y = np.arange(len(g))[::-1]
    for yi, r in zip(y, g.itertuples()):
        c = INK2 if r.test.startswith("all days") else C1
        ax.plot([r.ci_lo * 100, r.ci_hi * 100], [yi, yi], color=c, lw=2.0, solid_capstyle="round")
        ax.scatter([r.mean * 100], [yi], s=40, color=c, zorder=3, edgecolor="white", lw=0.8)
        ax.annotate(f"{sgn(r.mean * 100, 2, ' %')}, up {r.share_up:.0%} of {r.n:,} days", xy=(r.ci_hi * 100, yi),
                    xytext=(6, 0), textcoords="offset points", va="center", fontsize=8.3, color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(y, g.test, fontsize=8.6)
    ax.set_xlabel("Mean return, % (95 % interval from resampling days)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "Claim V9: after a gap-up or a strong day, does the stock keep going up?",
           "The 17 stocks, January 2022 to December 2026. Grey rows are all days, for comparison.")
    fig.subplots_adjust(left=0.36, right=0.86, top=0.84, bottom=0.12)
    fig.savefig(RES / "gap_v10.png")
    plt.close(fig)


def main():
    equity_chart()
    variants_chart()
    null_chart()
    stocks_chart()
    gap_chart()


if __name__ == "__main__":
    main()
