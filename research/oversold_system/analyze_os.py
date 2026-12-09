"""Charts for the oversold system study (reads study_os.py and posthoc_os.py outputs; re-runs one post-hoc portfolio)."""
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker as mticker  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_os as O  # noqa: E402

RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
NULLGREY = "#b9b9b9"


def spct(v, dec=1, sign=True):
    if abs(v) < 1e-12:
        return "0%"
    return (f"{v:+.{dec}f}%" if sign else f"{v:.{dec}f}%").replace("-", "−")


def style(ax, grid_axis="y"):
    for s_ in ["top", "right"]:
        ax.spines[s_].set_visible(False)
    for s_ in ["left", "bottom"]:
        ax.spines[s_].set_color(AXIS)
        ax.spines[s_].set_linewidth(0.8)
    ax.grid(axis=grid_axis, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK2, labelsize=9, length=0)


# 1. Growth of 1 on the validation set ----------------------------------------------------------------------------
eq_sel = pd.read_parquet(RES / "val_equity.parquet").equity
val = {s: O.load(s) for s in O.val_syms()}
eq_m1, _, _ = O.portfolio(val, ("E1", "M1", "X2"), O.VAL)
ew = pd.read_parquet(RES / "val_ew_index.parquet").ew
n = O.nifty()
nc = pd.Series(n.close.to_numpy(), index=n.date).reindex(eq_sel.index)
nc = nc / nc.iloc[0]
fig, ax = plt.subplots(figsize=(10, 5), dpi=200)
curves = [("Equal-weight index of the same stocks", ew / ew.iloc[0], NULLGREY, 1.6),
          ("Selected version (no market filter)", eq_sel, C1, 2.0),
          ("With market filter (post-hoc)", eq_m1, C2, 2.0),
          ("Nifty 50", nc, C3, 2.0)]
ends = sorted([(c.iloc[-1], i) for i, (_, c, _, _) in enumerate(curves)])
ypos = {}
last = None
for v, i in ends:
    y = np.log(v)
    if last is not None and y - last < 0.075:
        y = last + 0.075
    ypos[i], last = y, y
for i, (name, c, col, lw) in enumerate(curves):
    ax.plot(c.index, c.values, color=col, lw=lw)
    ax.annotate(f"{name}  {c.iloc[-1]:.2f}×", (c.index[-1], np.exp(ypos[i])), xytext=(6, 0),
                textcoords="offset points", color=INK, fontsize=8.5, va="center")
ax.set_yscale("log")
ax.yaxis.set_major_locator(mticker.FixedLocator([0.6, 0.8, 1, 1.5, 2, 3, 4, 5]))
ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:g}×"))
ax.yaxis.set_minor_locator(mticker.NullLocator())
ax.set_ylim(0.55, 5.5)
ax.set_xlim(eq_sel.index[0], eq_sel.index[-1] + pd.Timedelta(days=1250))
ax.set_xticks([pd.Timestamp(f"{y}-01-01") for y in range(2019, 2027)])
ax.set_xticklabels([str(y) for y in range(2019, 2027)])
dd_t = pd.Timestamp("2020-03-23")
ax.annotate(f"March 2020: selected version {spct(100 * (eq_sel[dd_t] / eq_sel[:dd_t].max() - 1), 0)} from its peak",
            (dd_t, eq_sel[dd_t]), xytext=(30, -22), textcoords="offset points", fontsize=8.5, color=INK,
            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.8))
style(ax)
ax.set_title("Growth of ₹1, 178 F&O stocks never used before, 2019–2026, after 0.10% per round trip, idle cash at 6% "
             "(log scale)", loc="left", fontsize=9.5, color=INK2)
fig.suptitle("The system beat Nifty, but an equal-weight basket of the same surviving stocks did far better",
             x=0.01, ha="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "equity_validation.png", facecolor="white")
plt.close(fig)

# 2. Random-timing null on the validation set -------------------------------------------------------------------------
nm = np.load(RES / "val_null_means.npy") * 100
st = pd.read_csv(RES / "sets_trades.csv", index_col=0).loc["PRIMARY: 178 stocks, 2019-2026"]
g = float(st.gross) * 100
fig, ax = plt.subplots(figsize=(10, 4.2), dpi=200)
ax.hist(nm, bins=40, color=NULLGREY, edgecolor="white", lw=0.6)
p95 = np.percentile(nm, 95)
ax.axvline(p95, color=INK2, lw=1, ls=(0, (4, 3)))
ax.axvline(g, color=C1, lw=2)
top = ax.get_ylim()[1]
ax.text(p95, top * 0.97, f" 95th percentile of random timing {spct(p95, 2)}", color=INK, fontsize=8.5, va="top")
ax.text(g, top * 0.80, f"  Rule: {spct(g, 2)} per trade\n  (above all 1,000 random runs)", color=INK, fontsize=8.5,
        va="top")
ax.text(np.mean(nm), top * 0.55, f"random timing,\nmean {spct(np.mean(nm), 2)}", color=INK, fontsize=8.5, ha="center")
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: spct(v, 1)))
ax.set_yticks([])
ax.spines["left"].set_visible(False)
style(ax, grid_axis="x")
ax.set_title("Mean gross return per trade, before costs: the rule's 2,176 trades vs 1,000 runs of random entry days in the "
             "same stocks with the same holding periods", loc="left", fontsize=9.5, color=INK2)
