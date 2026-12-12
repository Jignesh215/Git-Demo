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
    ec = pd.read_csv(RES / "equity_primary_compounding.csv", index_col=0, parse_dates=True).equity
    e20 = pd.read_csv(RES / "equity_primary_20k.csv", index_col=0, parse_dates=True).equity
    t = pd.read_csv(RES / "trades_primary.csv", parse_dates=["date"])
    t0 = pd.read_csv(RES / "trades_primary_noslip.csv", parse_dates=["date"])
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 7.2), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[1, 1]))
    a1.plot(ec.index, (ec / 1e6).to_numpy(), color=C1, lw=1.8)
    a1.plot(e20.index, (e20 / 2e4).to_numpy(), color=C2, lw=1.4)
    a1.set_yscale("log")
    a1.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0%}" if v >= 0.01 else f"{v:.2%}".rstrip("0")))
    a1.axhline(1, color=INK, lw=0.7)
    a1.annotate(f"₹10 lakh → {rupees(ec.iloc[-1])}", xy=(ec.index[-1], ec.iloc[-1] / 1e6), xytext=(-8, 10),
                textcoords="offset points", ha="right", color=INK, fontsize=9)
    a1.annotate(f"₹20,000 → {rupees(e20.iloc[-1])}", xy=(e20.index[-1], e20.iloc[-1] / 2e4), xytext=(-8, -14),
                textcoords="offset points", ha="right", color=INK, fontsize=9)
    a1.set_title("Account value as a share of the start, with the video's sizing (5x margin, two positions), "
                 "log scale", loc="left", color=INK, fontsize=9.5)
    a1.grid(axis="y", color=GRID, lw=0.8)
    a1.set_axisbelow(True)
    for df, col, lab, ls in ((t0, C3, "Before slippage and charges", "-"), (t, INK2, "After 0.02 % slippage, before charges",
                                                                         (0, (4, 2))),
                             (t, C2, "After slippage and charges", "-")):
        val = df.gross if lab.startswith("After 0.02") or lab.startswith("Before") else df.net
        cum = val.groupby(df.date).sum().cumsum() / 1e5
        v_end = cum.iloc[-1]
        a2.plot(cum.index, cum.to_numpy(), color=col, lw=1.6, ls=ls,
                label=f"{lab}: {'−' if v_end < 0 else '+'}₹{abs(v_end):,.1f} lakh")
    a2.axhline(0, color=INK, lw=0.7)
    a2.set_ylabel("Cumulative profit, ₹ lakh")
    a2.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}{abs(v):,.0f}"))
    a2.set_title("The same trades at a fixed size (positions sized from ₹10 lakh every day)", loc="left", color=INK,
                 fontsize=9.5)
    a2.legend(loc="lower left", frameon=False, fontsize=8.8, labelcolor=INK)
    a2.grid(axis="y", color=GRID, lw=0.8)
    a2.set_axisbelow(True)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    header(fig, "The video's strategy on Upstox data, March 2022 to December 2026: it lost in every year",
           "17 stocks named in the video, 5-minute candles, all rules. Before costs the setup roughly breaks even; "
           "real charges and 2 basis points of\nslippage turn it into a steady loss, and the 5x-margin sizing "
           "compounds that loss to almost nothing. The ₹20,000 account was\ntoo small to buy even one share after "
           "August 2022.")
    fig.subplots_adjust(left=0.1, right=0.97, top=0.80, bottom=0.06, hspace=0.3)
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
    short = {"N daily screen: previous close >= Rs 200 and volume >= 3 lakh": "N daily screen (₹200, 3 lakh shares)",
             "C no sector filter or breadth sizing": "C no sector filter, no breadth sizing",
             "F stop always at engulfing candle, full size": "F stop at engulfing candle, full size",
             "H skip trades with VWAP over 0.5% away": "H skip if VWAP over 0.5 % away"}
    ax.set_yticks(y, [f"{short.get(n, n)}  ({int(float(t))} trades)" for n, t in zip(v.index, v.trades)],
                  fontsize=8.6)
    ax.set_xlabel("Mean net result per trade, in units of the amount risked (R), with 95 % interval")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "Each rule of the video switched off or changed, one at a time",
           "Dot: mean net R per trade after charges and slippage (₹10 lakh, fixed size). Line: 95 % interval from "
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
    fig.subplots_adjust(left=0.33, right=0.78, top=0.84, bottom=0.12)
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
