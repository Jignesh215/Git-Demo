"""Charts for the Bollinger squeeze report. Run after study_bb.py."""
import json
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
E_SPACE = {"side": ("long", "short", "both"), "n": (10, 15, 20, 25, 30, 40, 50), "L": (50, 100, 125, 250),
           "q": ("0.02", "0.05", "0.1", "0.15", "0.2", "0.3"), "W": (1, 3, 5, 10, 20), "r": (7, 9, 14, 21),
           "theta": (50, 55, 60), "stop": ("1%", "2%", "3%", "5%", "8%", "1ATR", "1.5ATR", "2ATR", "3ATR", "none"),
           "H": (0, 10, 20, 40), "P": (5, 10, 20), "vol": ("0.0", "1.5"), "mkt": (0, 1)}
INK, INK2, GRID, AXIS, RANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d4d4d4"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
LAKH = FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}₹{abs(v):,.0f}L")
PCT = FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}{abs(v):.0f}%")


def pct(x, d=1):
    return f"{'−' if x < 0 else ''}{abs(100 * x):.{d}f}%"


def lakh(x, sign=True):
    return f"{('+' if x >= 0 else '−') if sign else ''}₹{abs(x) / 1e5:,.1f} lakh"


def header(fig, title, sub):
    fig.text(0.02, 0.975, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.935, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)


def spread(ends, gap):
    """Push end labels apart vertically: ends = [[y, label_y, text, color]]."""
    ends.sort(key=lambda e: e[0])
    for _ in range(200):
        moved = False
        for i in range(1, len(ends)):
            if ends[i][1] - ends[i - 1][1] < gap - 1e-9:
                mid = (ends[i][1] + ends[i - 1][1]) / 2
                ends[i - 1][1], ends[i][1] = mid - gap / 2, mid + gap / 2
                moved = True
        if not moved:
            break
    return ends


def equity_chart(res):
    e = pd.read_csv(RES / "equity_OOS.csv", parse_dates=["date"]).set_index("date")
    series = [("best", "Chosen version (in-sample best)", C1, 2.0, "-"),
              ("baseline", "Screenshot rules, literal", C2, 1.6, "-"),
              ("nifty", "Nifty 50 buy-and-hold", C3, 1.6, "-"),
              ("ew", "Every liquid F&O stock, equal weight*", INK2, 1.1, (0, (4, 2)))]
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10, 7.2), dpi=200, sharex=True,
                                  gridspec_kw=dict(height_ratios=[2.2, 1], hspace=0.08))
    fig.subplots_adjust(left=0.08, right=0.74, top=0.84, bottom=0.07)
    start = pd.Timestamp("2018-12-31")
    ends = []
    for key, lab, col, lw, ls in series:
        s = pd.concat([pd.Series([1e6], index=[start]), e[key]])
        ax.plot(s.index, s / 1e5, color=col, lw=lw, ls=ls)
        dd = 100 * (s / s.cummax() - 1)
        if key != "ew":
            ax2.plot(dd.index, dd, color=col, lw=1.3 if key != "best" else 1.6, ls=ls)
        ends.append([s.iloc[-1] / 1e5, s.iloc[-1] / 1e5, f"{lab}\n{lakh(s.iloc[-1] - 1e6)}", col])
    lo, hi = ax.get_ylim()
    for y, ly, text, col in spread(ends, (hi - lo) * 0.13):
        ax.annotate(text, xy=(e.index[-1], y), xytext=(e.index[-1] + pd.Timedelta(days=60), ly),
                    color=INK, fontsize=8.5, va="center", annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.8))
    ax.axhline(10, color=INK, lw=0.7)
    ax.set_ylabel("Account value (₹ lakh)")
    ax.yaxis.set_major_formatter(LAKH)
    ax2.axhline(0, color=INK, lw=0.7)
    ax2.set_ylabel("Fall from peak")
    ax2.yaxis.set_major_formatter(PCT)
    for a in (ax, ax2):
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_axisbelow(True)
    b, n_, bl = res["best"]["OOS"], res["nifty"]["OOS"], res["baseline"]["OOS"]
    header(fig, "Out of sample, 2019 to 11 Dec 2026: the chosen version roughly matches Nifty; the screenshot rules lose",
           f"₹10 lakh at the start of 2019, after 0.30% costs per round trip.  Maximum drawdown: chosen version "
           f"{pct(b['maxdd'])}, screenshot rules {pct(bl['maxdd'])}, Nifty {pct(n_['maxdd'])}.\n"
           "*Context only: today's F&O list held from 2019, no costs. It shows how much the survivor bias of the stock "
           "list lifts any long strategy.")
    fig.savefig(RES / "equity_oos.png")
    plt.close(fig)


