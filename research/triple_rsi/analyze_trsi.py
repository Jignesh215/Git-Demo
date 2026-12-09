"""Charts for the Triple RSI study (reads the outputs of study_trsi.py and diagnostics_trsi.py)."""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
NULLGREY = "#b9b9b9"


def spct(v, dec=1, sign=True):
    if abs(v) < 1e-12:
        return "0%"
    return (f"{v:+.{dec}f}%" if sign else f"{v:.{dec}f}%").replace("-", "\u2212")


def style(ax, grid_axis="y"):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS)
        ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis=grid_axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=9, length=0)


# 1. Growth of 1 on Nifty: strategy vs buy-and-hold vs 200-day trend (log scale)
dn = pd.read_parquet(RES / "daily_nifty.parquet")
fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
curves = [("Nifty buy-and-hold", dn.buyhold, C1), ("200-day trend rule", dn.trend, C3),
          ("Triple RSI", dn.strategy, C2)]
for name, r, col in curves:
    eq = (1 + r).cumprod()
    ax.plot(eq.index, eq.values, color=col, lw=2)
    ax.annotate(f"{name}  {eq.iloc[-1]:.2f}×", (eq.index[-1], eq.iloc[-1]), xytext=(6, 0), textcoords="offset points",
                color=INK, fontsize=9, va="center")
eq_s = (1 + dn.strategy).cumprod()
t0, t1 = pd.Timestamp("2020-02-25"), pd.Timestamp("2020-03-27")
ax.annotate("One trade, 25 Feb – 27 Mar 2020: \u221226.6%", (t1, eq_s[t1]), xytext=(-40, -24), textcoords="offset points",
            fontsize=8.5, color=INK, ha="right", va="center", arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
ax.set_yscale("log")
ax.yaxis.set_major_locator(mticker.FixedLocator([0.5, 1, 2, 5, 10, 20, 30]))
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}×"))
ax.yaxis.set_minor_locator(mticker.NullLocator())
ax.set_ylim(0.45, 45)
ax.set_xlim(dn.index[0], dn.index[-1] + pd.Timedelta(days=2600))
ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(1996, 2027, 4)])
ax.set_xticklabels([str(y) for y in range(1996, 2027, 4)])
style(ax)
ax.set_title("Growth of ₹1, Nifty 50 price index, 1996–2026, after 0.05% per round trip (log scale)", loc="left",
             fontsize=9.5, color=INK2)
fig.suptitle("On Nifty, Triple RSI ended below where it started; buy-and-hold grew 28×", x=0.01, ha="left",
             fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "equity_nifty.png", facecolor="white")
plt.close(fig)

# 2. Every Nifty trade, sorted: many small wins, a few large losses
tn = pd.read_parquet(RES / "trades_nifty.parquet").sort_values("net").reset_index(drop=True)
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
cols = np.where(tn.net > 0, C1, C2)
ax.bar(np.arange(len(tn)), tn.net * 100, width=0.72, color=cols)
ax.axhline(0, color=AXIS, lw=0.8)
w = tn.iloc[0]
ax.annotate(f"Bought {pd.Timestamp(w.sig_date):%d %b %Y}, sold {pd.Timestamp(w.exit_date):%d %b %Y}: "
            f"{spct(100 * w.net, sign=False)}", (0, 100 * w.net), xytext=(14, 4), textcoords="offset points", fontsize=8.5,
            color=INK, va="center")
win, loss = tn[tn.net > 0], tn[tn.net <= 0]
ax.text(0.02, 0.93, f"{len(win)} winners ({len(win) / len(tn):.0%}), average +{100 * win.net.mean():.1f}%",
        transform=ax.transAxes, fontsize=9, color=INK)
ax.text(0.02, 0.85, f"{len(loss)} losers, average {spct(100 * loss.net.mean(), sign=False)}", transform=ax.transAxes, fontsize=9,
        color=INK)
ax.text(0.02, 0.77, f"Mean per trade after costs {spct(100 * tn.net.mean(), 2)}", transform=ax.transAxes, fontsize=9,
        color=INK)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=C1), plt.Rectangle((0, 0), 1, 1, color=C2)],
          labels=["Winning trade", "Losing trade"], frameon=False, fontsize=8.5, loc="lower right", labelcolor=INK)
