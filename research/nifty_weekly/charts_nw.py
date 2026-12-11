"""Charts for the next-week Nifty direction report. Run after study_nw.py:
    python research/nifty_weekly/charts_nw.py
"""
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
C1, C2, C3 = "#257de0", "#f47230", "#00b894"
RANGE = "#d4d4d4"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})
NAMES = {
    "C1_next_first_week": "Next week starts a month", "C2_next_short_week": "Next week is short (holiday)",
    "C3_next_monthly_expiry": "Next week has monthly expiry", "T1_ret1w": "Past 1-week return",
    "T2_ret4w": "Past 4-week return", "T3_ret13w": "Past 13-week return", "T4_ret26w": "Past 26-week return",
    "T5_ret52w": "Past 52-week return", "T6_vs_sma50": "Close vs 50-day SMA", "T7_vs_sma200": "Close vs 200-day SMA",
    "T8_ema20_50": "EMA 20 vs EMA 50", "T9_macd_hist_w": "Weekly MACD histogram", "T10_adx_signed_w": "Weekly ADX (signed)",
    "T11_supertrend_w": "Weekly Supertrend up", "T12_from_52w_high": "Distance from 52-week high",
    "T13_streak": "Run of up/down weeks", "O1_rsi14_d": "RSI 14 daily", "O2_rsi14_w": "RSI 14 weekly",
    "O3_rsi2_d": "RSI 2 daily", "O4_pctb_d": "Bollinger %B daily", "O5_pctb_w": "Bollinger %B weekly",
    "O6_ret1w_z": "Past week's return (z-score)", "V1_atr14_d": "ATR 14 (% of price)", "V2_rv20": "20-day realised vol",
    "V3_rv5_rv20": "5-day vs 20-day vol", "V4_range_w": "Past week's range", "V5_clv_w": "Where the week closed in range",
    "V6_last_day_ret": "Last day's return (Friday)", "V7_vix": "India VIX level", "V8_vix_chg_1w": "VIX 1-week change",
    "V9_vrp": "VIX minus realised vol", "V10_vix_pctile_1y": "VIX percentile (1 year)", "U1_obv_4w": "OBV 4-week change",
    "U2_mfi14_d": "MFI 14 daily", "U3_vol_ratio_w": "Volume vs 20-week average", "U4_vs_week_vwap": "Close vs weekly VWAP",
}


def scoreboard() -> None:
    T = pd.read_csv(RES / "signal_tests.csv")
    T = T[T.signal != "C4_next_month"].sort_values("disc_rho").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(10, 9.2), dpi=200)
    y = np.arange(len(T))
    nd, nh = T.disc_n.median(), T.hold_n.median()
    ax.axvspan(-1.96 / np.sqrt(nh), 1.96 / np.sqrt(nh), color=RANGE, alpha=0.45, lw=0, zorder=0)
    ax.axvline(0, color=INK, lw=0.8)
    for i, r in T.iterrows():
        ax.plot([r.disc_rho, r.hold_rho], [i, i], color=AXIS, lw=1.0, zorder=1)
    ax.scatter(T.disc_rho, y, s=34, facecolor="white", edgecolor=C1, lw=1.6, zorder=3, label="1998–2018 (discovery)")
    ax.scatter(T.hold_rho, y, s=34, color=C2, edgecolor="white", lw=0.8, zorder=4, label="2019–2026 (holdout)")
    ax.set_yticks(y)
    ax.set_yticklabels([("● " if b else "") + NAMES.get(s, s) for s, b in zip(T.signal, T.disc_bh)], fontsize=8.6)
    for lab, b in zip(ax.get_yticklabels(), T.disc_bh):
        lab.set_color(INK if b else INK2)
        lab.set_fontweight("bold" if b else "normal")
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_xlabel("Rank correlation with the following week's Nifty return (Spearman)")
    ax.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=INK)
    fig.text(0.02, 0.975, "37 signals tested: none predicts next week's direction reliably", color=INK, fontsize=12.5,
             va="top")
    fig.text(0.02, 0.945, "● bold: passed the false-discovery test in 1998–2018; all four kept their sign after 2018 "
             "but fell inside the grey band:\nthe range a signal with no information falls in 95 % of the time over "
             "2019–2026. Calendar month (Kruskal–Wallis) not shown: no effect.", color=INK2, fontsize=9, va="top",
             linespacing=1.5)
    fig.subplots_adjust(left=0.30, right=0.97, top=0.89, bottom=0.07)
    fig.savefig(RES / "signal_scoreboard.png")
    plt.close(fig)


