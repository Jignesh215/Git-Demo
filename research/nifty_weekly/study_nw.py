"""Next-week Nifty direction: the pre-registered tests, models, exploratory families and forecast (PREREGISTRATION.md).

    python research/nifty_weekly/study_nw.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features_nw as FN  # noqa: E402

RES = HERE / "results"
DD = FN.DD
START, SPLIT = pd.Timestamp("1998-01-01"), pd.Timestamp("2018-12-31")
SEED = 20261211
BINARY = {"C1_next_first_week", "C2_next_short_week", "C3_next_monthly_expiry", "T11_supertrend_w"}
M1_FEATS = [f for f in FN.FEATURES if f[0] in "TO" or f in ("V1_atr14_d", "V2_rv20", "V3_rv5_rv20", "V4_range_w",
                                                            "V5_clv_w", "V6_last_day_ret", "C1_next_first_week",
                                                            "C2_next_short_week", "C3_next_monthly_expiry")]
M2_FEATS = M1_FEATS + ["V7_vix", "V8_vix_chg_1w", "V9_vrp", "V10_vix_pctile_1y", "U1_obv_4w", "U2_mfi14_d",
                       "U3_vol_ratio_w", "U4_vs_week_vwap"]


# ---- statistics -----------------------------------------------------------------------------------------------------------
def nw_slope(y: np.ndarray, x: np.ndarray, lags: int = 4) -> tuple[float, float]:
    X = sm.add_constant(x)
    r = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return float(r.params[1]), float(r.pvalues[1])


def zrank(x: pd.Series) -> np.ndarray:
    r = x.rank().to_numpy()
    return (r - r.mean()) / r.std()


def bh(p: np.ndarray, q: float = 0.10) -> np.ndarray:
    n = len(p)
    order = np.argsort(p)
    thresh = q * np.arange(1, n + 1) / n
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(n, bool)
    out[order[:k]] = True
    return out


def kw_perm(y: np.ndarray, g: np.ndarray, reps: int = 5000, seed: int = SEED) -> tuple[float, float]:
    groups = [y[g == k] for k in np.unique(g)]
    h = stats.kruskal(*groups).statistic
    rng = np.random.default_rng(seed)
    cnt = 0
    for _ in range(reps):
        gp = rng.permutation(g)
        cnt += stats.kruskal(*[y[gp == k] for k in np.unique(g)]).statistic >= h
    return float(h), (cnt + 1) / (reps + 1)


# ---- confirmatory tests ---------------------------------------------------------------------------------------------------
def test_signals(F: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    disc = F[(F.end >= START) & (F.end <= SPLIT) & F.target.notna()]
    hold = F[(F.end > SPLIT) & F.target.notna()]
    rows, terc = [], []
    for f in FN.FEATURES:
        r = dict(signal=f)
        if f == "C4_next_month":
            for nm, S in (("disc", disc), ("hold", hold)):
                s = S[[f, "target"]].dropna()
                h, p = kw_perm(100 * s.target.to_numpy(), s[f].to_numpy())
                r.update({f"{nm}_n": len(s), f"{nm}_stat": h, f"{nm}_p": p})
                m = s.groupby(f).target.agg(["size", "mean", lambda x: (x > 0).mean()])
                for mon, mm in m.iterrows():
                    terc.append(dict(signal=f, sample=nm, group=int(mon), n=int(mm["size"]), mean_ret=mm["mean"],
                                     up_rate=mm["<lambda_0>"]))
            r["disc_slope"] = r["hold_slope"] = np.nan
            rows.append(r)
            continue
        cuts = None
        if f not in BINARY:
            cuts = disc[f].dropna().quantile([1 / 3, 2 / 3]).to_numpy()
        for nm, S in (("disc", disc), ("hold", hold)):
            s = S[[f, "target"]].dropna()
            y = 100 * s.target.to_numpy()
            x = s[f].astype(float).to_numpy() if f in BINARY else zrank(s[f])
            slope, p = nw_slope(y, x)
            rho = stats.spearmanr(s[f], s.target).statistic
            r.update({f"{nm}_n": len(s), f"{nm}_slope": slope, f"{nm}_p": p, f"{nm}_rho": rho})
            grp = s[f].astype(int) if f in BINARY else pd.Series(np.digitize(s[f], cuts), index=s.index)
            for k, gs in s.groupby(grp):
                terc.append(dict(signal=f, sample=nm, group=int(k), n=len(gs), mean_ret=gs.target.mean(),
                                 up_rate=(gs.target > 0).mean(), lo=gs[f].min(), hi=gs[f].max()))
        rows.append(r)
    T = pd.DataFrame(rows)
    T["disc_bh"] = bh(T.disc_p.to_numpy())
    same = np.sign(T.disc_slope) == np.sign(T.hold_slope)
    T["hold_p_one"] = np.where(same, T.hold_p / 2, 1 - T.hold_p / 2)
    T.loc[T.signal == "C4_next_month", "hold_p_one"] = T.loc[T.signal == "C4_next_month", "hold_p"]
    T["confirmed"] = T.disc_bh & (T.hold_p_one < 0.05)
    return T, pd.DataFrame(terc)


# ---- composite models -----------------------------------------------------------------------------------------------------
def prep(train: pd.DataFrame, X: pd.DataFrame, feats: list[str]) -> np.ndarray:
    out = np.zeros((len(X), len(feats)))
    for j, f in enumerate(feats):
        if f in BINARY:
            v = X[f].to_numpy(float)
            out[:, j] = np.where(np.isnan(v), 0.0, (v - 0.5) if f != "T11_supertrend_w" else v / 2)
        else:
            ref = np.sort(train[f].dropna().to_numpy())
            v = X[f].to_numpy(float)
            pct = np.searchsorted(ref, v, side="right") / max(len(ref), 1) - 0.5
            out[:, j] = np.where(np.isnan(v), 0.0, pct)
    return out


def fit_predict(train: pd.DataFrame, X: pd.DataFrame, feats: list[str]) -> np.ndarray:
    m = LogisticRegression(C=0.5, max_iter=2000)
    m.fit(prep(train, train, feats), (train.target > 0).astype(int))
    return m.predict_proba(prep(train, X, feats))[:, 1]


def walk_forward(F: pd.DataFrame) -> pd.DataFrame:
    F = F.copy()
    F["next_end"] = F.end.shift(-1)
    hold = F[(F.end > SPLIT) & F.target.notna()].copy()
    for name, feats, t0 in (("M1", M1_FEATS, START), ("M2", M2_FEATS, pd.Timestamp("2010-01-01"))):
        p = np.full(len(hold), np.nan)
        for yr in sorted(hold.end.dt.year.unique()):
            cut = pd.Timestamp(f"{yr}-01-01")
            tr = F[(F.end >= t0) & F.target.notna() & (F.next_end < cut)]
            idx = (hold.end.dt.year == yr).to_numpy()
            p[idx] = fit_predict(tr, hold[idx], feats)
        hold[name] = p
    known = F[F.target.notna() & (F.end >= START)]
    up = (known.target > 0).astype(float).to_numpy()
    ne = known.next_end.to_numpy()
    hold["M0"] = [up[ne <= e].mean() for e in hold.end.to_numpy()]
    return hold


def score(hold: pd.DataFrame) -> pd.DataFrame:
    y = (hold.target > 0).astype(float).to_numpy()
    b0 = (hold.M0.to_numpy() - y) ** 2
    rows = []
    for m in ("M0", "M1", "M2"):
        p = hold[m].to_numpy()
        br = (p - y) ** 2
        d = b0 - br
        if m == "M0":
            dm_p = np.nan
        else:
            t = sm.OLS(d, np.ones(len(d))).fit(cov_type="HAC", cov_kwds={"maxlags": 4})
            dm_p = float(1 - stats.norm.cdf(np.asarray(t.tvalues)[0]))
        pos = np.where(p > 0.5, 1.0, -1.0)
        r = pos * hold.target.to_numpy() - 0.0005 * np.abs(np.diff(np.r_[0.0, pos]))
        eq = np.cumprod(1 + r)
        rows.append(dict(model=m, accuracy=float(((p > 0.5) == (y == 1)).mean()),
                         auc=float(roc_auc_score(y, p)) if m != "M0" else np.nan, brier=float(br.mean()),
                         brier_skill=float(1 - br.mean() / b0.mean()), logloss=float(-np.mean(
                             y * np.log(np.clip(p, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-6, 1)))),
                         dm_p_one=dm_p, ls_total=float(eq[-1] - 1), ls_sharpe=float(r.mean() / r.std() * np.sqrt(52)),
                         share_up_calls=float((p > 0.5).mean())))
    bh_r = hold.target.to_numpy()
    eq = np.cumprod(1 + bh_r)
    rows.append(dict(model="buy_and_hold", accuracy=float((y == 1).mean()), ls_total=float(eq[-1] - 1),
                     ls_sharpe=float(bh_r.mean() / bh_r.std() * np.sqrt(52)), share_up_calls=1.0))
    return pd.DataFrame(rows)


# ---- exploratory families -------------------------------------------------------------------------------------------------
def intraday_features(F: pd.DataFrame) -> pd.DataFrame:
    m = pd.read_parquet(DD / "nifty_15m.parquet")
    m["day"] = m.ts.dt.normalize()
    hm = m.ts.dt.hour * 100 + m.ts.dt.minute
    m = m[(hm >= 915) & (hm <= 1515)]
    d = m.groupby("day").agg(open=("open", "first"), close=("close", "last"))
    c1415 = m[m.ts.dt.hour * 100 + m.ts.dt.minute == 1415].set_index("day").close
    daily = pd.read_parquet(DD / "nifty_daily.parquet").set_index("day")
    d["prev_close"] = daily.close.shift(1).reindex(d.index)
    d["atr"] = (FN.wilder(FN.true_range(daily.high, daily.low, daily.close), 14) / 1).reindex(d.index)
    d["c1415"] = c1415.reindex(d.index)
    out = []
    for _, w in F[F.end >= d.index.min()].iterrows():
        last = w.end
        if last not in d.index:
            continue
        wd = d[(d.index > last - pd.Timedelta(days=7)) & (d.index <= last)]
        out.append(dict(end=last, X1_last_hour_ret=d.close[last] / d.c1415[last] - 1,
                        X2_last_day_oc_atr=(d.close[last] - d.open[last]) / d.atr[last],
                        X3_overnight_sum=float(np.log(wd.open / wd.prev_close).sum())))
    return pd.DataFrame(out)


def option_features(F: pd.DataFrame) -> pd.DataFrame:
    files = sorted((DD.parent / "oi_cpr").glob("opt_*.parquet"))
    exp = {pd.Timestamp(f.stem[4:]): f for f in files}
    daily = pd.read_parquet(DD / "nifty_daily.parquet").set_index("day").close
    rows = []
    for end in F.end[F.end >= pd.Timestamp("2024-12-01")]:
        later = [e for e in sorted(exp) if e > end]
        got = None
        for e in later[:2]:
            o = pd.read_parquet(exp[e])
            o["ts"] = pd.to_datetime(o.ts)
            if o.ts.dt.tz is not None:
                o["ts"] = o.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
            od = o[o.ts.dt.normalize() == end]
            if len(od):
                got = (e, od)
                break
        if got is None:
            continue
        e, od = got
        spot = float(daily.loc[end])
        lastbar = od.sort_values("ts").groupby(["strike", "type"]).tail(1)
        lastbar = lastbar[(lastbar.strike - spot).abs() <= 700]
        ce, pe = lastbar[lastbar.type == "CE"], lastbar[lastbar.type == "PE"]
        if ce.oi.sum() <= 0 or pe.oi.sum() <= 0:
            continue
        rows.append(dict(end=end, expiry=e, Y1_pcr_oi=pe.oi.sum() / ce.oi.sum(),
                         Y3_max_call_oi_dist=(ce.loc[ce.oi.idxmax(), "strike"] - spot) / spot,
                         Y4_max_put_oi_dist=(spot - pe.loc[pe.oi.idxmax(), "strike"]) / spot))
    X = pd.DataFrame(rows)
    if len(X):
        X["Y2_pcr_change"] = X.Y1_pcr_oi.diff()
    return X


def futures_features(F: pd.DataFrame) -> pd.DataFrame:
    import importlib.util
    spec = importlib.util.spec_from_file_location("mb", HERE.parent / "macd_bb_vwap" / "engine_mbv.py")
    mb = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mb)
    rows = []
    ends = F.end[F.end >= pd.Timestamp("2024-12-20")].tolist()
    for prev, end in zip(ends[:-1], ends[1:]):
        exps = [e for e in sorted(f.stem.split("_", 1)[1] for f in mb.DM.glob("NIFTY_*.parquet")) if e > str(end.date())]
        if not exps:
            continue
        x = pd.read_parquet(mb.DM / f"NIFTY_{exps[0]}.parquet")
        x["ts"] = pd.to_datetime(x.ts)
        if x.ts.dt.tz is not None:
            x["ts"] = x.ts.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        a, b = x[x.ts.dt.normalize() == prev], x[x.ts.dt.normalize() == end]
        if not len(a) or not len(b) or a.oi.iloc[-1] <= 0:
            continue
        doi = b.oi.iloc[-1] / a.oi.iloc[-1] - 1
        dpx = b.close.iloc[-1] / a.close.iloc[-1] - 1
        state = ("long build-up" if dpx > 0 and doi > 0 else "short build-up" if dpx <= 0 and doi > 0 else
                 "short covering" if dpx > 0 else "long unwinding")
        rows.append(dict(end=end, Z1_fut_oi_chg=doi, Z2_state=state))
    return pd.DataFrame(rows)


def explore(F: pd.DataFrame, X: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    D = X.merge(F[["end", "target"]], on="end").dropna(subset=["target"])
    out = []
    for c in cols:
        s = D[[c, "target"]].dropna()
        if not pd.api.types.is_numeric_dtype(s[c]):
            for k, g in s.groupby(c):
                out.append(dict(signal=c, group=k, n=len(g), mean_ret=g.target.mean(), up_rate=(g.target > 0).mean()))
            continue
        slope, p = nw_slope(100 * s.target.to_numpy(), zrank(s[c]))
        rho = stats.spearmanr(s[c], s.target).statistic
        grp = pd.qcut(s[c], 3, labels=False, duplicates="drop")
        for k, g in s.groupby(grp):
            out.append(dict(signal=c, group=int(k), n=len(g), mean_ret=g.target.mean(), up_rate=(g.target > 0).mean(),
                            lo=g[c].min(), hi=g[c].max(), rho=rho, p_nw=p, n_all=len(s)))
    return pd.DataFrame(out)


# ---- VIX expected move --------------------------------------------------------------------------------------------------------
def vix_calibration(F: pd.DataFrame) -> pd.DataFrame:
    D = F[F.V7_vix.notna() & F.target.notna() & (F.end >= pd.Timestamp("2010-01-01"))].copy()
    D["days_next"] = D.days.shift(-1).fillna(5)
    D["sd_imp"] = D.V7_vix / 100 * np.sqrt(D.days_next / 252)
    D["absr"] = D.target.abs()
    rows = [dict(group="all", n=len(D), rms_ratio=float(np.sqrt((D.target ** 2).mean() / (D.sd_imp ** 2).mean())),
                 in_1sd=float((D.absr <= D.sd_imp).mean()), in_2sd=float((D.absr <= 2 * D.sd_imp).mean()),
                 median_abs_ret=float(D.absr.median()), median_sd_imp=float(D.sd_imp.median()))]
    for k, g in D.groupby(pd.qcut(D.V7_vix, 3, labels=["low VIX", "mid VIX", "high VIX"]), observed=True):
        rows.append(dict(group=str(k), n=len(g), rms_ratio=float(np.sqrt((g.target ** 2).mean() / (g.sd_imp ** 2).mean())),
                         in_1sd=float((g.absr <= g.sd_imp).mean()), in_2sd=float((g.absr <= 2 * g.sd_imp).mean()),
                         median_abs_ret=float(g.absr.median()), median_sd_imp=float(g.sd_imp.median()),
                         vix_lo=float(g.V7_vix.min()), vix_hi=float(g.V7_vix.max())))
    return pd.DataFrame(rows)


# ---- forecast -----------------------------------------------------------------------------------------------------------------
def next_week_calendar(F: pd.DataFrame) -> dict:
    """The next week's calendar from the exchange holiday list (published in advance; Upstox /v2/market/holidays)."""
    hol = pd.read_csv(DD / "market_holidays.csv", parse_dates=["date"])
    closed = set(hol[hol.closed_exchanges.astype(str).str.contains("NSE")].date)
    last = F.end.iloc[-1]
    mon = last + pd.Timedelta(days=7 - last.weekday())
    days = [d for d in pd.date_range(mon, periods=5) if d not in closed]

    def first_trading_day(d: pd.Timestamp) -> pd.Timestamp:
        x = d.replace(day=1)
        while x.weekday() >= 5 or x in closed:
            x += pd.Timedelta(days=1)
        return x

    def monthly_expiry(d: pd.Timestamp) -> pd.Timestamp:
        wd = 3 if d < pd.Timestamp("2025-09-01") else 1
        x = d + pd.offsets.MonthEnd(0)
        while x.weekday() != wd:
            x -= pd.Timedelta(days=1)
        while x in closed:
            x -= pd.Timedelta(days=1)
        return x

    return dict(C1_next_first_week=float(any(first_trading_day(d) == d for d in days)),
                C2_next_short_week=float(len(days) < 5),
                C3_next_monthly_expiry=float(any(monthly_expiry(d) == d for d in days)),
                C4_next_month=float(mon.month), next_days=len(days), next_start=days[0], next_end=days[-1])


