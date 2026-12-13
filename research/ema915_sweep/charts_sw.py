"""Charts for the 9/15 EMA + liquidity-sweep report. Run after study_sw.py."""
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
K = FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}₹{abs(v):,.0f}k")


def rupees(x):
    s = f"{abs(x):.0f}"
    head, tail = s[:-3], s[-3:]
    if head:
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        s = f"{head},{tail}"
    return f"{'−' if x < 0 else '+'}₹{s}"


def header(fig, title, sub):
    fig.text(0.02, 0.965, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)


def cum_chart():
    series = [("trades_primary.csv", "Screenshot rules, 5-min", C1, 2.0, "-"),
              ("trades_B.csv", "Same rules, 3-min", C3, 1.5, "-"),
              ("trades_F.csv", "Crossover only, no sweep", C2, 1.5, "-"),
              ("trades_G.csv", "No retest wait", INK2, 1.3, (0, (4, 2)))]
    fig, ax = plt.subplots(figsize=(10, 5.0), dpi=200)
    ends = []
    for f, lab, col, lw, ls in series:
        t = pd.read_csv(RES / f, parse_dates=["entry_ts", "day"])
        t = t[~t.missing.astype(bool)] if "missing" in t else t
        cum = t.sort_values("exit_ts").set_index("entry_ts").net.cumsum() / 1e3
        x = pd.concat([pd.Series([0.0], index=[pd.Timestamp("2026-06-12")]), cum])
        x = pd.concat([x, pd.Series([x.iloc[-1]], index=[pd.Timestamp("2026-12-11")])])
        ax.step(x.index, x.to_numpy(), where="post", color=col, lw=lw, ls=ls)
        ends.append([x.index[-1], float(x.iloc[-1]), float(x.iloc[-1]), f"{lab}: {rupees(cum.iloc[-1] * 1e3)}\n({len(t)} trades)"])
    ax.axhline(0, color=INK, lw=0.7)
    ends.sort(key=lambda e: e[1])
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * 0.08
    for _ in range(100):
        moved = False
        for i in range(1, len(ends)):
            if ends[i][2] - ends[i - 1][2] < gap - 1e-9:
                mid = (ends[i][2] + ends[i - 1][2]) / 2
                ends[i - 1][2], ends[i][2] = mid - gap / 2, mid + gap / 2
                moved = True
        if not moved:
            break
    for x, y, ylab, lab in ends:
        ax.annotate(lab, xy=(x, y), xytext=(x + pd.Timedelta(days=6), ylab), textcoords="data", color=INK, fontsize=8.6,
                    va="center", annotation_clip=False, arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.7, shrinkA=0,
                                                                         shrinkB=3))
    ax.yaxis.set_major_formatter(K)
    ax.set_ylabel("Cumulative net profit (₹10 lakh account, 10 lots)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "Nifty ATM options on the screenshot's setup, 12 June to 11 December 2026",
           "Net of Upstox charges and 0.25 point slippage per fill. Only the blue line follows the screenshot exactly; "
           "the others change one rule.")
    fig.subplots_adjust(left=0.1, right=0.72, top=0.84, bottom=0.08)
    fig.savefig(RES / "cumulative_sw.png")
    plt.close(fig)


def trades_chart():
    t = pd.read_csv(RES / "trades_primary.csv", parse_dates=["entry_ts"]).sort_values("entry_ts")
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    col = {"target": C3, "stop": C2, "eod": INK2}
    lab = {"target": "Hit the 1:4 target", "stop": "Stopped out", "eod": "Squared off at 15:15"}
    x = np.arange(len(t))
    for kind in ("target", "stop", "eod"):
        m = (t.kind == kind).to_numpy()
        ax.bar(x[m], t.net.to_numpy()[m] / 1e3, color=col[kind], width=0.7, label=f"{lab[kind]} ({int(m.sum())})")
    ax.axhline(0, color=INK, lw=0.7)
    ax.set_xticks(x, [f"{d:%d %b}\n{'CE' if s == 1 else 'PE'}" for d, s in zip(t.entry_ts, t.side)], fontsize=7.8)
    ax.yaxis.set_major_formatter(K)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=8.8, labelcolor=INK)
    w = (t.net > 0).sum()
    header(fig, f"All {len(t)} trades of the primary rules: {w} winners, {len(t) - w} losers",
           "Net rupees per trade, 10 lots (650 units). Three trades reached the 1:4 target and paid for ten stop-outs; "
           "no setup formed in\nNovember or December 2026.")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.8, bottom=0.14)
    fig.savefig(RES / "trades_sw.png")
    plt.close(fig)


def variants_chart():
    v = pd.read_csv(RES / "summary_variants.csv", index_col=0).T.iloc[::-1]
    fig, ax = plt.subplots(figsize=(10, 5.6), dpi=200)
    y = np.arange(len(v))
    for yi, (name, r) in zip(y, v.iterrows()):
        c = C1 if name.startswith("A ") else INK2
        m, lo, hi = (float(r[k]) / 1e3 for k in ("expectancy", "exp_ci_lo", "exp_ci_hi"))
        ax.plot([lo, hi], [yi, yi], color=c, lw=2.0, solid_capstyle="round")
        ax.scatter([m], [yi], s=40, color=c, zorder=3, edgecolor="white", lw=0.8)
        ax.annotate(f"{rupees(float(r['net_total']))} total", xy=(hi, yi), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=8.2, color=INK)
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(y, [f"{n}  ({int(float(t))})" for n, t in zip(v.index, v.trades)], fontsize=8.5)
    ax.xaxis.set_major_formatter(K)
    ax.set_xlabel("Mean net profit per trade, 10 lots, with 95 % interval (trades in brackets)")
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "Every version's interval crosses zero except the losing 15-minute one",
           "Dot: mean net rupees per trade. Line: 95 % interval from resampling trading days. Too few trades in six "
           "months to separate the setup from luck.")
    fig.subplots_adjust(left=0.37, right=0.88, top=0.84, bottom=0.1)
    fig.savefig(RES / "variants_sw.png")
    plt.close(fig)


def null_chart():
    null = np.load(RES / "null_index_r.npy")
    t = pd.read_csv(RES / "trades_primary.csv")
    act = t.r_idx.mean()
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
    ax.hist(null, bins=40, color=RANGE, edgecolor="white", lw=0.6)
    ax.axvline(act, color=C1, lw=2.0)
    top = ax.get_ylim()[1]
    ax.annotate(f"Setup entries: {act:+.2f} R", xy=(act, top * 0.92), xytext=(6, 0), textcoords="offset points",
                color=INK, fontsize=9)
    p95 = np.percentile(null, 95)
    ax.axvline(p95, color=INK2, lw=0.9, ls=(0, (3, 2)))
    ax.annotate("95th percentile of chance", xy=(p95, top * 0.7), xytext=(6, 0), textcoords="offset points", color=INK2,
                fontsize=8.5)
    ax.set_xlabel("Mean result per trade on the Nifty chart, in R")
    ax.set_ylabel("Random-entry runs")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, f"Random entries on the same days did as well {1 - (null < act).mean():.0%} of the time",
           "Grey: 1,000 runs entering each trade at a random minute (09:30–14:30) of the same day and direction, "
           "same stop distance and 1:4 target.")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.8, bottom=0.13)
    fig.savefig(RES / "null_sw.png")
    plt.close(fig)


def main():
    cum_chart()
    trades_chart()
    variants_chart()
    null_chart()


if __name__ == "__main__":
    main()