def models() -> None:
    H = pd.read_csv(RES / "holdout_predictions.csv", parse_dates=["end"])
    r = H.target.to_numpy()
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=200)
    series = [("Buy and hold Nifty", np.ones(len(H)), C1)]
    for m, col in (("M1", C2), ("M2", C3)):
        series.append((f"{m}: long if P(up) > 50 %, else short", np.where(H[m] > 0.5, 1.0, -1.0), col))
    for lab, pos, col in series:
        rr = pos * r - 0.0005 * np.abs(np.diff(np.r_[0.0, pos])) if lab != "Buy and hold Nifty" else r
        eq = np.cumprod(1 + rr)
        ax.plot(H.end + pd.Timedelta(days=7), eq, color=col, lw=2.0, label=lab)
        ax.annotate(f"{(eq[-1] - 1) * 100:+.0f} %", xy=(H.end.iloc[-1] + pd.Timedelta(days=7), eq[-1]), xytext=(6, 0),
                    textcoords="offset points", color=INK, fontsize=9, va="center")
    ax.axhline(1, color=AXIS, lw=0.9)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.1f}×"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", frameon=False, fontsize=9, labelcolor=INK)
    fig.text(0.02, 0.965, "Trading the models' weekly calls did worse than just holding Nifty (2019–2026)", color=INK,
             fontsize=12.5, va="top")
    fig.text(0.02, 0.905, "Growth of ₹1, weekly, refitted each January on earlier data only. 0.05 % cost per position "
             "change. 414 weeks.", color=INK2, fontsize=9, va="top")
    fig.subplots_adjust(left=0.08, right=0.92, top=0.82, bottom=0.08)
    fig.savefig(RES / "model_holdout.png")
    plt.close(fig)