def chain_context(close: float, E: pd.DataFrame) -> dict:
    """Exploratory OI context from the live option chain of the 15 Dec 2026 expiry (after the 11 Dec close)."""
    c = pd.read_csv(DD / "option_chain_2026-12-15_snapshot.csv")
    c = c[(c.strike - close).abs() <= 700]
    ce, pe = c[c.type == "CE"], c[c.type == "PE"]
    out = dict(pcr=pe.oi.sum() / ce.oi.sum(), max_call_strike=float(ce.loc[ce.oi.idxmax(), "strike"]),
               max_put_strike=float(pe.loc[pe.oi.idxmax(), "strike"]))
    out["call_dist"] = (out["max_call_strike"] - close) / close
    out["put_dist"] = (close - out["max_put_strike"]) / close
    for key, sig in (("pcr", "Y1_pcr_oi"), ("call_dist", "Y3_max_call_oi_dist"), ("put_dist", "Y4_max_put_oi_dist")):
        g = E[E.signal == sig].sort_values("group")
        k = int(np.searchsorted(g.hi.to_numpy()[:-1], out[key], side="left"))
        out[f"{key}_third"], out[f"{key}_third_up"], out[f"{key}_third_n"] = k, float(g.up_rate.iloc[k]), int(g.n.iloc[k])
    return out


