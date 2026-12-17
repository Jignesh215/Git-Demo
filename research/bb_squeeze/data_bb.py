"""Daily price matrices for the Bollinger-squeeze study, from the stored Upstox daily panel (to 4 Dec 2026) plus the
fresh Upstox pull of 12 Dec 2026 (to 11 Dec 2026). Same cleaning and corporate-action splits as the Oversold-40F work.

    python research/bb_squeeze/data_bb.py     -> research/data_cache/bb_squeeze/panel.npz
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "oversold40_tune"))
sys.path.insert(0, str(HERE.parent / "oversold40"))
import core  # noqa: E402
import engine_tune as ET  # noqa: E402

OUT = HERE.parent / "data_cache" / "bb_squeeze"
CAL_START, END = pd.Timestamp("2003-01-01"), pd.Timestamp("2026-12-11")
LIQ_WIN, LIQ_FLOOR = 126, 2e8          # median daily turnover of at least Rs 20 crore, as in the oversold studies


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cfg, uni = core.load_config(), core.load_universe()
    fresh = ET.load_fresh()
    nifty = ET.raw_series("NIFTY", fresh)
    nifty = nifty[~(nifty[["open", "high", "low", "close"]] <= 0).any(axis=1)].reset_index(drop=True)
    full_cal = pd.DatetimeIndex(nifty.date)
    cal = full_cal[(full_cal >= CAL_START) & (full_cal <= END)]
    names, mats = [], {k: [] for k in ("open", "high", "low", "close", "volume", "liquid")}
    for s in uni["stocks"]:
        sym = s["sym"]
        d = ET.raw_series(sym, fresh)
        d = d[d.date <= END].reset_index(drop=True)
        d = core.clean(d, full_cal, cfg["restart_gap"], uni["drop_before"].get(sym))
        brk = uni["breaks"].get(sym, [])
        for k, seg in enumerate(core.split(d, brk)):
            if not len(seg):
                continue
            seg = seg.copy()
            seg["liquid"] = ((seg.close * seg.volume).rolling(LIQ_WIN, min_periods=LIQ_WIN).median() >= LIQ_FLOOR)
            idx = cal.get_indexer(seg.date)
            keep = idx >= 0
            names.append(sym if not brk else f"{sym}#{k}")
            for col in mats:
                arr = np.full(len(cal), np.nan if col != "liquid" else 0.0)
                arr[idx[keep]] = seg[col].to_numpy(float)[keep]
                mats[col].append(arr)
    M = {k: np.stack(v, axis=1) for k, v in mats.items()}
    nc = pd.Series(nifty.close.to_numpy(), index=full_cal)
    n200 = nc.rolling(200, min_periods=200).mean()
    np.savez_compressed(OUT / "panel.npz", cal=cal.values.astype("datetime64[ns]"), names=np.array(names),
                        nifty=nc.reindex(cal).to_numpy(), nifty_sma200=n200.reindex(cal).to_numpy(),
                        **{k: (M[k] if k != "liquid" else M[k].astype(bool)) for k in M})
    have = ~np.isnan(M["close"])
    yrs = pd.Series(have.sum(1), index=cal).groupby(cal.year).mean().round(0)
    print("sessions", len(cal), cal[0].date(), cal[-1].date(), "| series", len(names), "| stocks with data, average per "
          "year:", yrs.to_dict())
    print("liquid share of stock-days with data:", round(M["liquid"][have].mean(), 3))


if __name__ == "__main__":
    main()
