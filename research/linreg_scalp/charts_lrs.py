"""Charts for the LinReg scalping report, from the saved results. Run from the repository root after study_lrs.py:
    python research/linreg_scalp/charts_lrs.py
"""
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_lrs as X  # noqa: E402

RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
RANGE = "#d4d4d4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
ROWS = [("both", "A0", "EMA 9/20 crossover only"), ("both", "A1", "+ LinReg candle turn"),
        ("both", "A2", "+ ADX above 20 (the image)"), ("both", "A2b", "ADX above 25 instead"),
        ("long", "A2", "The image, longs only"), ("short", "A2", "The image, shorts only")]


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    s = s[s["mode"] == "X1"]
    rows = ROWS[::-1]
    fig, ax = plt.subplots(figsize=(10, 5.0), dpi=200)
    for i, (side, arm, _) in enumerate(rows):
        r = s[(s.side == side) & (s.arm == arm)].iloc[0]
        if arm == "A2":
            ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round", zorder=1)
        ax.plot([r.ci_lo, r.ci_hi], [i, i], color=INK2, lw=1.4, zorder=2)
        ax.plot(r.mean_gross, i, "o", ms=7, mfc="white", mec=C1, mew=1.6, zorder=3)
        ax.plot(r.mean_net, i, "o", ms=7.5, color=C1, mec="white", mew=1.2, zorder=4)
    ax.axvline(0, color=INK, lw=0.9)
    ax.axvline(-0.0005, color=AXIS, lw=0.9, ls=(0, (3, 3)))
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"{lab} ({int(s[(s.side == sd) & (s.arm == a)].trades.iloc[0]):,} trades)" for sd, a, lab in rows],
                       color=INK)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(0.0002))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.2f}%"))
    ax.set_xlabel("Return per trade on Nifty (exit X1: stop at the 5-candle swing, target 2 x risk, flat by 15:15)")
    fig.text(0.02, 0.965, "A sliver better than random entries, far below the 0.05 % cost", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.91, "Hollow dot: average per trade before costs. Solid dot: after costs, with its 95 % interval "
             "(calendar months resampled).\nGrey bar: middle 90 % of 1,000 runs of random entries with the same stop "
             "and target distances. Dashed line: the cost.", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.33, right=0.97, top=0.78, bottom=0.12)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def chart_day(day="2026-10-30"):
    d = X.load()
    x = d[d.day == day].reset_index()
    tr = pd.read_csv(RES / "trades_all.csv.gz", parse_dates=["entry_ts", "exit_ts"])
    tr = tr[(tr.arm == "A2") & (tr["mode"] == "X1") & (tr.entry_ts.dt.normalize() == day)]
    fig, (ax, bx) = plt.subplots(2, 1, figsize=(11, 6.2), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[3, 1]))
    k = np.arange(len(x))
    for i, r in x.iterrows():
        col = C3 if r.green else C5
        ax.plot([i, i], [r.low, r.high], color=col, lw=0.8, zorder=2)
        ax.plot([i, i], [min(r.open, r.close), max(r.open, r.close)], color=col, lw=3.2, solid_capstyle="butt", zorder=2)
    ax.plot(k, x.ema9, color=C1, lw=1.4, label="EMA 9", zorder=3)
    ax.plot(k, x.ema20, color=INK, lw=1.4, label="EMA 20", zorder=3)
    pos = {t: i for i, t in enumerate(x.ts)}
    lo_ = min(x.low.min(), tr.target.min(), tr.stop.min()) - 30
    hi_ = max(x.high.max(), tr.target.max(), tr.stop.max()) + 30
    ax.set_ylim(lo_, hi_)
    for r in tr.itertuples():
        i0, i1 = pos[r.entry_ts], pos[r.exit_ts]
        win = r.gross > 0
        ax.add_patch(plt.Rectangle((i0 - 0.5, min(r.entry, r.target)), i1 - i0 + 1, abs(r.target - r.entry),
                                   color=C3, alpha=0.18, lw=0, zorder=1))
        ax.add_patch(plt.Rectangle((i0 - 0.5, min(r.entry, r.stop)), i1 - i0 + 1, abs(r.stop - r.entry),
                                   color=C5, alpha=0.25, lw=0, zorder=1))
        ty = min(max(r.target + (14 if r.side == 1 else -14), lo_ + 22), hi_ - 22)
        ax.annotate(f"{'long' if r.side == 1 else 'short'} {r.entry_ts:%H:%M}\n{r.reason} {r.gross * 100:+.2f}%",
                    xy=(i0, r.entry), xytext=(i0 + (2 if r.side == 1 else 3), ty),
                    color=INK, fontsize=8.5, ha="left", va="center",
                    arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_ylabel("Nifty 50")
    bx.plot(k, x.adx, color=C2, lw=1.4)
    bx.axhline(20, color=INK2, lw=0.9, ls=(0, (3, 3)))
    bx.text(len(x) - 1, 20.6, "ADX 20", ha="right", va="bottom", color=INK2, fontsize=8.5)
    bx.set_ylabel("ADX(14)")
    bx.grid(axis="y", color=GRID, lw=0.8)
    ticks = [i for i, t in enumerate(x.ts) if t.minute in (15, 45) and t.hour % 1 == 0 and t.minute == 15]
    bx.set_xticks(ticks)
    bx.set_xticklabels([x.ts[i].strftime("%H:%M") for i in ticks])
    fig.text(0.02, 0.97, "The rules on the video's own day, 30 October 2026: one target, two stops", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.925, "3-minute Nifty candles coloured by the LinReg candle (green or red). Boxes: target (green) and "
             "stop (pink) zones of each trade, from entry to exit.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.87, bottom=0.07, hspace=0.08)
    fig.savefig(RES / "chart_day.png")
    plt.close(fig)


def growth():
    p = pd.read_csv(RES / "paths.csv", index_col=0, parse_dates=True)
    start = p.index[0] - pd.Timedelta(days=1)
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    for col, label, color, ls in (("NIFTY_BH", "Nifty 50, buy and hold", INK2, (0, (4, 2))),
                                  ("long", "Longs", C1, "-"), ("short", "Shorts", C2, "-")):
        y = pd.concat([pd.Series([1.0], index=[start]), p[col]])
        ax.plot(y.index, y.values, color=color, lw=1.8, ls=ls, label=f"{label}  {y.iloc[-1] - 1:+.1%}")
    ax.axhline(1.0, color=AXIS, lw=0.8)
    ax.set_xlim(start, p.index[-1])
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v - 1:+.0%}"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 4, 7, 10]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    leg = ax.legend(loc="lower left", frameon=False, fontsize=9.5)
    for t in leg.get_texts():
        t.set_color(INK)
    fig.text(0.02, 0.96, "About three trades a day turned a tiny edge into a steady loss", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.905, "The image's setup (A2), exit X1, after 0.05 % cost per trade, every trade at full size, "
             "compounded.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.08, right=0.97, top=0.84, bottom=0.08)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    growth()
    chart_day()
    print("charts written")
