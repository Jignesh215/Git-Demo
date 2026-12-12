"""Run every combination of PLAN.md section 3 over 2005 to 11 Dec 2026 (research mode, 0.30 % cost, cash at 6 %).

    python research/oversold40_tune/grid.py    (after check_tune.py has cached the indicator sets)

Writes to research/data_cache/os40_tune/ (not committed): grid_equity.npy (daily equity per combination, float64),
grid_dates.npy, and to results/: grid_meta.csv (the inputs and trade statistics per combination and window).
"""
import itertools
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_tune as E  # noqa: E402

RES = HERE / "results"
GRID = dict(L=E.LS, E=(10, 15, 20, 25, 30), X=(40, 50, 60, 70), T=(5, 10, 15, 20), M=E.MS, F=(True, False),
            P=(40, 20, 10), K=(0.0, 0.10))
# windows: 0 = before 2011 (training only), 1..8 = the walk-forward test windows of PLAN.md
EDGES = [pd.Timestamp(x) for x in ("2005-01-01", "2011-01-01", "2013-01-01", "2015-01-01", "2017-01-01", "2019-01-01",
                                   "2021-01-01", "2023-01-01", "2024-12-12", "2026-12-12")]
_B, _CFG = {}, None


def combos():
    keys = list(GRID)
    return [dict(zip(keys, v)) for v in itertools.product(*GRID.values())]


def _init():
    global _CFG
    _CFG = E.core.load_config()
    for L in E.LS:
        for M in E.MS:
            _B[(L, M)] = E.load(E.CACHE / f"B_L{L}_M{M}.npz")


def window_of(dates):
    return np.searchsorted(np.array(EDGES[1:-1], dtype="datetime64[ns]"), dates.to_numpy("datetime64[ns]"), side="right")


def work(args):
    i, p = args
    eq, tr, info = E.run(_B[(p["L"], p["M"])], p, (E.START, E.END), _CFG)
    w = window_of(tr.sig_date) if len(tr) else np.array([], int)
    stats = dict(idx=i, trades=len(tr), mean_net_x=tr.net_x.mean() if len(tr) else np.nan,
                 win_rate=(tr.net > 0).mean() if len(tr) else np.nan, skipped=info["skipped"],
                 stop_exits=int((tr.why == "exit_stop").sum()), avg_hold=tr.hold.mean() if len(tr) else np.nan,
                 avg_exposure=float(info["daily"].exposure.mean()), max_exposure=float(info["daily"].exposure.max()))
    for k in range(len(EDGES) - 1):
        m = w == k
        stats[f"n_w{k}"] = int(m.sum())
        stats[f"sumx_w{k}"] = float(tr.net_x[m].sum()) if m.any() else 0.0
    return i, eq.to_numpy(np.float64), stats


def main():
    RES.mkdir(exist_ok=True)
    cs = combos()
    t0 = time.time()
    with Pool(4, initializer=_init) as pool:
        first = None
        rows = []
        for n, (i, eq, st) in enumerate(pool.imap_unordered(work, list(enumerate(cs)), chunksize=8)):
            if first is None:
                first = np.full((len(cs), len(eq)), np.nan, dtype=np.float64)
            first[i] = eq
            rows.append(st)
            if (n + 1) % 500 == 0:
                print(f"  {n + 1}/{len(cs)} in {time.time() - t0:.0f}s", flush=True)
    B = E.load(E.CACHE / "B_L5_M200.npz")
    np.save(E.CACHE / "grid_equity.npy", first)
    np.save(E.CACHE / "grid_dates.npy", B["cal"].values.astype("datetime64[ns]"))
    meta = pd.DataFrame(cs).join(pd.DataFrame(rows).set_index("idx").sort_index())
    meta.index.name = "idx"
    meta.to_csv(RES / "grid_meta.csv")
    print(f"done: {len(cs)} combinations in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