fig.suptitle("Deep-oversold entries beat random timing in the new stocks, by about 0.6% per trade", x=0.01, ha="left",
             fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "null_validation.png", facecolor="white")
plt.close(fig)

# 3. Per-trade net excess with confidence intervals across sets -----------------------------------------------------
sets = pd.read_csv(RES / "sets_trades.csv", index_col=0)
p1 = pd.read_csv(RES / "posthoc_p1_early_late.csv", index_col=0)
rows = [("40 large caps, 2005–2018 (development)", sets.loc["DEV: 40 stocks, 2005-2018"], C2),
        ("40 large caps, 2019–2026", sets.loc["S2: 40 stocks, 2019-2026"], C2),
        ("178 new stocks, 2005–2018", sets.loc["S1: 178 stocks, 2005-2018"], C1),
        ("178 new stocks, 2019–2026 (primary test)", sets.loc["PRIMARY: 178 stocks, 2019-2026"], C1),
        ("   of which liquid by end-2018 (post-hoc)", p1.loc["liquid by end-2018"], C1),
        ("   of which liquid only later (post-hoc)", p1.loc["liquid only later"], C1)]
fig, ax = plt.subplots(figsize=(10, 4.4), dpi=200)
for k, (name, r, col) in enumerate(rows):
    y = len(rows) - 1 - k
    m, lo, hi = 100 * float(r.net_x), 100 * float(r.ci_lo), 100 * float(r.ci_hi)
    ax.plot([lo, hi], [y, y], color=col, lw=2, solid_capstyle="round")
    ax.plot([m], [y], "o", color=col, ms=8, mec="white", mew=2)
    ax.text(hi + 0.06, y, f"{spct(m, 2)}  ({spct(lo, 2)} to {spct(hi, 2)}), {int(r.trades):,} trades", fontsize=8.5,
            color=INK, va="center")
ax.axvline(0, color=AXIS, lw=1)
ax.set_yticks(range(len(rows)))
ax.set_yticklabels([r[0] for r in rows][::-1], fontsize=9, color=INK)
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: spct(v, 1)))
ax.set_xlim(-0.6, 3.6)
style(ax, grid_axis="x")
ax.set_title("Selected version: mean return per trade after 0.10% cost and 6%/yr financing, 95% month-clustered "
             "intervals", loc="left", fontsize=9.5, color=INK2)
fig.suptitle("The bounce is still there in mid-caps after 2018; in the 40 large caps it faded", x=0.01, ha="left",
             fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(RES / "per_trade_sets.png", facecolor="white")
plt.close(fig)

# 4. Dangerous-entry map ----------------------------------------------------------------------------------------------
dm = pd.read_csv(RES / "danger_map.csv", index_col=[0, 1, 2])
states = [("stock up", "Nifty up", "Stock and Nifty above 200-day average"),
          ("stock up", "Nifty down", "Stock above, Nifty below"),
          ("stock down", "Nifty up", "Stock below, Nifty above"),
          ("stock down", "Nifty down", "Stock and Nifty below")]
fig, axes = plt.subplots(1, 2, figsize=(10, 4.4), dpi=200, sharey=True)
h = 0.36
for ax, col_name, title, scale in [(axes[0], "mean", "Mean return, next 10 sessions", 100),
                                   (axes[1], "share_le_-10%", "Share of outcomes at −10% or worse", 100)]:
    for k, (s_, m_, lab) in enumerate(states):
        y = len(states) - 1 - k
        for off, rsi, col in [(h / 2 + 0.02, "RSI5<20", C2), (-h / 2 - 0.02, "RSI5>=20", NULLGREY)]:
            v = dm.loc[(s_, m_, rsi), col_name] * scale
            ax.barh(y + off, v, height=h, color=col)
            ax.text(v + (0.15 if v >= 0 else -0.15), y + off,
                    spct(v, 1, sign=(col_name == "mean")), fontsize=8, color=INK, va="center",
                    ha="left" if v >= 0 else "right")
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_title(title, loc="left", fontsize=9.5, color=INK2)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: spct(v, 0, sign=(col_name == "mean"))))
    style(ax, grid_axis="x")
axes[0].set_xlim(-3.2, 3.2)
axes[1].set_xlim(0, 14)
axes[0].set_yticks(range(len(states)))
axes[0].set_yticklabels([s[2] for s in states][::-1], fontsize=9, color=INK)
from matplotlib.patches import Patch  # noqa: E402

fig.legend(handles=[Patch(color=C2, label="5-day RSI below 20 (oversold)"), Patch(color=NULLGREY, label="all other days")],
           loc="upper left", bbox_to_anchor=(0.005, 0.86), frameon=False, fontsize=8.5, ncol=2)
fig.suptitle("Oversold days are good entries only when both the stock and Nifty are above their 200-day averages",
             x=0.01, ha="left", fontsize=12, color=INK)
fig.text(0.01, 0.895, "Every eligible, liquid stock-day of the 178 new stocks, 2019–2026; next open to the open 10 "
         "sessions later (descriptive, overlapping windows)", fontsize=9, color=INK2)
fig.tight_layout(rect=(0, 0, 1, 0.835))
fig.savefig(RES / "danger_map.png", facecolor="white")
plt.close(fig)
print("charts written")
