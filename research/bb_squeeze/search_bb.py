"""Monte Carlo parameter search (PLAN.md section 4): 2,000 versions drawn uniformly at random, without replacement,
from the 14,515,200-combination grid (seed 20261217), plus the literal baseline. Each version is simulated from a flat
Rs 10 lakh in-sample (2005-2018), out-of-sample (2019 - 11 Dec 2026) and over the last two years.

    python research/bb_squeeze/search_bb.py
        -> results/search.csv (one row per version), data_cache/bb_squeeze/returns.npz (daily log returns)
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import engine_bb as E  # noqa: E402

SEED, N_VERSIONS = 20261217, 2000
OUT, CACHE = HERE / "results", HERE.parent / "data_cache" / "bb_squeeze"


def main():
    t0 = time.time()
    cache = E.Cache()
    pr = E.periods(cache)
    ids = np.random.default_rng(SEED).choice(E.GRID_SIZE, N_VERSIONS, replace=False)
    todo = [(-1, E.BASELINE)] + [(int(i), E.decode(i)) for i in ids]
    rows, rets = [], []
    for k, (vid, v) in enumerate(todo):
        cands = E.candidates(cache, v)
        row = dict(id=vid, signals=len(cands[0]), **v)
        logs = []
        for per in ("IS", "OOS", "LAST2"):
            res = E.run(cache, v, *pr[per], cands=cands)
            row.update({f"{per}_{key}": val for key, val in E.metrics(cache, res).items()})
            if per != "LAST2":
                path = np.concatenate([[E.CAPITAL], res["eq"]])
                logs.append(np.log(np.maximum(path[1:], 1.0) / np.maximum(path[:-1], 1.0)))
        rows.append(row)
        rets.append(np.concatenate(logs))
        if k % 250 == 0:
            print(f"{k:5d}/{len(todo)}  {time.time() - t0:6.1f}s", flush=True)
    df = pd.DataFrame(rows)
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT / "search.csv", index=False, float_format="%.6g")
    is0, is1 = pr["IS"]
    np.savez_compressed(CACHE / "returns.npz", ids=df.id.to_numpy(), rets=np.array(rets, np.float64),
                        n_is=is1 - is0 + 1)
    print(f"done: {len(df)} versions in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