def scatter_chart(res):
    d = pd.read_csv(RES / "search.csv")
    d = d[d.id != -1]
    fig, ax = plt.subplots(figsize=(10, 6.4), dpi=200)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.82, bottom=0.1)
    names = {"long": ("Long only", C1), "short": ("Short only", C2), "both": ("Both sides", C3)}
    for side, (lab, col) in names.items():
        g = d[d.side == side]
        ax.scatter(100 * g.IS_cagr, 100 * g.OOS_cagr, s=11, color=col, alpha=0.55, lw=0, label=f"{lab} ({len(g)})")
    ax.axhline(0, color=INK, lw=0.7)
    ax.axvline(0, color=INK, lw=0.7)
    nis, noos = 100 * res["nifty"]["IS"]["cagr"], 100 * res["nifty"]["OOS"]["cagr"]
    ax.axhline(noos, color=INK2, lw=0.9, ls=(0, (4, 2)))
    ax.axvline(nis, color=INK2, lw=0.9, ls=(0, (4, 2)))
    ax.text(ax.get_xlim()[0] + 0.3, noos + 0.5, f"Nifty buy-and-hold, 2019–2026: {noos:.1f}% a year", color=INK2,
            fontsize=8.5)
    ax.text(nis + 0.3, ax.get_ylim()[0] + 1, f"Nifty, 2005–2018:\n{nis:.1f}% a year", color=INK2, fontsize=8.5)
    marks = [("best", "Chosen in-sample best", (-150, 34)), ("baseline", "Screenshot rules", (-120, -46)),
             ("hindsight", "Best with hindsight", (14, 10))]
    for key, lab, off in marks:
        m = res[key]
        x, y = 100 * m["IS"]["cagr"], 100 * m["OOS"]["cagr"]
        ax.scatter([x], [y], s=70, facecolor="none", edgecolor=INK, lw=1.4, zorder=5)
        ax.annotate(f"{lab}\n{pct(x / 100)} → {pct(y / 100)}", xy=(x, y), xytext=off, textcoords="offset points",
                    fontsize=8.5, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.7),
                    bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
    ax.set_xlabel("In-sample CAGR, 2005–2018 (used for choosing)")
    ax.set_ylabel("Out-of-sample CAGR, 2019–2026")
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="upper left", fontsize=9, markerscale=2)
    s = res["search"]
    header(fig, "2,000 random versions: long-only ones made money, short-only ones lost; "
                f"{round(s['beat_nifty_oos_share'] * 2000)} beat Nifty out of sample",
           f"Each dot is one version, from a flat ₹10 lakh in each period after costs. Rank correlation of in-sample "
           f"with out-of-sample CAGR: {s['spearman_is_oos']:.2f}.\nThe in-sample ranking carries over, but it mostly "
           "reflects which side was traded, not the squeeze.")
    fig.savefig(RES / "search_scatter.png")
    plt.close(fig)


