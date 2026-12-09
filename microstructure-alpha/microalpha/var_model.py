"""Hasbrouck (1991) VAR for the price impact of trades, extended with the
Dufour & Engle (2000) dependence on the time between trades.

Event time t = trade number within a symbol-day. r is the quote-midpoint
revision that follows trade t (bps), x the signed trade, ld the centred log
duration before the trade. (PAPER xxvii, xxx, xxxii, xxxvii, xliv)

  r_t = c_r + sum_{i=1..p} a_i r_{t-i} + sum_{i=0..p} (b_i + g_i ld_{t-i}) x_{t-i} + v1_t
  x_t = c_x + sum_{i=1..p} c_i r_{t-i} + sum_{i=1..p} (d_i + h_i ld_{t-i}) x_{t-i} + v2_t

With g = h = 0 this is exactly Hasbrouck's two-equation model. Because x_t
enters the quote equation contemporaneously, v1 and v2 are orthogonal, which
is identical to a reduced-form VAR with a Cholesky ordering trade-first: the
"orthogonalized impulse responses" of PAPER xxix.

Lags never cross a day boundary: the first p trades of each day are used only
as lags, never as dependent observations.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import VARConfig

_GROUP = ["symbol", "day"]


# --------------------------------------------------------------------------- #
# helpers                                                                      #
# --------------------------------------------------------------------------- #
def _lag(arr: np.ndarray, i: int) -> np.ndarray:
    if i == 0:
        return arr
    out = np.full(arr.shape, np.nan)
    out[i:] = arr[:-i]
    return out


def _ols(X: np.ndarray, y: np.ndarray):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    xtx_inv = np.linalg.pinv(X.T @ X)
    meat = (X * (resid**2)[:, None]).T @ X
    cov_hc0 = xtx_inv @ meat @ xtx_inv * n / max(n - k, 1)  # HC1
    se = np.sqrt(np.maximum(np.diag(cov_hc0), 0.0))
    tss = np.sum((y - y.mean()) ** 2)
    r2 = 1.0 - np.sum(resid**2) / tss if tss > 0 else np.nan
    return beta, se, resid, r2


def _sorted(events: pd.DataFrame) -> pd.DataFrame:
    ev = events.sort_values(["symbol", "day", "ts"], kind="stable").reset_index(drop=True)
    ev["pos"] = ev.groupby(_GROUP, sort=False).cumcount()
    return ev


def make_x(sign: np.ndarray, size: np.ndarray, mode: str, size_scale: float) -> np.ndarray:
    sign = sign.astype(float)
    if mode == "sign":
        return sign
    if mode == "signed_volume":
        return sign * size / size_scale
    if mode == "signed_sqrt_volume":
        return sign * np.sqrt(size / size_scale)
    raise ValueError(f"unknown x_mode {mode!r}")


def _design(r, x, ld, pos, p, intercept, duration, min_pos, trend=None):
    """Regressor matrices for both equations, on rows with pos >= min_pos."""
    xld = x * ld
    cols_r, names_r, cols_x, names_x = [], [], [], []
    if intercept:
        one = np.ones_like(r)
        cols_r.append(one), names_r.append("const")
        cols_x.append(one), names_x.append("const")
    if trend is not None:
        cols_r.append(trend), names_r.append("trend")
        cols_x.append(trend), names_x.append("trend")
    for i in range(1, p + 1):
        cols_r.append(_lag(r, i)), names_r.append(f"r_l{i}")
        cols_x.append(_lag(r, i)), names_x.append(f"r_l{i}")
    for i in range(0, p + 1):
        cols_r.append(_lag(x, i)), names_r.append(f"x_l{i}")
        if i > 0:
            cols_x.append(_lag(x, i)), names_x.append(f"x_l{i}")
    if duration:
        for i in range(0, p + 1):
            cols_r.append(_lag(xld, i)), names_r.append(f"xld_l{i}")
            if i > 0:
                cols_x.append(_lag(xld, i)), names_x.append(f"xld_l{i}")
    Xr = np.column_stack(cols_r)
    Xx = np.column_stack(cols_x)
    keep = (pos >= max(min_pos, p)) & np.isfinite(Xr).all(1) & np.isfinite(r) & np.isfinite(x)
    return Xr[keep], r[keep], names_r, Xx[keep], x[keep], names_x


# --------------------------------------------------------------------------- #
# fitted model                                                                 #
# --------------------------------------------------------------------------- #
@dataclass
class VARFit:
    p: int
    x_mode: str
    size_scale: float
    ld_mean: float
    duration_interaction: bool
    names_r: list
    names_x: list
    coef_r: np.ndarray
    coef_x: np.ndarray
    se_r: np.ndarray
    se_x: np.ndarray
    sigma2_r: float      # variance of v1 (non-trade / public information)
    sigma2_x: float      # variance of v2 (trade innovation)
    r2_r: float
    r2_x: float
    n_obs: int
    aic: float
    bic: float
    permanent_horizon: int = 100

    # ----- coefficient views ------------------------------------------------
    def _get(self, eq: str, name: str) -> float:
        names, coef = (self.names_r, self.coef_r) if eq == "r" else (self.names_x, self.coef_x)
        return float(coef[names.index(name)]) if name in names else 0.0

    @property
    def a(self):
        return np.array([self._get("r", f"r_l{i}") for i in range(1, self.p + 1)])

    @property
    def b(self):
        return np.array([self._get("r", f"x_l{i}") for i in range(0, self.p + 1)])

    @property
    def g(self):
        return np.array([self._get("r", f"xld_l{i}") for i in range(0, self.p + 1)])

    @property
    def c(self):
        return np.array([self._get("x", f"r_l{i}") for i in range(1, self.p + 1)])

    @property
    def d(self):
        return np.array([self._get("x", f"x_l{i}") for i in range(1, self.p + 1)])

    @property
    def h(self):
        return np.array([self._get("x", f"xld_l{i}") for i in range(1, self.p + 1)])

    # ----- impulse responses -----------------------------------------------
    def irf(self, horizon: int | None = None, shock: str = "trade", size: float = 1.0,
            ld_dev: float = 0.0) -> pd.DataFrame:
        """Response of r and x to a single innovation at h = 0.

        shock = "trade" (v2) or "quote" (v1). ld_dev conditions on a duration
        level (log deviation from the training mean) held constant.
        """
        H = self.permanent_horizon if horizon is None else horizon
        a, b, c, d = self.a, self.b, self.c, self.d
        g, hh = self.g * ld_dev, self.h * ld_dev
        p = self.p
        R = np.zeros(H + 1)
        X = np.zeros(H + 1)
        for t in range(H + 1):
            if t == 0:
                X[0] = size if shock == "trade" else 0.0
            else:
                xv = 0.0
                for i in range(1, p + 1):
                    if t - i >= 0:
                        xv += c[i - 1] * R[t - i] + (d[i - 1] + hh[i - 1]) * X[t - i]
                X[t] = xv
            rv = size if (shock == "quote" and t == 0) else 0.0
            for i in range(0, p + 1):
                if t - i >= 0:
                    rv += (b[i] + g[i]) * X[t - i]
                    if i >= 1:
                        rv += a[i - 1] * R[t - i]
            R[t] = rv
        return pd.DataFrame({"h": np.arange(H + 1), "r": R, "cum_r": np.cumsum(R), "x": X})

    def irf_table(self, horizon: int = 12, orthogonalized: bool = True, ld_dev: float = 0.0):
        """PAPER xxix/xxxix: orthogonalized IRF (one-s.d. trade shock) over 12 lags."""
        size = np.sqrt(self.sigma2_x) if orthogonalized else 1.0
        return self.irf(horizon, "trade", size, ld_dev)

    def permanent_impact(self, ld_dev: float = 0.0) -> float:
        """Long-run quote revision (bps) caused by a unit trade innovation."""
        return float(self.irf(self.permanent_horizon, "trade", 1.0, ld_dev)["cum_r"].iloc[-1])

    def immediate_impact(self, ld_dev: float = 0.0) -> float:
        """Part of the permanent impact incorporated by the first quote revision."""
        return float(self.irf(0, "trade", 1.0, ld_dev)["r"].iloc[0])

    def impact_half_life(self, ld_dev: float = 0.0) -> int:
        """Trades until half of the permanent impact is in the quotes (PAPER xxxiii)."""
        cum = self.irf(self.permanent_horizon, "trade", 1.0, ld_dev)["cum_r"].to_numpy()
        total = cum[-1]
        if total == 0:
            return 0
        return int(np.argmax(cum / total >= 0.5))

    def information_share(self, ld_dev: float = 0.0) -> float:
        """Hasbrouck's R^2_w: share of efficient-price variance due to trades."""
        ax = self.permanent_impact(ld_dev)
        ar = float(self.irf(self.permanent_horizon, "quote", 1.0, ld_dev)["cum_r"].iloc[-1])
        num = ax**2 * self.sigma2_x
        den = num + ar**2 * self.sigma2_r
        return float(num / den) if den > 0 else np.nan

    # ----- forecasting -----------------------------------------------------
    def forecast_cum(self, R_hist: np.ndarray, X_hist: np.ndarray, LD_hist: np.ndarray,
                     horizon: int, ld_future: np.ndarray | float = 0.0,
                     use_constants: bool = False) -> np.ndarray:
        """E[r_{t+1} + ... + r_{t+H} | information at t], vectorised over rows.

        *_hist[:, j] holds the value at t-j (j = 0..p-1); LD values are centred
        (log duration minus ``ld_mean``). Future durations are assumed equal to
        ``ld_future``. Constants are excluded by default so the signal comes from
        order-flow dynamics, not from drift in the training sample.
        """
        p = self.p
        n = R_hist.shape[0]
        a, b, c, d = self.a, self.b, self.c, self.d
        g, hh = (self.g, self.h) if self.duration_interaction else (np.zeros(p + 1), np.zeros(p))
        cr = self._get("r", "const") if use_constants else 0.0
        cx = self._get("x", "const") if use_constants else 0.0
        ldf = np.broadcast_to(np.asarray(ld_future, float), (n,))
        rs = [R_hist[:, j].astype(float) for j in range(p)]   # rs[0] = most recent
        xs = [X_hist[:, j].astype(float) for j in range(p)]
        ls = [LD_hist[:, j].astype(float) for j in range(p)]
        cum = np.zeros(n)
        for _ in range(horizon):
            xn = np.full(n, cx)
            for i in range(1, p + 1):
                xn += c[i - 1] * rs[i - 1] + (d[i - 1] + hh[i - 1] * ls[i - 1]) * xs[i - 1]
            rn = np.full(n, cr) + (b[0] + g[0] * ldf) * xn
            for i in range(1, p + 1):
                rn += a[i - 1] * rs[i - 1] + (b[i] + g[i] * ls[i - 1]) * xs[i - 1]
            cum += rn
            rs = [rn] + rs[:-1]
            xs = [xn] + xs[:-1]
            ls = [ldf.copy()] + ls[:-1]
        return cum

    # ----- model acceptance (STRATEGY.md 5.4) -------------------------------
    def acceptance(self, min_t_b0: float = 3.0, irf_tol: float = 0.01) -> dict:
        """Checks a fit must pass before the stock is traded on the next day."""
        perm = self.permanent_impact()
        t_b0 = self.coef_r[self.names_r.index("x_l0")] / self.se_r[self.names_r.index("x_l0")]
        r12 = float(self.irf(12)["r"].iloc[-1])
        checks = {
            "positive_impact": perm > 0,
            "b0_significant": bool(t_b0 > min_t_b0),
            "irf_converged_by_12": bool(abs(r12) < irf_tol * abs(perm)) if perm != 0 else False,
            "stable_sign_persistence": bool(np.sum(self.d) < 1.0),
        }
        checks["passed"] = all(checks.values())
        return checks

    # ----- reporting -------------------------------------------------------
    def coef_table(self) -> pd.DataFrame:
        rows = []
        for eq, names, coef, se in (("quote_revision r", self.names_r, self.coef_r, self.se_r),
                                    ("trade x", self.names_x, self.coef_x, self.se_x)):
            for n_, c_, s_ in zip(names, coef, se):
                rows.append({"equation": eq, "term": n_, "coef": c_, "se_hc1": s_,
                             "t": c_ / s_ if s_ > 0 else np.nan})
        return pd.DataFrame(rows)

    def summary(self) -> dict:
        out = {
            "lags": self.p,
            "n_obs": self.n_obs,
            "permanent_impact_bps": self.permanent_impact(),
            "immediate_impact_bps": self.immediate_impact(),
            "impact_half_life_trades": self.impact_half_life(),
            "information_share_R2w": self.information_share(),
            "r2_quote_eq": self.r2_r,
            "r2_trade_eq": self.r2_x,
        }
        if self.duration_interaction:
            out["permanent_impact_fast_bps"] = self.permanent_impact(ld_dev=-1.0)
            out["permanent_impact_slow_bps"] = self.permanent_impact(ld_dev=+1.0)
        return out


