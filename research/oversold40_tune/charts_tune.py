"""Charts for the tuning report. Run after study_tune.py:
    python research/oversold40_tune/charts_tune.py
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
INK, INK2, GRID, AXIS, RANGE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#d4d4d4"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
PCT = FuncFormatter(lambda v, _: f"{'−' if v < -1e-12 else ''}{abs(v):.0%}")
LAKH = FuncFormatter(lambda v, _: f"₹{v / 1e5:,.1f} L")


def sp(x, d=1):
    return f"{'−' if x < 0 else '+'}{abs(x):.{d}%}"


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


def short(win):
    a, b = win.split(" to ")
    a, b = pd.Timestamp(a), pd.Timestamp(b)
    if a.month == 12:
        return f"{a:%b %Y} –\n{b:%b %Y}"
    return f"{a.year}–{str(b.year)[2:]}" if b.month == 12 and b.day >= 30 else f"{a.year} –\n{b:%d %b %Y}"


def walkforward_chart():
    w = pd.read_csv(RES / "walkforward.csv")
    w = w[w.rule == "profit"].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    x = np.arange(len(w))
    wd = 0.36
    ax.bar(x - 0.19, w.test_excess, width=wd, color=C2, label="Setting picked on the years before (max profit)")
    ax.bar(x + 0.19, w.frozen_test_excess, width=wd, color=C1, label="Frozen Oversold-40F settings")
    ax.scatter(x, w.median_test_excess, marker="_", s=420, color=INK, lw=1.6, zorder=4,
               label="Median of all 5,760 settings")
    ax.axhline(0, color=INK, lw=0.7)
    ax.set_xticks(x, [short(s) for s in w.window], fontsize=8.6)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_ylabel("Return over 6 % cash, a year")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=8.8, labelcolor=INK, ncol=1)
    beat = int((w.test_excess > w.frozen_test_excess).sum())
    header(fig, f"Tuning in advance beat the frozen settings in {beat} of {len(w)} later periods",
           "Each pair: a two-year period the setting never saw. Orange: the most profitable setting (drawdown better "
           "than −20 %) on all years\nbefore that period. Blue: the frozen settings. The last pair is your window.")
    fig.subplots_adjust(left=0.09, right=0.98, top=0.81, bottom=0.14)
    fig.savefig(RES / "walkforward_tune.png")
    plt.close(fig)


def scatter_chart():
    s = pd.read_csv(RES / "grid_window_stats.csv", index_col=0)
    c = pd.read_csv(RES / "candidates_summary.csv", index_col=0)
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=200)
    ax.scatter(s.train_excess, s.last2_excess, s=5, color=RANGE, lw=0, zorder=1, label="One of 5,760 settings")
    marks = [("Frozen Oversold-40F", C1, "o"), ("Tuned to 11 Dec 2024 (max profit, drawdown cap)", C2, "D"),
             ("Hindsight best on the last 2 years", C3, "s"),
             ("Tuned on all data to 11 Dec 2026 (max profit, drawdown cap)", INK, "^")]
    for name, col, mk in marks:
        i = int(float(c.loc["idx", name]))
        ax.scatter(s.train_excess[i], s.last2_excess[i], s=70, color=col, marker=mk, edgecolor="white", lw=1.2,
                   zorder=4, label=name.replace(" (max profit, drawdown cap)", ""))
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.axvline(0, color=AXIS, lw=0.8)
    ax.xaxis.set_major_formatter(PCT)
    ax.yaxis.set_major_formatter(PCT)
    ax.set_xlabel("Return over cash a year, 2005 to 11 Dec 2024 (where settings would be chosen)")
    ax.set_ylabel("Return over cash a year,\n12 Dec 2024 – 11 Dec 2026")
    ax.grid(color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", frameon=False, fontsize=8.5, labelcolor=INK, markerscale=1.0)
    r = np.corrcoef(s.train_excess, s.last2_excess)[0, 1]
    top = s[s.train_excess >= s.train_excess.quantile(0.9)]
    rt = top.train_excess.rank().corr(top.last2_excess.rank())
    header(fig, "Poor settings stayed poor, but among the best ones the order did not carry over",
           f"Each grey dot is one setting. Correlation across all settings: {r:+.2f}. Among the 10 % best before "
           f"December 2024 it falls to {rt:+.2f},\nand {(top.last2_excess < 0).mean():.0%} of them earned less than "
           "cash in the next two years.")
    fig.subplots_adjust(left=0.11, right=0.97, top=0.82, bottom=0.11)
    fig.savefig(RES / "scatter_tune.png")
    plt.close(fig)


NAMES = {"L": "RSI length", "E": "Entry: RSI below", "X": "Exit: RSI above", "T": "Time stop (sessions)",
         "M": "Stock trend SMA", "F": "Market filter", "P": "Positions (size each)", "K": "Price stop"}


def inputs_chart():
    e = pd.read_csv(RES / "input_effects.csv")
    fig, axes = plt.subplots(2, 4, figsize=(11, 6.0), dpi=200, sharey=True)
    for ax, (col, g) in zip(axes.ravel(), e.groupby("input", sort=False)):
        g = g.reset_index(drop=True)
        labs = []
        for v in g.value:
            if col == "F":
                labs.append("on" if str(v) in ("True", "1", "1.0") else "off")
            elif col == "P":
                labs.append(f"{int(float(v))} × {100 / float(v):.1f}%")
            elif col == "K":
                labs.append("none" if float(v) == 0 else "10 %")
            else:
                labs.append(f"{int(float(v))}")
        x = np.arange(len(g))
        ax.bar(x - 0.2, g.train_excess, width=0.38, color=C1, label="2005 – 11 Dec 2024")
        ax.bar(x + 0.2, g.last2_excess, width=0.38, color=C2, label="Last 2 years")
        ax.axhline(0, color=INK, lw=0.6)
        ax.set_xticks(x, labs, fontsize=8)
        ax.set_title(NAMES[col], loc="left", color=INK, fontsize=9.5)
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{'−' if v < -1e-12 else ''}{abs(v):.1%}"))
        ax.grid(axis="y", color=GRID, lw=0.7)
        ax.set_axisbelow(True)
    h, l_ = axes[0, 0].get_legend_handles_labels()
    fig.legend(h, l_, loc="upper right", bbox_to_anchor=(0.985, 0.925), frameon=False, fontsize=8.5, labelcolor=INK,
               ncol=2)
    header(fig, "Which inputs matter: average return over cash a year of all settings sharing each value",
           "Where blue and orange disagree, the input's earlier advantage did not carry over.")
    fig.subplots_adjust(left=0.07, right=0.98, top=0.83, bottom=0.07, hspace=0.42, wspace=0.12)
    fig.savefig(RES / "inputs_tune.png")
    plt.close(fig)


def equity_chart():
    c = pd.read_csv(RES / "candidates_summary.csv", index_col=0)
    series = [("frozen", "Frozen Oversold-40F", C1, 2.0, "-"),
              ("wf", "Tuned to Dec 2024 (max profit)", C2, 1.7, "-"),
              ("hindsight", "Hindsight best", C3, 1.5, "-"),
              ("alldata", "Tuned on all data", INK, 1.2, (0, (4, 2)))]
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=200)
    ends = []
    for tag, lab, col, lw, ls in series:
        e = pd.read_csv(RES / f"equity_cand_{tag}.csv", index_col=0, parse_dates=True).equity
        ax.plot(e.index, e.to_numpy(), color=col, lw=lw, ls=ls, zorder=3)
        ends.append([e.index[-1], float(e.iloc[-1]), float(e.iloc[-1]), f"{lab}: {rupees(e.iloc[-1])}"])
    base = pd.read_csv(RES / "equity_cand_frozen.csv", index_col=0, parse_dates=True).equity
    cash = 1e6 * 1.06 ** ((base.index - base.index[0]).days / 365.0)
    ax.plot(base.index, cash, color=INK2, lw=1.0, ls=(0, (1, 2)), zorder=2)
    ends.append([base.index[-1], float(cash[-1]), float(cash[-1]), f"Cash at 6 %: {rupees(cash[-1])}"])
    ax.axhline(1e6, color=AXIS, lw=0.9, zorder=1)
    ends.sort(key=lambda e: e[1])
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * 0.075
    for _ in range(200):                     # push overlapping labels apart symmetrically, keeping their order
        moved = False
        for i in range(1, len(ends)):
            if ends[i][2] - ends[i - 1][2] < gap - 1e-9:
                mid = (ends[i][2] + ends[i - 1][2]) / 2
                ends[i - 1][2], ends[i][2] = mid - gap / 2, mid + gap / 2
                moved = True
        if not moved:
            break
    for x, y, ylab, lab in ends:
        ax.annotate(lab, xy=(x, y), xytext=(x + pd.Timedelta(days=24), ylab), textcoords="data", color=INK,
                    fontsize=8.8, va="center", annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", color=AXIS, lw=0.7, shrinkA=0, shrinkB=3))
    ax.yaxis.set_major_formatter(LAKH)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    header(fig, "₹10 lakh over the last two years with each candidate setting",
           "Whole shares, 0.30 % cost, idle cash at 6 %, daily marked to market. Only the frozen and the "
           "'tuned to Dec 2024' lines are fair:\nthe other two were chosen using these same two years.")
    fig.subplots_adjust(left=0.09, right=0.70, top=0.81, bottom=0.08)
    fig.savefig(RES / "equity_tune.png")
    plt.close(fig)


def main():
    walkforward_chart()
    scatter_chart()
    inputs_chart()
    equity_chart()


if __name__ == "__main__":
    main()