def null_chart(res):
    nl = pd.read_csv(RES / "nulls.csv") / 1e5
    bt = pd.read_csv(RES / "bootstrap.csv")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.9), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.76, bottom=0.12, wspace=0.22)
    bins = np.linspace(min(nl.min().min(), -6), max(nl.max().max(), 45), 50)
    for key, lab, col in (("best_preregistered", "Random liquid stocks", C2),
                          ("best_strict", "Random stocks above their 40-day band", C1)):
        a1.hist(nl[key], bins=bins, histtype="step", color=col, lw=1.6, label=lab)
    act = res["best"]["OOS"]["net"] / 1e5
    a1.axvline(act, color=INK, lw=1.4)
    nb, ns = res["nulls"]["best_preregistered"], res["nulls"]["best_strict"]
    a1.text(act + 0.6, a1.get_ylim()[1] * 0.80, f"Chosen version {lakh(act * 1e5)}\nbeats {100 * nb['actual_percentile']:.0f}% "
            f"and {100 * ns['actual_percentile']:.0f}%\nof random runs", fontsize=8.5, color=INK, va="top")
    a1.set_title("Random entries, same days, sizing, stops and exits (500 runs each)", fontsize=9.5, color=INK, loc="left")
    a1.legend(frameon=False, fontsize=8.5, loc="upper right")
    a1.set_xlabel("Net profit 2019–2026 (₹ lakh)")
    a1.xaxis.set_major_formatter(LAKH)
    bins2 = np.linspace(-8, 60, 60)
    a2.hist(np.clip(bt.best_net / 1e5, -8, 60), bins=bins2, histtype="step", color=C1, lw=1.6, label="Chosen version")
    a2.hist(np.clip(bt.baseline_net / 1e5, -8, 60), bins=bins2, histtype="step", color=C2, lw=1.6,
            label="Screenshot rules")
    a2.axvline(0, color=INK, lw=0.8)
    bb, bl = res["bootstrap_best_oos"], res["bootstrap_baseline_oos"]
    a2.set_title("Block bootstrap of daily returns (10,000 paths)", fontsize=9.5, color=INK, loc="left")
    a2.text(0.98, 0.95, f"Chosen version: 5th–95th percentile\n{lakh(bb['net_pct']['5'])} to {lakh(bb['net_pct']['95'])}; "
            f"loss in {100 * bb['prob_loss']:.0f}% of paths\nScreenshot rules: loss in {100 * bl['prob_loss']:.0f}% of paths",
            transform=a2.transAxes, ha="right", va="top", fontsize=8.5, color=INK)
    a2.legend(frameon=False, fontsize=8.5, loc="center right")
    a2.set_xlabel("Net profit 2019–2026 (₹ lakh; paths above ₹60L drawn in the last bin)")
    a2.xaxis.set_major_formatter(LAKH)
    for a in (a1, a2):
        a.set_ylabel("Runs")
        a.grid(axis="y", color=GRID, lw=0.8)
        a.set_axisbelow(True)
    header(fig, "The chosen version's profit is what random entries with the same exits also earn",
           "Left: the squeeze and RSI cross do not pick better stocks than chance. Right: the profit is likely "
           "positive but very uncertain,\nand the screenshot rules lose in most resampled paths.")
    fig.savefig(RES / "nulls_bootstrap.png")
    plt.close(fig)


def params_chart(res):
    p = pd.read_csv(RES / "params.csv", dtype={"value": str})
    show = [("side", "Side"), ("stop", "Stop"), ("n", "Band length n"), ("H", "Max holding (sessions)"),
            ("mkt", "Nifty 200-day filter"), ("vol", "Volume filter"), ("L", "Squeeze lookback L"),
            ("q", "Squeeze quantile q"), ("W", "Squeeze within W days"), ("r", "RSI length"),
            ("theta", "RSI threshold θ"), ("P", "Positions P")]
    fig, axes = plt.subplots(3, 4, figsize=(11, 8.2), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.86, bottom=0.05, hspace=0.55, wspace=0.55)
    for a, (k, title) in zip(axes.flat, show):
        g = p[p.param == k].copy()
        order = [str(x) for x in E_SPACE[k]]
        g["o"] = [order.index(x) for x in g.value]
        g = g.sort_values("o")
        vals = 100 * g.oos_cagr_median.to_numpy()
        labels = g.value.tolist()
        if k == "H":
            labels = ["none" if x == "0" else x for x in labels]
        if k == "mkt":
            labels = ["off" if x == "0" else "on" for x in labels]
        if k == "vol":
            labels = ["off" if float(x) == 0 else "1.5×" for x in labels]
        y = np.arange(len(vals))
        a.barh(y, vals, color=[C1 if v >= 0 else C2 for v in vals], height=0.62)
        a.set_yticks(y, labels, fontsize=8)
        a.axvline(0, color=INK, lw=0.7)
        a.set_title(title, fontsize=9, color=INK, loc="left")
        a.xaxis.set_major_formatter(PCT)
        a.tick_params(axis="x", labelsize=8)
        a.set_xlim(-4.5, 6.5)
        a.set_xticks([-4, -2, 0, 2, 4, 6])
        a.grid(axis="x", color=GRID, lw=0.8)
        a.set_axisbelow(True)
        a.invert_yaxis()
    header(fig, "Median out-of-sample CAGR of the versions that use each setting (2019–2026)",
           f"{p.n.min()} to {p.n.max():,} versions per bar. Nifty buy-and-hold made {100 * res['nifty']['OOS']['cagr']:.1f}% a "
           "year over the same period: no single setting gets its versions near that.\nThe side traded matters most; "
           "the squeeze settings (L, q, W) barely move the median.")
    fig.savefig(RES / "params.png")
    plt.close(fig)


def main():
    res = json.load(open(RES / "study.json"))
    equity_chart(res)
    scatter_chart(res)
    null_chart(res)
    params_chart(res)


if __name__ == "__main__":
    main()
