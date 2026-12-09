import numpy as np
import pandas as pd

from microalpha.config import VARConfig
from microalpha.var_model import HasbrouckVAR, _lag, select_lags, specification_check

NO_DUR = VARConfig(duration_interaction=False)


def _panel_from_arrays(r, x, n_days):
    n = len(r)
    per = n // n_days
    days = np.repeat(pd.bdate_range("2026-01-05", periods=n_days), per)[:n]
    ts = []
    for k in range(n_days):
        ts.append(days[k * per] + pd.Timedelta(hours=9, minutes=20)
                  + pd.to_timedelta(np.arange(per), unit="s"))
    return pd.DataFrame({
        "symbol": "S", "day": days, "ts": np.concatenate(ts)[:n], "r": r,
        "sign": np.sign(x), "size": np.abs(x), "log_duration": 0.0,
    })


def _simulate_structural(n=60_000, seed=0):
    """r_t = .2 r_{t-1} + 1.5 x_t - .3 x_{t-1} + v1 ; x_t = .1 r_{t-1} + .4 x_{t-1} + v2."""
    rng = np.random.default_rng(seed)
    r = np.zeros(n)
    x = np.zeros(n)
    for t in range(1, n):
        x[t] = 0.1 * r[t - 1] + 0.4 * x[t - 1] + rng.standard_normal()
        r[t] = 0.2 * r[t - 1] + 1.5 * x[t] - 0.3 * x[t - 1] + 0.5 * rng.standard_normal()
    return r, x


def test_recovers_known_structural_var():
    r, x = _simulate_structural()
    ev = _panel_from_arrays(r, x, n_days=1)
    cfg = VARConfig(duration_interaction=False, x_mode="signed_volume")
    f = HasbrouckVAR(cfg, lags=2).fit(ev)
    # signed_volume divides x by median |x|; undo that scale
    s = f.size_scale
    assert abs(f.a[0] - 0.2) < 0.02
    assert abs(f.b[0] / s - 1.5) < 0.02
    assert abs(f.b[1] / s + 0.3) < 0.03
    assert abs(f.d[0] - 0.4) < 0.02
    assert abs(f.c[0] * s - 0.1) < 0.02
    assert abs(f.sigma2_r - 0.25) < 0.01


def test_structural_irf_equals_reduced_form_cholesky():
    """PAPER xxix: orthogonalized IRF (trade first) == structural recursive IRF."""
    r, x = _simulate_structural(20_000, seed=3)
    p = 3
    ev = _panel_from_arrays(r, x, n_days=1)
    cfg = VARConfig(duration_interaction=False, x_mode="signed_volume")
    f = HasbrouckVAR(cfg, lags=p).fit(ev)
    xs = x / f.size_scale
    # reduced form VAR on z = [x, r] with the same sample
    Z = np.column_stack([xs, r])
    rows = np.arange(p, len(r))
    lags = np.column_stack([np.ones(len(rows))] + [Z[rows - i] for i in range(1, p + 1)])
    B, *_ = np.linalg.lstsq(lags, Z[rows], rcond=None)
    U = Z[rows] - lags @ B
    kx = lags.shape[1]
    Su = U.T @ U / (len(rows) - kx)
    P = np.linalg.cholesky(Su)
    Phi = [B[1 + 2 * (i - 1): 1 + 2 * i].T for i in range(1, p + 1)]  # 2x2 each
    H = 15
    resp = np.zeros((H + 1, 2))
    resp[0] = P[:, 0]
    for h in range(1, H + 1):
        acc = np.zeros(2)
        for i in range(1, p + 1):
            if h - i >= 0:
                acc += Phi[i - 1] @ resp[h - i]
        resp[h] = acc
    structural = f.irf_table(H, orthogonalized=True)
    # exact algebraic equivalence (Frisch-Waugh-Lovell), up to floating point
    np.testing.assert_allclose(structural["r"].to_numpy(), resp[:, 1], rtol=1e-8, atol=1e-10)
    np.testing.assert_allclose(structural["x"].to_numpy(), resp[:, 0], rtol=1e-8, atol=1e-10)


def test_lags_do_not_cross_days():
    r, x = _simulate_structural(10_000, seed=5)
    ev = _panel_from_arrays(r, x, n_days=5)
    f = HasbrouckVAR(NO_DUR, lags=5).fit(ev)
    assert f.n_obs == len(ev) - 5 * 5