# --------------------------------------------------------------------------- #
# estimator                                                                    #
# --------------------------------------------------------------------------- #
class HasbrouckVAR:
    def __init__(self, cfg: VARConfig | None = None, lags: int | None = None):
        self.cfg = cfg or VARConfig()
        self.p = int(lags if lags is not None else self.cfg.lags)

    def _arrays(self, ev: pd.DataFrame, size_scale: float, ld_mean: float):
        r = ev["r"].to_numpy(float)
        x = make_x(ev["sign"].to_numpy(), ev["size"].to_numpy(float), self.cfg.x_mode, size_scale)
        ld = ev["log_duration"].to_numpy(float) - ld_mean
        if not self.cfg.duration_interaction:
            ld = np.zeros_like(ld)
        return r, x, ld, ev["pos"].to_numpy()

    def fit(self, events: pd.DataFrame, min_pos: int = 0) -> VARFit:
        ev = _sorted(events)
        size_scale = float(np.median(ev["size"])) or 1.0
        ld_mean = float(ev["log_duration"].mean())
        r, x, ld, pos = self._arrays(ev, size_scale, ld_mean)
        Xr, yr, names_r, Xx, yx, names_x = _design(
            r, x, ld, pos, self.p, self.cfg.intercept, self.cfg.duration_interaction, min_pos
        )
        if len(yr) <= Xr.shape[1] + 10:
            raise ValueError(f"not enough observations ({len(yr)}) to fit VAR({self.p})")
        br, ser, er, r2r = _ols(Xr, yr)
        bx, sex, ex, r2x = _ols(Xx, yx)
        n = len(yr)
        resid = np.column_stack([er, ex])
        sig = resid.T @ resid / n
        logdet = np.log(np.linalg.det(sig))
        k = Xr.shape[1] + Xx.shape[1]
        return VARFit(
            p=self.p, x_mode=self.cfg.x_mode, size_scale=size_scale, ld_mean=ld_mean,
            duration_interaction=self.cfg.duration_interaction,
            names_r=names_r, names_x=names_x, coef_r=br, coef_x=bx, se_r=ser, se_x=sex,
            sigma2_r=float(er @ er / max(n - Xr.shape[1], 1)),
            sigma2_x=float(ex @ ex / max(n - Xx.shape[1], 1)),
            r2_r=float(r2r), r2_x=float(r2x), n_obs=n,
            aic=float(logdet + 2 * k / n), bic=float(logdet + k * np.log(n) / n),
            permanent_horizon=self.cfg.permanent_horizon,
        )

    # ----- state for forecasting --------------------------------------------
    def state(self, fit: VARFit, events: pd.DataFrame, ewm_halflife: float = 20.0):
        """History matrices for :meth:`VARFit.forecast_cum`, one row per event.

        Rows without p trades of same-day history get NaN. Also returns the
        causal EWMA of centred log duration (expected future duration).
        """
        ev = events  # must already be sorted by symbol, day, ts
        r = ev["r"].to_numpy(float)
        x = make_x(ev["sign"].to_numpy(), ev["size"].to_numpy(float), fit.x_mode, fit.size_scale)
        ld = ev["log_duration"].to_numpy(float) - fit.ld_mean
        if not fit.duration_interaction:
            ld = np.zeros_like(ld)
        pos = ev.groupby(_GROUP, sort=False).cumcount().to_numpy()
        p = fit.p
        R = np.column_stack([_lag(r, j) for j in range(p)])
        X = np.column_stack([_lag(x, j) for j in range(p)])
        L = np.column_stack([_lag(ld, j) for j in range(p)])
        bad = pos < p - 1
        R[bad], X[bad], L[bad] = np.nan, np.nan, np.nan
        ld_ewm = (
            pd.Series(ld, index=ev.index)
            .groupby([ev["symbol"], ev["day"]], sort=False)
            .transform(lambda s: s.ewm(halflife=ewm_halflife).mean())
            .to_numpy()
        )
        return R, X, L, ld_ewm


