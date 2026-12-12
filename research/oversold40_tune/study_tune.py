"""Walk-forward selection, overfitting check, hindsight table, input effects and the final candidates (PLAN.md).

    python research/oversold40_tune/study_tune.py     (after grid.py)
"""
import itertools
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "oversold40_2y"))
import engine_tune as E  # noqa: E402
import grid as G  # noqa: E402

RES = HERE / "results"
RF = 0.06
DD_CAP = -0.20
WIN2 = (pd.Timestamp("2024-12-12"), E.END)
OUT = []
INPUTS = ["L", "E", "X", "T", "M", "F", "P", "K"]


def p(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    print(s, flush=True)


def label(r):
    return (f"RSI{int(r['L'])} <{int(r['E'])} exit >{int(r['X'])}, {int(r['T'])}-day stop, SMA{int(r['M'])}, "
            f"filter {'on' if r['F'] else 'off'}, {int(r['P'])}×{100 / int(r['P']):.1f}%, "
            f"{'10% price stop' if r['K'] > 0 else 'no price stop'}")


# ---- window statistics on the grid's daily equity -----------------------------------------------------------------
class Curves:
    def __init__(self):
        self.eq = np.load(E.CACHE / "grid_equity.npy").astype(np.float64)
        self.d = pd.DatetimeIndex(np.load(E.CACHE / "grid_dates.npy"))
        r = np.empty_like(self.eq)
        r[:, 0] = self.eq[:, 0] - 1.0
        r[:, 1:] = self.eq[:, 1:] / self.eq[:, :-1] - 1.0
        gaps = np.r_[1.0, np.diff(self.d.values) / np.timedelta64(1, "D")]
        self.rf = (1 + RF) ** (gaps / 365.0) - 1.0
        self.ex = r - self.rf

    def stats(self, a, b, idx=slice(None)):
        """Return over cash a year, maximum drawdown and Sharpe over cash for dates in [a, b), every combination."""
        m = (self.d >= a) & (self.d < b)
        i0, i1 = np.flatnonzero(m)[[0, -1]]
        base = self.eq[idx, i0 - 1] if i0 > 0 else np.ones(self.eq[idx].shape[0])
        seg = self.eq[idx, i0:i1 + 1]
        start_day = self.d[i0 - 1] if i0 > 0 else self.d[i0]
        days = (self.d[i1] - start_day).days
        cash = np.prod(1 + self.rf[i0:i1 + 1])
        tot = seg[:, -1] / base
        exc = (tot / cash) ** (365.25 / days) - 1
        run = np.maximum.accumulate(np.concatenate([base[:, None], seg], axis=1), axis=1)
        dd = (np.concatenate([base[:, None], seg], axis=1) / run - 1).min(axis=1)
        ex = self.ex[idx, i0:i1 + 1]
        sd = ex.std(axis=1, ddof=0)
        sh = np.where(sd > 1e-9, ex.mean(axis=1) / np.where(sd > 1e-9, sd, 1.0) * np.sqrt(252), 0.0)   # no trades: 0
        return pd.DataFrame(dict(excess=exc, total=tot - 1, excess_total=tot / cash - 1, max_dd=dd, sharpe=sh))


def frozen_idx(meta):
    f = E.FROZEN
    m = np.ones(len(meta), bool)
    for k, v in f.items():
        m &= meta[k].to_numpy() == v
    return int(np.flatnonzero(m)[0])


def pick(st, rule):
    if rule == "profit":
        ok = st.max_dd > DD_CAP
        return int(st.excess.where(ok).idxmax())
    return int(st.sharpe.idxmax())


# ---- PBO by combinatorially symmetric cross-validation ------------------------------------------------------------
def pbo(C, S=16):
    m = C.d >= pd.Timestamp("2006-01-01")
    ex = C.ex[:, m]
    blocks = np.array_split(np.arange(ex.shape[1]), S)
    bs = np.stack([ex[:, b].sum(axis=1) for b in blocks], axis=1)          # N x S sums of daily excess return
    bn = np.array([len(b) for b in blocks], float)
    splits = np.array([[1.0 if s in c else 0.0 for s in range(S)] for c in itertools.combinations(range(S), S // 2)])
    lam, deg = [], []
    N = bs.shape[0]
    for ch in np.array_split(splits, 13):
        is_mean = (ch @ bs.T) / (ch @ bn)[:, None]                         # splits x N
        oos = 1 - ch
        oos_mean = (oos @ bs.T) / (oos @ bn)[:, None]
        best = is_mean.argmax(axis=1)
        val = oos_mean[np.arange(len(ch)), best]
        rank = (oos_mean < val[:, None]).sum(axis=1) + 1                    # 1 = worst
        w = rank / (N + 1)
        lam.append(np.log(w / (1 - w)))
        deg.append(val)
    lam = np.concatenate(lam)
    return dict(splits=len(lam), pbo=float((lam <= 0).mean()), median_logit=float(np.median(lam)),
                oos_mean_of_is_best_annual=float(np.mean(np.concatenate(deg)) * 252)), lam


# ---- whole-share runs on the last two years ------------------------------------------------------------------------
_B, _CFG = {}, None


def _init():
    G._init()
    global _CFG
    _CFG = G._CFG
    _B.update(G._B)


def two_year(args):
    i, prm = args
    eq, tr, info = E.run(_B[(prm["L"], prm["M"])], prm, WIN2, _CFG, capital=1e6, integer=True)
    return i, float(eq.iloc[-1] * 1e6), len(tr), float(info["daily"].equity.div(info["daily"].equity.cummax()).min() - 1)


def full_metrics(prm, cfg, Bs):
    import study_2y as S2
    eq, tr, info = E.run(Bs[(prm["L"], prm["M"])], prm, WIN2, cfg, capital=1e6, integer=True)
    tr = S2.trade_rupees(tr, 0.003)
    rows = (Bs[(prm["L"], prm["M"])]["cal"] >= WIN2[0]) & (Bs[(prm["L"], prm["M"])]["cal"] <= WIN2[1])
    sig = int(E.signals(Bs[(prm["L"], prm["M"])], rows, prm["E"], prm["F"]).sum())
    m = S2.metrics(info["daily"], tr, cfg["cash_rate"], info, sig)
    return m, info["daily"], tr


def main():
    RES.mkdir(exist_ok=True)
    meta = pd.read_csv(RES / "grid_meta.csv", index_col="idx")
    C = Curves()
    fz = frozen_idx(meta)
    N = len(meta)
    p(f"{N} combinations, {C.eq.shape[1]} sessions {C.d[0].date()}..{C.d[-1].date()}; frozen = #{fz}: {label(meta.loc[fz])}")

    # 1. walk-forward
    rows = []
    for k in range(1, len(G.EDGES) - 1):
        tr_a, tr_b, te_a, te_b = G.EDGES[0], G.EDGES[k], G.EDGES[k], G.EDGES[k + 1]
        st_tr = C.stats(tr_a, tr_b)
        st_te = C.stats(te_a, te_b)
        for rule in ("profit", "sharpe"):
            i = pick(st_tr, rule)
            rows.append(dict(window=f"{te_a.date()} to {(te_b - pd.Timedelta(days=1)).date()}", rule=rule, pick=i,
                             setting=label(meta.loc[i]), train_excess=st_tr.excess[i], train_dd=st_tr.max_dd[i],
                             test_excess=st_te.excess[i], test_dd=st_te.max_dd[i], test_sharpe=st_te.sharpe[i],
                             frozen_test_excess=st_te.excess[fz], frozen_test_dd=st_te.max_dd[fz],
                             median_test_excess=float(st_te.excess.median()),
                             best_test_excess=float(st_te.excess.max()),
                             pick_test_pct=float((st_te.excess < st_te.excess[i]).mean()),
                             test_excess_total=st_te.excess_total[i], frozen_excess_total=st_te.excess_total[fz]))
    W = pd.DataFrame(rows)
    W.to_csv(RES / "walkforward.csv", index=False)
    for rule in ("profit", "sharpe"):
        w = W[W.rule == rule]
        beat = int((w.test_excess > w.frozen_test_excess).sum())
        chain_pick = float(np.prod(1 + w.test_excess_total) - 1)
        chain_fz = float(np.prod(1 + w.frozen_excess_total) - 1)
        p(f"\nWalk-forward, rule '{rule}': pick beat the frozen settings in {beat} of {len(w)} windows; "
          f"chained return over cash 2011-2026: picks {chain_pick:+.1%}, frozen {chain_fz:+.1%}")
        p(w[["window", "setting", "train_excess", "train_dd", "test_excess", "test_dd", "frozen_test_excess",
             "median_test_excess", "pick_test_pct"]].to_string(index=False, float_format=lambda v: f"{v:+.3f}"))

    # 2. PBO
    res, lam = pbo(C)
    pd.Series(res).to_csv(RES / "pbo.csv", header=["value"])
    np.save(E.CACHE / "pbo_logits.npy", lam)
    p(f"\nPBO (CSCV, 16 blocks, {res['splits']} splits): {res['pbo']:.3f}; median logit {res['median_logit']:+.2f}; "
      f"mean out-of-sample return over cash of the in-sample best: {res['oos_mean_of_is_best_annual']:+.2%} a year")

    # 3. input effects: average return over cash by input value, training (to 11 Dec 2024) and last two years
    st_train = C.stats(G.EDGES[0], WIN2[0])
    st_last = C.stats(WIN2[0], G.EDGES[-1])
    eff = []
    for col in INPUTS:
        for v, g in meta.groupby(col).groups.items():
            eff.append(dict(input=col, value=v, train_excess=float(st_train.excess[g].mean()),
                            last2_excess=float(st_last.excess[g].mean()), train_dd=float(st_train.max_dd[g].mean()),
                            last2_dd=float(st_last.max_dd[g].mean())))
    EF = pd.DataFrame(eff)
    EF.to_csv(RES / "input_effects.csv", index=False)
    p("\nAverage over all combinations sharing each input value:")
    p(EF.to_string(index=False, float_format=lambda v: f"{v:+.4f}"))
    corr = np.corrcoef(st_train.excess, st_last.excess)[0, 1]
    rk = pd.Series(st_train.excess).rank().corr(pd.Series(st_last.excess).rank())
    p(f"Correlation across combinations between training and last-two-year return over cash: {corr:+.2f} "
      f"(rank {rk:+.2f})")
    pd.DataFrame(dict(train_excess=st_train.excess, train_dd=st_train.max_dd, last2_excess=st_last.excess,
                      last2_dd=st_last.max_dd, full_excess=C.stats(G.EDGES[0], G.EDGES[-1]).excess,
                      full_dd=C.stats(G.EDGES[0], G.EDGES[-1]).max_dd)).to_csv(RES / "grid_window_stats.csv")

    # 4. whole-share runs of every combination on the last two years (hindsight ranking)
    with Pool(4, initializer=_init) as pool:
        out = pool.map(two_year, [(i, meta.loc[i, ["L", "E", "X", "T", "M", "F", "P", "K"]].to_dict())
                                  for i in meta.index], chunksize=16)
    TY = pd.DataFrame(out, columns=["idx", "final_rs", "trades", "max_dd"]).set_index("idx").sort_index()
    TY.to_csv(RES / "two_year_whole_shares.csv")
    top = TY.sort_values("final_rs", ascending=False).head(10).copy()
    top["setting"] = [label(meta.loc[i]) for i in top.index]
    top["train_excess_2005_2024"] = st_train.excess[top.index].to_numpy()
    top["train_rank_of_5760"] = st_train.excess.rank(ascending=False)[top.index].astype(int).to_numpy()
    top.to_csv(RES / "hindsight_top10.csv")
    p("\nHindsight: the 10 most profitable combinations on 12 Dec 2024 - 11 Dec 2026 (whole shares, Rs 10 lakh):")
    p(top.to_string(float_format=lambda v: f"{v:,.3f}"))
    p(f"Frozen: Rs {TY.final_rs[fz]:,.0f}; median combination Rs {TY.final_rs.median():,.0f}; "
      f"share of combinations above the frozen result {(TY.final_rs > TY.final_rs[fz]).mean():.1%}; "
      f"share below cash (Rs {1e6 * 1.06 ** (729 / 365):,.0f}) {(TY.final_rs < 1e6 * 1.06 ** (729 / 365)).mean():.1%}")

    # 5. candidates, whole shares from Rs 10 lakh on the last two years
    cfg = E.core.load_config()
    Bs = {(L, M): E.load(E.CACHE / f"B_L{L}_M{M}.npz") for L in E.LS for M in E.MS}
    wf = W[(W.rule == "profit")].iloc[-1].pick
    wf_s = W[(W.rule == "sharpe")].iloc[-1].pick
    st_all = C.stats(G.EDGES[0], G.EDGES[-1])
    alld = pick(st_all, "profit")
    cands = {"Frozen Oversold-40F": fz, "Tuned to 11 Dec 2024 (max profit, drawdown cap)": wf,
             "Tuned to 11 Dec 2024 (max Sharpe)": wf_s, "Hindsight best on the last 2 years": int(top.index[0]),
             "Tuned on all data to 11 Dec 2026 (max profit, drawdown cap)": alld}
    cm, keep = {}, {}
    for name, i in cands.items():
        prm = meta.loc[i, INPUTS].to_dict()
        m, daily, tr = full_metrics(prm, cfg, Bs)
        m.update(idx=i, setting=label(meta.loc[i]), train_excess=st_train.excess[i], train_dd=st_train.max_dd[i],
                 full_excess=st_all.excess[i], full_dd=st_all.max_dd[i])
        cm[name] = m
        keep[name] = (daily, tr)
        tag = {"Frozen Oversold-40F": "frozen", "Tuned to 11 Dec 2024 (max profit, drawdown cap)": "wf",
               "Tuned to 11 Dec 2024 (max Sharpe)": "wf_sharpe", "Hindsight best on the last 2 years": "hindsight",
               "Tuned on all data to 11 Dec 2026 (max profit, drawdown cap)": "alldata"}[name]
        daily.to_csv(RES / f"equity_cand_{tag}.csv")
        tr.to_csv(RES / f"trades_cand_{tag}.csv", index=False)
    CM = pd.DataFrame(cm)
    CM.to_csv(RES / "candidates_summary.csv")
    p("\nCandidates, whole shares from Rs 10 lakh, 12 Dec 2024 - 11 Dec 2026:")
    p(CM.to_string())
    (RES / "study_output.txt").write_text("\n".join(OUT) + "\n")


if __name__ == "__main__":
    main()
