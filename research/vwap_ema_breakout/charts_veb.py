"""Charts for the Nifty VWAP + EMA breakout report, from the saved results. Run from the repository root after
study_veb.py:  python research/vwap_ema_breakout/charts_veb.py
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

RES = Path(__file__).resolve().parent / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3, C4, C5 = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
RANGE = "#d4d4d4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
ROWS = [("long (call)", "A0", "Call: breakout that holds, no filters"),
        ("long (call)", "A1", "Call: + VWAP and EMA 9 > 20"),
        ("long (call)", "A2", "Call: + volume rising (the image)"),
        ("long (call)", "A2n", "Call: the image, without waiting"),
        ("long (call)", "A2p", "Call: the image, last candle's high"),
        ("short (put)", "A2", "Put: the image's mirror")]


def pct_fmt(d):
    return matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.{d}f}%")


def per_trade():
    s = pd.read_csv(RES / "summary.csv")
    s = s[s["mode"] == "X1"]
    rows = ROWS[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), dpi=200, sharey=True)
    for ax, inst, title, step, cost, d in ((axes[0], "F", "Nifty futures (% of the futures price)", 0.0002, 0.0005, 2),
                                           (axes[1], "O", "At-the-money weekly options (% of premium)", 0.01, 0.005, 0)):
        for i, (side, arm, _) in enumerate(rows):
            r = s[(s.inst == inst) & (s.side == side) & (s.arm == arm)].iloc[0]
            if arm == "A2":
                ax.plot([r.null_p05, r.null_p95], [i, i], color=RANGE, lw=9, solid_capstyle="round", zorder=1)
            ax.plot([r.ci_lo, r.ci_hi], [i, i], color=INK2, lw=1.4, zorder=2)
            ax.plot(r.mean_gross, i, "o", ms=7, mfc="white", mec=C1, mew=1.6, zorder=3)
            ax.plot(r.mean_net, i, "o", ms=7.5, color=C1, mec="white", mew=1.2, zorder=4)
        ax.axvline(0, color=INK, lw=0.9)
        ax.axvline(-cost, color=AXIS, lw=0.9, ls=(0, (3, 3)))
        ax.set_yticks(range(len(rows)))
        ax.set_yticklabels([lab for _, _, lab in rows], color=INK)
        ax.tick_params(axis="y", length=0)
        ax.spines["left"].set_visible(False)
        ax.grid(axis="x", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(step))
        ax.xaxis.set_major_formatter(pct_fmt(d))
        ax.set_title(title, loc="left", color=INK, fontsize=10.5)
        ax.set_xlabel("Return per trade (exit X1: stop or 2R target, flat by 15:15)")
    fig.text(0.02, 0.965, "The call-buy setup earns nothing on futures and loses on options", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.915, "Hollow dot: average per trade before costs. Solid dot: after costs, with its 95 % interval "
             "(calendar months resampled).\nGrey bar: middle 90 % of 1,000 runs of random entries (futures: same stop "
             "and target; options: same holding time).\nDashed line: the cost (0.05 % futures, 0.5 % of premium "
             "options). RSI above 50 changed no trade, so it is not shown.", color=INK2, fontsize=9, va="top",
             linespacing=1.5)
    fig.subplots_adjust(left=0.255, right=0.975, top=0.75, bottom=0.11, wspace=0.08)
    fig.savefig(RES / "per_trade.png")
    plt.close(fig)


def money():
    p = pd.read_csv(RES / "paths.csv", index_col=0, parse_dates=True)
    start = p.index[0] - pd.Timedelta(days=1)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.0), dpi=200)
    ax = axes[0]
    lines = [("NIFTY_BH", "Nifty 50 index", INK2, (0, (4, 2))), ("F_long", "Long (call signals)", C1, "-"),
             ("F_short", "Short (put signals)", C2, "-")]
    ends = []
    for col, label, color, ls in lines:
        y = pd.concat([pd.Series([1.0], index=[start]), p[col]])
        ax.plot(y.index, y.values, color=color, lw=1.8, ls=ls)
        ends.append((y.iloc[-1], label, color))
    ends.sort()
    placed = []
    for v, label, color in ends:
        y = max(v, placed[-1] + 0.045) if placed else v
        placed.append(y)
        ax.annotate(f"{label}\n{v - 1:+.1%}", xy=(p.index[-1], v), xytext=(p.index[-1] + pd.Timedelta(days=15), y),
                    va="center", ha="left", color=INK, fontsize=9, annotation_clip=False, linespacing=1.2,
                    arrowprops=dict(arrowstyle="-", color=color, lw=1.0, shrinkA=0, shrinkB=0))
    ax.axhline(1.0, color=AXIS, lw=0.8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v - 1:+.0%}"))
    ax.set_title("Futures: every trade at full size, compounded", loc="left", color=INK, fontsize=10.5)
    ax = axes[1]
    ends = []
    for col, label, color in (("O_long_rs", "Calls", C1), ("O_short_rs", "Puts", C2)):
        y = pd.concat([pd.Series([0.0], index=[start]), p[col]])
        ax.plot(y.index, y.values, color=color, lw=1.8)
        ends.append((y.iloc[-1], label, color))
    ends.sort()
    placed = []
    for v, label, color in ends:
        y = max(v, placed[-1] + 14000) if placed else v
        placed.append(y)
        ax.annotate(f"{label}\nRs {v:,.0f}", xy=(p.index[-1], v), xytext=(p.index[-1] + pd.Timedelta(days=15), y),
                    va="center", ha="left", color=INK, fontsize=9, annotation_clip=False, linespacing=1.2,
                    arrowprops=dict(arrowstyle="-", color=color, lw=1.0, shrinkA=0, shrinkB=0))
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
        lambda v, _: "Rs 0" if abs(v) < 1 else f"Rs {v / 1000:+,.0f}k"))
    ax.set_title("Options: Rs 10,000 of premium on every trade", loc="left", color=INK, fontsize=10.5)
    for ax in axes:
        ax.set_xlim(start, p.index[-1])
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    fig.text(0.02, 0.96, "Over two years the image's call buys lost money; the futures lost steadily", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "The image's setup (A2), exit X1, after costs, about one trade a session. Options: 551 call "
             "buys and 533 put buys, Rs 55 lakh and Rs 53 lakh of premium in all.", color=INK2, fontsize=9.5, va="top")
    fig.subplots_adjust(left=0.07, right=0.88, top=0.8, bottom=0.09, wspace=0.5)
    fig.savefig(RES / "growth_2y.png")
    plt.close(fig)


def leverage():
    o = pd.read_parquet(RES / "trades_all.parquet")
    o = o[(o.inst == "O") & (o.arm == "A2") & (o["mode"] == "X1") & (o.side == 1)]
    det = pd.read_csv(RES / "option_details.csv").iloc[0]
    fig, ax = plt.subplots(figsize=(10, 5.4), dpi=200)
    ax.scatter(o.fut_gross, o.gross, s=14, color=C1, alpha=0.45, linewidths=0, zorder=2)
    xs = np.linspace(-0.006, 0.008, 50)
    ax.plot(xs, det.slope * xs + det.intercept, color=INK, lw=1.4, zorder=3)
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.axvline(0, color=AXIS, lw=0.8)
    be = (-det.intercept + 0.005) / det.slope
    ax.annotate(f"Break-even after costs: the future must rise {be * 100:.3f} % per trade.\nThe setup's average: "
                f"{o.fut_gross.mean() * 100:+.3f} %.", xy=(be, 0.005), xytext=(0.0015, -0.62), color=INK, fontsize=9.5,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.9))
    ax.annotate(f"option = {det.slope:.0f} x future {det.intercept * 100:+.2f} %", xy=(0.006, det.slope * 0.006 +
                det.intercept), xytext=(0.0042, 0.75), color=INK, fontsize=9.5,
                arrowprops=dict(arrowstyle="-", color=INK2, lw=0.9))
    ax.set_xlim(-0.006, 0.008)
    ax.set_ylim(-0.9, 1.1)
    ax.xaxis.set_major_formatter(pct_fmt(1))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v * 100:+.0f}%"))
    ax.set_xlabel("Nifty futures return of the trade (before costs)")
    ax.set_ylabel("Call option return (before costs)")
    ax.grid(color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.965, "A call multiplies the futures move about 90 times, and loses about 1.2 % when the future "
             "does not move", color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.915, f"Each dot is one of the {len(o)} call buys of the image's setup: median premium "
             f"{det.median_premium:.0f}, median {det.median_dte:.0f} days to expiry, held about 30 minutes.\n"
             "Before costs; 3 trades lie outside the frame. The 1.2 % is time decay plus the spread inside the "
             "candles' prices.", color=INK2, fontsize=9.5, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.09, right=0.97, top=0.8, bottom=0.1)
    fig.savefig(RES / "option_leverage.png")
    plt.close(fig)


if __name__ == "__main__":
    per_trade()
    money()
    leverage()
    print("charts written")
