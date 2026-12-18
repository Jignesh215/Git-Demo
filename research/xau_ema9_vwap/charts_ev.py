"""Charts for the EMA 9 + VWAP gold report. Run after study_ev.py for XAU and MCX."""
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
INK, INK2, GRID, AXIS, RANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d4d4d4"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
NAMES = {"XAU": "XAUUSD (spot gold, Dukascopy bid/ask)", "MCX": "MCX Gold Mini futures (Upstox)"}
RFMT = FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}{abs(v):g}R")


def minus(x, fmt="{:.2f}"):
    s = fmt.format(abs(x))
    return ("−" if x < 0 else "+") + s


def header(fig, title, sub):
    fig.text(0.02, 0.975, title, color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.93, sub, color=INK2, fontsize=9, va="top", linespacing=1.5)


def available():
    return [m for m in ("XAU", "MCX") if (RES / f"{m}_summary.json").exists()]


def cum_chart(markets):
    fig, axes = plt.subplots(len(markets), 1, figsize=(10, 3.6 * len(markets) + 1.2), dpi=200, squeeze=False)
    fig.subplots_adjust(left=0.08, right=0.8, top=0.76 if len(markets) == 1 else 0.81, bottom=0.07, hspace=0.35)
    for ax, m in zip(axes[:, 0], markets):
        t = pd.read_csv(RES / f"{m}_trades_A.csv", parse_dates=["ts_out"])
        if m == "XAU":
            z = pd.read_csv(RES / "XAU_trades_A_zero_cost.csv", parse_dates=["ts_out"])
            xg, gross = z.ts_out, z.R.cumsum()
            glab = "No spread, no\ncommission"
        else:
            xg, gross = t.ts_out, (t.gross / t.risk).cumsum()
            glab = "Before charges"
        net = t.R.cumsum()
        x = t.ts_out
        ax.plot(xg, gross, color=INK2, lw=1.3, ls=(0, (4, 2)))
        ax.plot(x, net, color=C1, lw=2.0)
        ax.axhline(0, color=INK, lw=0.7)
        for xx, y, lab, col in ((xg.iloc[-1], gross.iloc[-1], f"{glab}\n{minus(gross.iloc[-1], '{:.0f}')}R", INK2),
                                (x.iloc[-1], net.iloc[-1], f"After all costs\n{minus(net.iloc[-1], '{:.0f}')}R", C1)):
            ax.annotate(lab, xy=(xx, y), xytext=(8, 0), textcoords="offset points", va="center",
                        fontsize=8.5, color=INK, annotation_clip=False)
        ax.set_title(f"{NAMES[m]}: {len(t):,} trades", fontsize=9.5, color=INK, loc="left")
        ax.yaxis.set_major_formatter(RFMT)
        ax.set_ylabel("Cumulative result per unit risk")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    header(fig, "Before costs the rules hover around zero; costs turn that into a steady loss",
           "Cumulative result in risk units (1R = entry-to-stop distance of each trade). Solid: after all costs.\n"
           "Dashed: XAUUSD on a market with no spread and no commission; MCX before exchange charges, taxes and "
           "brokerage (the 2-tick\nslippage stays in). A line near zero before costs means there is no edge to pay "
           "costs from.")
    fig.savefig(RES / "cum_R.png")
    plt.close(fig)