def test_recovers_permanent_impact_from_microstructure_sim(sim_events, sim_params):
    for sym, sp in sim_params.symbols.items():
        f = HasbrouckVAR(VARConfig()).fit(sim_events[sim_events["symbol"] == sym])
        est = f.permanent_impact()
        assert abs(est / sp.impact_bps - 1) < 0.15, (sym, est, sp.impact_bps)
        # permanent impact is reached gradually (PAPER xxxiii)
        assert 0 < f.immediate_impact() < est
        # Dufour & Engle: faster trading -> bigger impact
        assert f.permanent_impact(-1.0) > est > f.permanent_impact(1.0)
        assert 0 < f.information_share() < 1


def _forecast_reference(f, Rh, Xh, Lh, H, ldf):
    p = f.p
    out = np.zeros(len(Rh))
    for n in range(len(Rh)):
        rs, xs, ls = list(Rh[n]), list(Xh[n]), list(Lh[n])
        cum = 0.0
        for _ in range(H):
            xn = sum(f.c[i] * rs[i] + (f.d[i] + f.h[i] * ls[i]) * xs[i] for i in range(p))
            rn = (f.b[0] + f.g[0] * ldf[n]) * xn
            rn += sum(f.a[i] * rs[i] + (f.b[i + 1] + f.g[i + 1] * ls[i]) * xs[i] for i in range(p))
            cum += rn
            rs, xs, ls = [rn] + rs[:-1], [xn] + xs[:-1], [ldf[n]] + ls[:-1]
        out[n] = cum
    return out


def test_vectorised_forecast_matches_reference(sim_events):
    ev = sim_events[sim_events["symbol"] == "AAA"]
    f = HasbrouckVAR(VARConfig()).fit(ev)
    rng = np.random.default_rng(0)
    n, p = 40, f.p
    Rh, Xh = rng.normal(size=(n, p)), rng.choice([-1.0, 1.0], size=(n, p))
    Lh, ldf = rng.normal(size=(n, p)), rng.normal(size=n)
    np.testing.assert_allclose(f.forecast_cum(Rh, Xh, Lh, 7, ldf),
                               _forecast_reference(f, Rh, Xh, Lh, 7, ldf), rtol=1e-10, atol=1e-10)


def test_forecast_after_a_trade_shock_equals_remaining_irf(sim_events):
    ev = sim_events[sim_events["symbol"] == "BBB"]
    f = HasbrouckVAR(NO_DUR).fit(ev)
    irf = f.irf(30)
    p = f.p
    R = np.zeros((1, p))
    X = np.zeros((1, p))
    R[0, 0], X[0, 0] = irf["r"].iloc[0], 1.0
    fc = f.forecast_cum(R, X, np.zeros((1, p)), 30)
    assert abs(fc[0] - (irf["cum_r"].iloc[30] - irf["cum_r"].iloc[0])) < 1e-10


def test_state_has_no_cross_day_history(sim_events):
    ev = sim_events[sim_events["symbol"] == "AAA"].reset_index(drop=True)
    model = HasbrouckVAR(VARConfig())
    f = model.fit(ev)
    R, X, L, ldf = model.state(f, ev)
    pos = ev.groupby(["symbol", "day"]).cumcount().to_numpy()
    assert np.isnan(R[pos < f.p - 1]).all()
    assert np.isfinite(R[pos >= f.p - 1]).all()
    ok = pos >= f.p - 1
    np.testing.assert_allclose(R[ok, 1], _lag(ev["r"].to_numpy(), 1)[ok])


def test_specification_check_outputs(sim_events):
    ev = sim_events[sim_events["symbol"] == "AAA"]
    ic = select_lags(ev, max_lags=4)
    assert list(ic["lags"]) == [1, 2, 3, 4]
    assert ic["n_obs"].nunique() == 1  # common sample
    spec = specification_check(ev, max_lags=4)
    for k in ("lags_aic", "lags_bic", "t_trend_quote_eq", "use_trend", "use_intercept"):
        assert k in spec


def test_acceptance_checks(sim_events):
    f = HasbrouckVAR(VARConfig()).fit(sim_events[sim_events["symbol"] == "AAA"])
    acc = f.acceptance()
    assert acc["passed"] and acc["positive_impact"] and acc["irf_converged_by_12"]
    assert not f.acceptance(min_t_b0=1e9)["passed"]