def select_lags(events: pd.DataFrame, max_lags: int = 10, cfg: VARConfig | None = None) -> pd.DataFrame:
    """PAPER xxv/xxviii: AIC / BIC on a common sample for p = 1..max_lags."""
    cfg = cfg or VARConfig()
    rows = []
    for p in range(1, max_lags + 1):
        f = HasbrouckVAR(cfg, lags=p).fit(events, min_pos=max_lags)
        rows.append({"lags": p, "aic": f.aic, "bic": f.bic, "n_obs": f.n_obs})
    return pd.DataFrame(rows)


def specification_check(events: pd.DataFrame, max_lags: int = 10,
                        cfg: VARConfig | None = None) -> dict:
    """Lag length, need for a linear trend and an intercept (PAPER xxv, xxviii)."""
    cfg = cfg or VARConfig()
    ic = select_lags(events, max_lags, cfg)
    p_aic = int(ic.loc[ic["aic"].idxmin(), "lags"])
    p_bic = int(ic.loc[ic["bic"].idxmin(), "lags"])

    ev = _sorted(events)
    size_scale = float(np.median(ev["size"])) or 1.0
    model = HasbrouckVAR(cfg, lags=cfg.lags)
    r, x, ld, pos = model._arrays(ev, size_scale, float(ev["log_duration"].mean()))
    trend = pos / 1_000.0  # event counter within the day
    Xr, yr, nr, Xx, yx, nx = _design(r, x, ld, pos, model.p, True, cfg.duration_interaction, 0, trend)
    br, ser, *_ = _ols(Xr, yr)
    bx, sex, *_ = _ols(Xx, yx)
    t_trend_r = br[nr.index("trend")] / ser[nr.index("trend")]
    t_trend_x = bx[nx.index("trend")] / sex[nx.index("trend")]
    t_const_r = br[nr.index("const")] / ser[nr.index("const")]
    t_const_x = bx[nx.index("const")] / sex[nx.index("const")]
    return {
        "ic_table": ic,
        "lags_aic": p_aic,
        "lags_bic": p_bic,
        "t_trend_quote_eq": float(t_trend_r),
        "t_trend_trade_eq": float(t_trend_x),
        "t_const_quote_eq": float(t_const_r),
        "t_const_trade_eq": float(t_const_x),
        "use_trend": bool(max(abs(t_trend_r), abs(t_trend_x)) > 2.0),
        "use_intercept": bool(max(abs(t_const_r), abs(t_const_x)) > 2.0),
    }