def next_week_range() -> None:
    fc = pd.read_csv(RES / "forecast.csv", index_col=0).value
    oi = pd.read_csv(RES / "forecast_oi_context.csv", index_col=0).value
    close, sd, ratio = float(fc["close"]), float(fc["sd_imp"]), float(fc["ratio"])
    rows = [("±2 SD implied by VIX\n(97 % of weeks inside)", close * (1 - 2 * sd), close * (1 + 2 * sd), RANGE),
            ("±1 SD implied by VIX\n(77 % of weeks inside)", close * (1 - sd), close * (1 + sd), "#a9cdf5"),
            ("±1 SD, VIX scaled to\nrealised moves (×0.88)", close * (1 - sd * ratio), close * (1 + sd * ratio), C1),
            ("Tue 15 Dec expiry:\nATM straddle ±277", 25900 - 277.4, 25900 + 277.4, C3)]
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
    for i, (lab, lo, hi, col) in enumerate(rows[::-1]):
        ax.barh(i, hi - lo, left=lo, height=0.55, color=col, lw=0)
        ax.text(lo - 25, i, f"{lo:,.0f}", ha="right", va="center", color=INK, fontsize=8.5)
        ax.text(hi + 25, i, f"{hi:,.0f}", ha="left", va="center", color=INK, fontsize=8.5)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows[::-1]], fontsize=8.6, color=INK)
    ax.tick_params(axis="y", length=0)
    ax.axvline(close, color=INK, lw=1.2)
    ax.text(close, len(rows) - 0.35, f"Fri close\n{close:,.0f}", ha="center", va="bottom", color=INK, fontsize=8.5)
    for k, lab, yy, ha in ((float(oi["max_call_strike"]), "largest call OI", -0.7, "left"),
                           (26000.0, "2nd-largest call OI", -1.3, "left"),
                           (float(oi["max_put_strike"]), "largest put OI", -0.7, "right"),
                           (25700.0, "2nd-largest put OI", -1.3, "right")):
        ax.axvline(k, color=INK2, lw=0.8, ls=(0, (3, 3)))
        ax.text(k + (12 if ha == "left" else -12), yy, f"{lab} {k:,.0f}", ha=ha, va="top", color=INK2, fontsize=7.6,
                bbox=dict(facecolor="white", edgecolor="none", pad=0.6))
    ax.set_ylim(-1.75, len(rows) + 0.25)
    ax.set_xlim(close * (1 - 2 * sd) - 450, close * (1 + 2 * sd) + 450)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.spines["left"].set_visible(False)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    fig.text(0.02, 0.965, "Where Nifty is likely to close next Friday (18 Dec): the range is known far better than the "
             "direction", color=INK, fontsize=12, va="top")
    fig.text(0.02, 0.915, f"From Friday's close {close:,.2f} and India VIX {float(fc['vix']):.2f}. Coverage shares are "
             "2010–2026 history.\nDashed lines: largest open interest in the 15 Dec expiry (untested context).",
             color=INK2, fontsize=8.8, va="top", linespacing=1.5)
    fig.subplots_adjust(left=0.22, right=0.96, top=0.81, bottom=0.07)
    fig.savefig(RES / "next_week_range.png")
    plt.close(fig)


def faded() -> None:
    T = pd.read_csv(RES / "signal_thirds.csv")
    sig = ["V6_last_day_ret", "C1_next_first_week", "O4_pctb_d", "O3_rsi2_d"]
    F = pd.read_csv(RES / "weekly_features.csv", parse_dates=["end"])
    base = {s: float((F[(F.end >= "1998-01-01") & (F.end <= "2018-12-31") & F.target.notna()].target > 0).mean())
            for s in ("disc",)}
    fig, axes = plt.subplots(1, 4, figsize=(10, 3.9), dpi=200, sharey=True)
    for ax, s in zip(axes, sig):
        g = T[T.signal == s]
        labs = ["No", "Yes"] if s == "C1_next_first_week" else ["Low", "Mid", "High"]
        x = np.arange(len(labs))
        for off, nm, col, lab in ((-0.18, "disc", C1, "1998–2018"), (0.18, "hold", C2, "2019–2026")):
            gg = g[g["sample"] == nm].sort_values("group")
            ax.bar(x + off, gg.up_rate * 100, width=0.34, color=col, label=lab)
        ax.axhline(base["disc"] * 100, color=INK, lw=0.8, ls=(0, (3, 2)))
        ax.set_xticks(x)
        ax.set_xticklabels(labs)
        ax.set_ylim(40, 70)
        ax.set_title(NAMES[s], fontsize=9.2, color=INK, loc="left")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.set_axisbelow(True)
    axes[0].yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f} %"))
    axes[0].set_ylabel("Share of next weeks that rose")
    axes[-1].legend(loc="upper left", frameon=False, fontsize=8.5, labelcolor=INK)
    fig.text(0.02, 0.975, "The four signals that passed in 1998–2018 kept their direction after 2018, but too weakly "
             "to confirm", color=INK, fontsize=12, va="top")
    fig.text(0.02, 0.915, "Up-week share by third of each signal (thresholds from 1998–2018). Dashed line: the 1998–2018 "
             "up-week share, 56 %.", color=INK2, fontsize=9, va="top")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.76, bottom=0.1, wspace=0.12)
    fig.savefig(RES / "faded_signals.png")
    plt.close(fig)


if __name__ == "__main__":
    scoreboard()
    models()
    next_week_range()
    faded()