def variants_chart(markets):
    fig, axes = plt.subplots(1, len(markets), figsize=(5.4 * len(markets) + 0.6, 6.2), dpi=200, squeeze=False,
                             sharey=True)
    fig.subplots_adjust(left=0.26 if len(markets) == 2 else 0.4, right=0.97, top=0.8, bottom=0.1, wspace=0.12)
    for ax, m in zip(axes[0], markets):
        v = pd.read_csv(RES / f"{m}_variants.csv")
        v = v[v.period == "full"].reset_index(drop=True)
        s = json.load(open(RES / f"{m}_summary.json"))
        y = np.arange(len(v))[::-1]
        ax.axvspan(s["null"]["p5"], s["null"]["p95"], color=RANGE, alpha=0.6, lw=0)
        ax.axvline(0, color=INK, lw=0.8)
        for yi, (_, r) in zip(y, v.iterrows()):
            col = C1 if r.code == "A" else INK2
            ax.plot([r.ci_lo, r.ci_hi], [yi, yi], color=col, lw=1.6)
            ax.plot([r.avg_R], [yi], "o", color=col, ms=6, mec="white", mew=1.2)
        ax.set_yticks(y, [f"{r.code}  {r.label}" for _, r in v.iterrows()], fontsize=8.5)
        ax.xaxis.set_major_formatter(RFMT)
        ax.set_xlabel("Average result per trade after costs (95% interval)")
        ax.set_title(NAMES[m], fontsize=9.5, color=INK, loc="left")
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    header(fig, "Every version of the rules loses after costs",
           "Dot: average R per trade; line: 95% interval from resampling whole days. Grey band: where random entries "
           "with the same stops, targets and\ncosts land (5th–95th percentile). Each version changes one thing from "
           "the primary (A).")
    fig.savefig(RES / "variants.png")
    plt.close(fig)


def null_chart(markets):
    fig, axes = plt.subplots(1, len(markets), figsize=(5.2 * len(markets) + 0.6, 4.4), dpi=200, squeeze=False)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.75, bottom=0.14, wspace=0.25)
    for ax, m in zip(axes[0], markets):
        nl = pd.read_csv(RES / f"{m}_null.csv").avg_R
        s = json.load(open(RES / f"{m}_summary.json"))
        ax.hist(nl, bins=40, color=RANGE, edgecolor="white", lw=0.5)
        ax.axvline(s["null"]["actual"], color=C1, lw=2)
        ax.axvline(0, color=INK, lw=0.7)
        ax.text(s["null"]["actual"], ax.get_ylim()[1] * 0.95,
                f" rules: {minus(s['null']['actual'])}R\n beats {100 * s['null']['actual_percentile']:.0f}% of\n random runs",
                color=INK, fontsize=8.5, va="top")
        ax.set_title(NAMES[m], fontsize=9.5, color=INK, loc="left")
        ax.xaxis.set_major_formatter(RFMT)
        ax.set_xlabel("Average R per trade, 1,000 random-entry runs")
        ax.set_ylabel("Runs")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    header(fig, "Random entries with the same stops, targets and costs do about as well as the rules",
           "Each random run replaces every trade with one at a random minute of the same session, in a random "
           "direction, with the same stop distance and 1:2 target.")
    fig.savefig(RES / "null.png")
    plt.close(fig)


def breakdown_chart(m="XAU"):
    s = json.load(open(RES / f"{m}_summary.json"))
    parts = [("window", "Time of day (entry)"), ("risk_bucket", "Stop distance"), ("side_name", "Direction")]
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.6), dpi=200)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.76, bottom=0.22, wspace=0.35)
    for ax, (k, title) in zip(axes, parts):
        d = s["by"][k]
        labels = list(d.keys())
        vals = [d[x]["avg_R"] for x in labels]
        ns = [d[x]["trades"] for x in labels]
        x = np.arange(len(labels))
        ax.bar(x, vals, color=[C1 if v >= 0 else C2 for v in vals], width=0.62)
        ax.axhline(0, color=INK, lw=0.7)
        ax.set_xticks(x, [f"{str(lab).replace(' (', chr(10) + '(')}\nn = {n:,}" for lab, n in zip(labels, ns)],
                      fontsize=7.5)
        ax.yaxis.set_major_formatter(RFMT)
        ax.set_title(title, fontsize=9.5, color=INK, loc="left")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    header(fig, "XAUUSD: no session, stop size or direction where the rules make money after costs",
           "Average R per trade after costs, primary version, 5 Oct to 17 Dec 2026. Only the rare stops wider than "
           "$8 (100 trades) break even.")
    fig.savefig(RES / f"{m}_breakdown.png")
    plt.close(fig)


def main():
    ms = available()
    cum_chart(ms)
    variants_chart(ms)
    null_chart(ms)
    if "XAU" in ms:
        breakdown_chart("XAU")


if __name__ == "__main__":
    main()