ax.set_xticks([])
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: spct(v, 0)))
style(ax)
ax.set_xlabel("All 103 Nifty trades, 1996–2026, sorted from worst to best", color=INK2, fontsize=9)
fig.suptitle("63% of Nifty trades won, not 90%, and the losers were larger than the winners", x=0.01, ha="left",
             fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "trades_nifty.png", facecolor="white")
plt.close(fig)

# 3. Stocks: gross return per trade vs random timing, by sub-period, against the cost
sp = pd.read_csv(RES / "posthoc_subperiod_null.csv")
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
x = np.arange(len(sp))
bw = 0.34
ax.bar(x - bw / 2 - 0.01, sp.gross * 100, width=bw, color=C1, label="Triple RSI entries")
ax.bar(x + bw / 2 + 0.01, sp.null_mean * 100, width=bw, color=NULLGREY, label="Random entries in the same uptrend")
for i, r in sp.iterrows():
    ax.annotate(f"{100 * r.gross:+.2f}%", (i - bw / 2 - 0.01, 100 * r.gross), xytext=(0, 3), textcoords="offset points",
                ha="center", fontsize=8.5, color=INK)
    ax.annotate(f"{100 * r.null_mean:+.2f}%", (i + bw / 2 + 0.01, 100 * r.null_mean), xytext=(0, 3),
                textcoords="offset points", ha="center", fontsize=8.5, color=INK2)
ax.axhline(0.30, color=INK2, lw=1, ls=(0, (4, 3)))
ax.annotate("0.30% round-trip cost (delivery)", (len(sp) - 0.5, 0.30), xytext=(0, 4), textcoords="offset points",
            ha="right", fontsize=8.5, color=INK2)
ax.set_xticks(x)
ax.set_xticklabels([f"{p.replace('-', '\u2013')}\n{n:,} trades" for p, n in zip(sp.period, sp.N)], color=INK, fontsize=9)
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: spct(v, 1, sign=False)))
ax.set_ylim(0, 1.4)
ax.legend(frameon=False, fontsize=8.5, loc="upper right", labelcolor=INK)
style(ax)
ax.set_title("40 large caps: mean return per trade before costs; random entries are held as long as the real trades",
             loc="left", fontsize=9.5, color=INK2)
fig.suptitle("In stocks the edge over random entries was real until 2018, then disappeared", x=0.01, ha="left",
             fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "stocks_by_period.png", facecolor="white")
plt.close(fig)

# 4. Pattern map: 5-day forward return by RSI5 bucket, above vs below the 200-day average
pm = pd.read_csv(RES / "pattern_map.csv")
order = ["<20", "20-30", "30-40", "40-50", "50-60", "60-70", "70-80", ">=80"]
fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.6), dpi=200, sharey=True)
for ax, mk in zip(axes, ["Nifty", "Stocks"]):
    t = pm[pm.market == mk]
    ax.axvspan(-0.4, 1.4, color="#f3f3f3", lw=0)
    ax.text(0.5, 1.12, "Rule's entry zone\n(RSI5 below 30)", ha="center", fontsize=8, color=INK2)
    ends = {up: t[t.up == up].set_index("bucket").reindex(order).f5.iloc[-1] for up in (True, False)}
    for up, col, lab in ((True, C1, "Above 200-day average"), (False, C2, "Below 200-day average")):
        s = t[t.up == up].set_index("bucket").reindex(order)
        ax.plot(range(len(order)), s.f5, color=col, lw=2, marker="o", ms=5.5)
        dy = 0 if abs(ends[True] - ends[False]) > 0.12 else (7 if ends[up] >= ends[not up] else -7)
        ax.annotate(lab, (len(order) - 1, s.f5.iloc[-1]), xytext=(6, dy), textcoords="offset points", fontsize=8.5,
                    color=INK, va="center")
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels([o.replace("-", "–").replace(">=", "≥") for o in order], fontsize=9, color=INK)
    ax.set_xlim(-0.4, len(order) + 1.9)
    ax.set_xlabel("5-day RSI at the close", color=INK2, fontsize=9)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: spct(v, 1)))
    style(ax)
    n = "1996–2026" if mk == "Nifty" else "40 large caps, 2005–2026"
    ax.set_title(f"{mk} ({n}): mean return over the next 5 days", loc="left", fontsize=9.5, color=INK2)
axes[0].set_ylim(-0.25, 1.25)
fig.suptitle("Only very oversold days (RSI5 below 20) in an uptrend bounced more than average; RSI 20–30 was ordinary",
             x=0.01, ha="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "pattern_map.png", facecolor="white")
plt.close(fig)
print("charts written")
