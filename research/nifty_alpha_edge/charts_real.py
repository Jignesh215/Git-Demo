"""Charts for the real-data VIX-direction reports. Run after study_real.py for the same window:
    python research/nifty_alpha_edge/charts_real.py 6m      (or 2y)
"""
import sys
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
LABEL = {"6m": "last 6 months", "2y": "last 2 years"}


def log(tag: str) -> pd.DataFrame:
    t = pd.read_csv(RES / f"trades_{tag}_vix_real.csv")
    t["day"] = pd.to_datetime(t["Signal date"])
    t["bear"] = t.Direction.str.startswith("Bearish")
    t["won"] = t["Net ₹"] > 0
    return t


def vix_chart(tag: str) -> None:
    v = pd.read_csv(RES / f"vix_daily_{tag}.csv", parse_dates=["ts"])
    t = log(tag)
    v = v[v.ts >= t.day.min() - pd.Timedelta(days=3)]
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    ax.plot(v.ts, v.close, color=INK2, lw=1.2 if tag == "2y" else 1.4, zorder=2)
    ax.axhline(12.5, color=INK, lw=0.9, ls=(0, (4, 3)), zorder=1)
    ax.text(v.ts.iloc[-1] + pd.Timedelta(days=4 if tag == "6m" else 12), 12.5, "12.5\ncutoff", color=INK, fontsize=8.5,
            va="center")
    s = 46 if tag == "6m" else 30
    for bear, col, lab in ((True, C1, "Bearish week (VIX below 12.5)"), (False, C2, "Bullish week (VIX 12.5 or above)")):
        g = t[t.bear == bear]
        w, l_ = g[g.won], g[~g.won]
        ax.scatter(w.day, w["VIX at 14:31"], s=s, color=col, edgecolor="white", lw=1.0, zorder=4, label=lab)
        ax.scatter(l_.day, l_["VIX at 14:31"], s=s, facecolor="white", edgecolor=col, lw=1.6, zorder=4)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.set_ylabel("India VIX")
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    lost_bear, lost_bull = int((t.bear & ~t.won).sum()), int((~t.bear & ~t.won).sum())
    period = f"{t.day.min():%B %Y} to {t.day.max():%B %Y}"
    fig.text(0.02, 0.965, f"India VIX, {period} (Upstox): below 12.5 on {int(t.bear.sum())} of the {len(t)} signal days",
             color=INK, fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "Line: daily close. Dots: the reading at 14:31 on each signal day that set the week's "
             f"direction. Filled dot: the week made money;\nhollow dot: it lost ({lost_bear} bearish and {lost_bull} "
             "bullish weeks lost).", color=INK2, fontsize=9, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.08, right=0.91, top=0.79, bottom=0.08)
    fig.savefig(RES / f"vix_{tag}.png")
    plt.close(fig)


def equity_chart(tag: str) -> None:
    eq = pd.read_csv(RES / f"equity_{tag}_vix_real.csv", index_col=0, parse_dates=True).equity
    t = log(tag)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 6.4), dpi=200, sharex=True, gridspec_kw=dict(height_ratios=[3, 2]))
    a1.plot(eq.index, eq.to_numpy(), color=C3, lw=2.0 if tag == "2y" else 2.2)
    a1.axhline(1e6, color=AXIS, lw=0.9)
    a1.annotate(f"₹{eq.iloc[-1] / 1e5:.1f} lakh", xy=(eq.index[-1], eq.iloc[-1]), xytext=(6, 0),
                textcoords="offset points", color=INK, fontsize=9.5, va="center")
    a1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"₹{v / 1e5:,.0f} L"))
    a1.grid(axis="y", color=GRID, lw=0.8)
    a1.set_axisbelow(True)
    a1.set_title("Account equity, marked to market each day", loc="left", color=INK, fontsize=10)
    a2.bar(t.day[t.bear], t["Net ₹"][t.bear] / 1e3, width=4.5, color=C1, label="Bearish week")
    a2.bar(t.day[~t.bear], t["Net ₹"][~t.bear] / 1e3, width=4.5, color=C2, label="Bullish week")
    a2.axhline(0, color=INK, lw=0.7)
    a2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{'−' if v < 0 else ''}₹{abs(v):,.0f}k"))
    a2.grid(axis="y", color=GRID, lw=0.8)
    a2.set_axisbelow(True)
    a2.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=INK, ncol=2)
    a2.set_title("Net profit or loss of each week's trade, placed at its signal day", loc="left", color=INK, fontsize=10)
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ret = eq.iloc[-1] / 1e6 - 1
    fig.text(0.02, 0.975, f"VIX-direction strategy on real prices, {LABEL[tag]}: ₹10 lakh became "
             f"₹{eq.iloc[-1] / 1e5:.1f} lakh ({'+' if ret >= 0 else '−'}{abs(ret) * 100:.1f} %)", color=INK,
             fontsize=12.5, va="top")
    last_exit = pd.to_datetime(t["Exit date"]).max()
    fig.text(0.02, 0.935, f"{len(t)} weekly trades, {t.day.min():%d %b %Y} to {last_exit:%d %b %Y}, 8 units a week. "
             "Actual traded prices, all charges included.", color=INK2, fontsize=9, va="top")
    fig.subplots_adjust(left=0.09, right=0.90, top=0.86, bottom=0.06, hspace=0.3)
    fig.savefig(RES / f"equity_{tag}.png")
    plt.close(fig)


if __name__ == "__main__":
    tag = sys.argv[1] if len(sys.argv) > 1 else "6m"
    vix_chart(tag)
    equity_chart(tag)