def forecast(F: pd.DataFrame, T: pd.DataFrame, terc: pd.DataFrame, cal: pd.DataFrame) -> dict:
    F = F.copy()
    F["next_end"] = F.end.shift(-1)
    nw = next_week_calendar(F)
    for k in ("C1_next_first_week", "C2_next_short_week", "C3_next_monthly_expiry", "C4_next_month"):
        F.loc[F.index[-1], k] = nw[k]
    now = F.iloc[[-1]]
    known = F[F.target.notna() & (F.end >= START)]
    base_full = float((known.target > 0).mean())
    base_hold = float((known[known.end > SPLIT].target > 0).mean())
    p1 = float(fit_predict(known, now, M1_FEATS)[0])
    p2 = float(fit_predict(known[known.end >= pd.Timestamp("2010-01-01")], now, M2_FEATS)[0])
    cur = []
    for f in FN.FEATURES:
        v = now[f].iloc[0]
        hist = known[f].dropna()
        pct = float((hist <= v).mean()) if f not in BINARY and f != "C4_next_month" else np.nan
        row = dict(signal=f, value=v, pctile=pct)
        if f not in BINARY and f != "C4_next_month":
            cuts = known[(known.end <= SPLIT)][f].dropna().quantile([1 / 3, 2 / 3]).to_numpy()
            k = int(np.digitize([v], cuts)[0])
            grp = pd.Series(np.digitize(hist, cuts), index=hist.index)
            sel = known.loc[grp.index[grp == k]]
            row.update(third=k, third_n=len(sel), third_up=float((sel.target > 0).mean()))
        elif f in BINARY or f == "C4_next_month":
            sel = known[known[f] == v]
            row.update(third=v, third_n=len(sel), third_up=float((sel.target > 0).mean()))
        cur.append(row)
    close, vix = float(now.close.iloc[0]), float(now.V7_vix.iloc[0])
    sd = vix / 100 * np.sqrt(5 / 252)
    ratio = float(cal.loc[cal.group == "all", "rms_ratio"].iloc[0])
    return dict(close=close, vix=vix, base_full=base_full, base_hold=base_hold, M0=base_full, M1=p1, M2=p2,
                sd_imp=sd, ratio=ratio, current=pd.DataFrame(cur), n_known=len(known), **{f"next_{k}": v for k, v in
                                                                                         nw.items()})


