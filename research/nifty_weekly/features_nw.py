"""Weekly feature table for the next-week Nifty direction study.

Every feature of week w uses only data up to the last close of week w. The target is the next week's close-to-close
return. Calendar features describe the NEXT week (its trading days and expiries are published in advance).
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DD = HERE.parent / "data_cache" / "nifty_weekly"
RES = HERE / "results"


# ---- indicator helpers ----------------------------------------------------------------------------------------------------
def wilder(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(alpha=1.0 / n, adjust=False).mean()


def rsi(close: pd.Series, n: int) -> pd.Series:
    d = close.diff()
    up, dn = wilder(d.clip(lower=0), n), wilder((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def true_range(h: pd.Series, l: pd.Series, c: pd.Series) -> pd.Series:
    pc = c.shift(1)
    return pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)


def pct_b(c: pd.Series, n: int = 20, k: float = 2.0) -> pd.Series:
    m, s = c.rolling(n).mean(), c.rolling(n).std(ddof=0)
    return (c - (m - k * s)) / (2 * k * s)


def adx_signed(h: pd.Series, l: pd.Series, c: pd.Series, n: int = 14) -> pd.Series:
    up, dn = h.diff(), -l.diff()
    pdm = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), index=h.index)
    mdm = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), index=h.index)
    atr = wilder(true_range(h, l, c), n)
    pdi, mdi = 100 * wilder(pdm, n) / atr, 100 * wilder(mdm, n) / atr
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi)
    return wilder(dx, n) * np.sign(pdi - mdi)


def supertrend_dir(h: pd.Series, l: pd.Series, c: pd.Series, n: int = 10, k: float = 3.0) -> pd.Series:
    atr = wilder(true_range(h, l, c), n)
    hl2 = (h + l) / 2
    ub, lb = (hl2 + k * atr).to_numpy(), (hl2 - k * atr).to_numpy()
    cc = c.to_numpy()
    fub, flb, d = ub.copy(), lb.copy(), np.ones(len(c))
    for i in range(1, len(c)):
        fub[i] = ub[i] if (ub[i] < fub[i - 1] or cc[i - 1] > fub[i - 1]) else fub[i - 1]
        flb[i] = lb[i] if (lb[i] > flb[i - 1] or cc[i - 1] < flb[i - 1]) else flb[i - 1]
        if d[i - 1] == 1:
            d[i] = -1 if cc[i] < flb[i] else 1
        else:
            d[i] = 1 if cc[i] > fub[i] else -1
    out = pd.Series(d, index=c.index)
    out.iloc[: n] = np.nan
    return out


def split_adjust(d: pd.DataFrame) -> tuple[pd.DataFrame, list]:
    """Back-adjust a share split (close-to-close ratio far from 1 with a matching volume jump)."""
    d = d.copy()
    r = d.close / d.close.shift(1)
    events = []
    for i in np.where((r < 0.4) | (r > 2.5))[0]:
        f = round(1 / r.iloc[i]) if r.iloc[i] < 1 else 1 / round(r.iloc[i])
        events.append((d.day.iloc[i].date(), float(r.iloc[i]), f))
        d.loc[d.index[:i], ["open", "high", "low", "close"]] /= f
        d.loc[d.index[:i], "volume"] *= f
    return d, events


# ---- weekly table ---------------------------------------------------------------------------------------------------------
def build() -> tuple[pd.DataFrame, dict]:
    # vendor duplicates: 3 VIX days in mid-2015 carry two conflicting rows, 1 NIFTYBEES day two identical rows;
    # rule fixed before any test: keep the last row of each day
    n = pd.read_parquet(DD / "nifty_daily.parquet").sort_values("day").drop_duplicates("day", keep="last")
    v = pd.read_parquet(DD / "vix_daily.parquet").sort_values("day")
    dup_vix = sorted(v.day[v.day.duplicated()].dt.date.unique())
    v = v.drop_duplicates("day", keep="last")
    bb = pd.read_parquet(DD / "niftybees_daily.parquet").sort_values("day").drop_duplicates("day", keep="last")
    n, v, bb = (x.reset_index(drop=True) for x in (n, v, bb))
    b, splits = split_adjust(bb)
    info = dict(bees_splits=splits, vix_duplicate_days=dup_vix)

    # daily Nifty indicators
    c = n.close
    lr = np.log(c).diff()
    n["sma50"], n["sma200"] = c.rolling(50).mean(), c.rolling(200).mean()
    n["ema20"], n["ema50"] = c.ewm(span=20, adjust=False).mean(), c.ewm(span=50, adjust=False).mean()
    n["rsi14"], n["rsi2"] = rsi(c, 14), rsi(c, 2)
    n["pctb"] = pct_b(c)
    n["atr14"] = wilder(true_range(n.high, n.low, c), 14) / c
    n["rv20"] = lr.rolling(20).std() * np.sqrt(252)
    n["rv5"] = lr.rolling(5).std() * np.sqrt(252)
    n["ret1d"] = c.pct_change()
    iso = n.day.dt.isocalendar()
    n["wk"] = iso.year.astype(int) * 100 + iso.week.astype(int)

    # weekly bars
    g = n.groupby("wk")
    W = pd.DataFrame({"start": g.day.first(), "end": g.day.last(), "days": g.size(), "open": g.open.first(),
                      "high": g.high.max(), "low": g.low.min(), "close": g.close.last()}).reset_index()
    last = n.groupby("wk").tail(1).set_index("wk")
    for col in ("sma50", "sma200", "ema20", "ema50", "rsi14", "rsi2", "pctb", "atr14", "rv20", "rv5", "ret1d"):
        W[col] = W.wk.map(last[col])
    C = W.close
    W["target"] = C.shift(-1) / C - 1                                        # next week's return
    for k in (1, 4, 13, 26, 52):
        W[f"r{k}"] = C / C.shift(k) - 1

    # confirmatory features (names match PREREGISTRATION.md)
    F = pd.DataFrame({"wk": W.wk, "end": W.end})
    F["T1_ret1w"], F["T2_ret4w"], F["T3_ret13w"], F["T4_ret26w"], F["T5_ret52w"] = W.r1, W.r4, W.r13, W.r26, W.r52
    F["T6_vs_sma50"] = C / W.sma50 - 1
    F["T7_vs_sma200"] = C / W.sma200 - 1
    F["T8_ema20_50"] = W.ema20 / W.ema50 - 1
    ema12, ema26 = C.ewm(span=12, adjust=False).mean(), C.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    F["T9_macd_hist_w"] = (macd - macd.ewm(span=9, adjust=False).mean()) / C
    F["T10_adx_signed_w"] = adx_signed(W.high, W.low, C)
    F["T11_supertrend_w"] = supertrend_dir(W.high, W.low, C)
    F["T12_from_52w_high"] = C / W.high.rolling(52).max() - 1
    s, streak = np.sign(W.r1).fillna(0).to_numpy(), np.zeros(len(W))
    for i in range(1, len(W)):
        streak[i] = (streak[i - 1] + s[i]) if (s[i] != 0 and np.sign(streak[i - 1]) == s[i]) else s[i]
    F["T13_streak"] = streak
    F["O1_rsi14_d"], F["O3_rsi2_d"], F["O4_pctb_d"] = W.rsi14, W.rsi2, W.pctb
    F["O2_rsi14_w"] = rsi(C, 14)
    F["O5_pctb_w"] = pct_b(C)
    F["O6_ret1w_z"] = W.r1 / W.r1.shift(1).rolling(52).std()
    F["V1_atr14_d"], F["V2_rv20"] = W.atr14, W.rv20
    F["V3_rv5_rv20"] = W.rv5 / W.rv20
    F["V4_range_w"] = (W.high - W.low) / C
    F["V5_clv_w"] = (C - W.low) / (W.high - W.low)
    F["V6_last_day_ret"] = W.ret1d

    # VIX at the week's last trading day (last value on or before it)
    vv = v.set_index("day").close
    vix_end = vv.reindex(W.end, method="ffill").to_numpy()
    F["V7_vix"] = vix_end
    F["V8_vix_chg_1w"] = np.log(F.V7_vix / F.V7_vix.shift(1))
    F["V9_vrp"] = F.V7_vix - 100 * W.rv20
    pr = vv.rolling(252, min_periods=200).apply(lambda a: (a[:-1] < a[-1]).mean(), raw=True)
    F["V10_vix_pctile_1y"] = pr.reindex(W.end, method="ffill").to_numpy()
    F.loc[W.end < v.day.min(), ["V7_vix", "V8_vix_chg_1w", "V9_vrp", "V10_vix_pctile_1y"]] = np.nan

    # NIFTYBEES volume features (volume proxy)
    bc, bv = b.close, b.volume
    obv = (np.sign(bc.diff()).fillna(0) * bv).cumsum()
    tp = (b.high + b.low + bc) / 3
    mf = tp * bv
    pos = mf.where(tp.diff() > 0, 0.0).rolling(14).sum()
    neg = mf.where(tp.diff() < 0, 0.0).rolling(14).sum()
    b["mfi14"] = 100 - 100 / (1 + pos / neg.replace(0, np.nan))
    b["obv"] = obv
    b["adv20"] = bv.rolling(20).mean()
    iso_b = b.day.dt.isocalendar()
    b["wk"] = iso_b.year.astype(int) * 100 + iso_b.week.astype(int)
    b["tpv"] = tp * bv
    gb = b.groupby("wk")
    B = pd.DataFrame({"vol": gb.volume.sum(), "tpv": gb.tpv.sum(), "close": gb.close.last(), "obv": gb.obv.last(),
                      "adv20": gb.adv20.last(), "mfi14": gb.mfi14.last()})
    B["U1_obv_4w"] = (B.obv - B.obv.shift(4)) / (B.adv20 * 20)
    B["U2_mfi14_d"] = B.mfi14
    B["U3_vol_ratio_w"] = B.vol / B.vol.shift(1).rolling(20).mean()
    B["U4_vs_week_vwap"] = B.close / (B.tpv / B.vol) - 1
    F = F.merge(B[["U1_obv_4w", "U2_mfi14_d", "U3_vol_ratio_w", "U4_vs_week_vwap"]], left_on="wk", right_index=True,
                how="left")

    # calendar features of the NEXT week
    n["month"] = n.day.dt.to_period("M")
    first_days = set(n.groupby("month").day.min())
    W["has_first_day"] = W.wk.map(n.groupby("wk").day.apply(lambda s: bool(set(s) & first_days)))
    exp_days = set()
    for m, gm in n.groupby("month"):
        p = m.to_timestamp()
        wd = 3 if p < pd.Timestamp("2025-09-01") else 1                          # Thursday, then Tuesday
        cand = pd.date_range(p, p + pd.offsets.MonthEnd(0))
        last_wd = max(dd for dd in cand if dd.weekday() == wd)
        tdays = gm.day[gm.day <= last_wd]
        if len(tdays):
            exp_days.add(tdays.max())
    W["has_monthly_expiry"] = W.wk.map(n.groupby("wk").day.apply(lambda s: bool(set(s) & exp_days)))
    F["C1_next_first_week"] = W.has_first_day.shift(-1).astype(float)
    F["C2_next_short_week"] = (W.days.shift(-1) < 5).astype(float)
    F["C3_next_monthly_expiry"] = W.has_monthly_expiry.shift(-1).astype(float)
    F["C4_next_month"] = W.start.shift(-1).dt.month
    for col in ("C1_next_first_week", "C2_next_short_week", "C3_next_monthly_expiry", "C4_next_month"):
        F.loc[W.start.shift(-1).isna(), col] = np.nan
    F["target"] = W.target
    F["close"], F["next_close"] = C, C.shift(-1)
    F["days"] = W.days
    return F, info


FEATURES = ["C1_next_first_week", "C2_next_short_week", "C3_next_monthly_expiry", "C4_next_month",
            "T1_ret1w", "T2_ret4w", "T3_ret13w", "T4_ret26w", "T5_ret52w", "T6_vs_sma50", "T7_vs_sma200",
            "T8_ema20_50", "T9_macd_hist_w", "T10_adx_signed_w", "T11_supertrend_w", "T12_from_52w_high",
            "T13_streak", "O1_rsi14_d", "O2_rsi14_w", "O3_rsi2_d", "O4_pctb_d", "O5_pctb_w", "O6_ret1w_z",
            "V1_atr14_d", "V2_rv20", "V3_rv5_rv20", "V4_range_w", "V5_clv_w", "V6_last_day_ret", "V7_vix",
            "V8_vix_chg_1w", "V9_vrp", "V10_vix_pctile_1y", "U1_obv_4w", "U2_mfi14_d", "U3_vol_ratio_w",
            "U4_vs_week_vwap"]


if __name__ == "__main__":
    F, info = build()
    RES.mkdir(exist_ok=True)
    F.to_csv(RES / "weekly_features.csv", index=False)
    print("weeks", len(F), F.end.min().date(), "->", F.end.max().date(), "| NIFTYBEES splits", info["bees_splits"],
          "| VIX duplicate days", info["vix_duplicate_days"])
    cov = pd.DataFrame({"first_week": [F.loc[F[f].notna(), "end"].min().date() for f in FEATURES],
                        "weeks": [int(F[f].notna().sum()) for f in FEATURES]}, index=FEATURES)
    cov.to_csv(RES / "feature_coverage.csv")
    print(cov.to_string())