def main() -> None:
    F = pd.read_csv(RES / "weekly_features.csv", parse_dates=["end"])
    T, terc = test_signals(F)
    T.to_csv(RES / "signal_tests.csv", index=False)
    terc.to_csv(RES / "signal_thirds.csv", index=False)
    hold = walk_forward(F)
    hold[["end", "target", "M0", "M1", "M2"]].to_csv(RES / "holdout_predictions.csv", index=False)
    S = score(hold)
    S.to_csv(RES / "model_scores.csv", index=False)
    intr = intraday_features(F)
    opt = option_features(F)
    fut = futures_features(F)
    E = pd.concat([explore(F, intr, ["X1_last_hour_ret", "X2_last_day_oc_atr", "X3_overnight_sum"]),
                   explore(F, opt, ["Y1_pcr_oi", "Y2_pcr_change", "Y3_max_call_oi_dist", "Y4_max_put_oi_dist"]),
                   explore(F, fut, ["Z1_fut_oi_chg", "Z2_state"])])
    E.to_csv(RES / "exploratory.csv", index=False)
    for nm, X in (("intraday", intr), ("options", opt), ("futures", fut)):
        X.to_csv(RES / f"exploratory_{nm}_features.csv", index=False)
    cal = vix_calibration(F)
    cal.to_csv(RES / "vix_calibration.csv", index=False)
    fc = forecast(F, T, terc, cal)
    fc["current"].to_csv(RES / "forecast_inputs.csv", index=False)
    cc = chain_context(fc["close"], E)
    pd.Series(cc).to_csv(RES / "forecast_oi_context.csv", header=["value"])
    print(cc)
    pd.Series({k: v for k, v in fc.items() if k != "current"}).to_csv(RES / "forecast.csv", header=["value"])

    pd.set_option("display.width", 250)
    known = F[F.target.notna() & (F.end >= START)]
    for nm, S_ in (("discovery", known[known.end <= SPLIT]), ("holdout", known[known.end > SPLIT])):
        print(nm, len(S_), "weeks, up-rate", round((S_.target > 0).mean(), 4), "mean", round(S_.target.mean() * 100, 3),
              "% sd", round(S_.target.std() * 100, 3))
    print(T[["signal", "disc_n", "disc_slope", "disc_p", "disc_rho", "disc_bh", "hold_n", "hold_slope", "hold_p",
             "hold_rho", "hold_p_one", "confirmed"]].to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print(S.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print(cal.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    print({k: v for k, v in fc.items() if k != "current"})


if __name__ == "__main__":
    main()
