"""Data for the VIX-sized weekly iron condor backtest (read-only Upstox market data; no P&L computed here).

For every signal week of the Nifty Alpha Edge schedule (research/data_cache/nae/weeks.csv), fetch 1-minute candles of
the short strikes at 0.75, 1.0 and 1.25 standard deviations of the VIX-implied move, and of the wings 200 points
beyond each, from the signal day to the last day of the hold. Spot, VIX and daily closes are the stored copies used in
the earlier studies (the VIX copy was re-pulled and matched bar for bar on 11 Dec 2026).
Outputs: research/data_cache/ic/ (git-ignored).
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RESEARCH = HERE.parent
sys.path.insert(0, str(RESEARCH))
sys.path.insert(0, str(RESEARCH / "nifty_alpha_edge"))
import data_nae as DN  # noqa: E402
from upstox_client import Upstox  # noqa: E402

NAE = RESEARCH / "data_cache" / "nae"
OUT = RESEARCH / "data_cache" / "ic"
DECISION_HM = 1430              # orders at 14:31, as in the earlier studies
MULTS = (0.75, 1.0, 1.25)       # short-strike distance in implied standard deviations
WING = 200.0


def series(df: pd.DataFrame):
    df = df.sort_values("ts")
    return df.ts.to_numpy("datetime64[ns]"), df.close.to_numpy(float)


def ltp(ts: np.ndarray, c: np.ndarray, instant: np.datetime64) -> float:
    i = int(np.searchsorted(ts, instant, side="left")) - 1
    if i < 0 or ts[i] < instant.astype("datetime64[D]"):
        return np.nan
    return float(c[i])


def strikes(spot: float, vix: float, days: int) -> dict:
    sd = spot * vix / 100 * np.sqrt(days / 365)
    out = dict(sd=sd)
    for m in MULTS:
        sc = 50 * round((spot + m * sd) / 50)
        sp = 50 * round((spot - m * sd) / 50)
        out[m] = dict(sc=float(sc), lc=float(sc + WING), sp=float(sp), lp=float(sp - WING))
    return out


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    u = Upstox()
    weeks = pd.read_csv(NAE / "weeks.csv", parse_dates=["wed", "d", "e_star", "tue", "data_end"])
    weeks = weeks[weeks.d.notna()].reset_index(drop=True)
    sts, sc_ = series(pd.read_parquet(NAE / "spot_1m.parquet"))
    vts, vc_ = series(pd.read_parquet(NAE / "vix_1m.parquet"))
    rows, parts = [], []
    for _, w in weeks.iterrows():
        d = w.d
        tf = np.datetime64(d + pd.Timedelta(hours=DECISION_HM // 100, minutes=DECISION_HM % 100 + 1), "ns")
        spot, vix = ltp(sts, sc_, tf), ltp(vts, vc_, tf)
        exit_day = w.tue if w.sched_exit else w.e_star
        days = int((exit_day - d).days)
        k = strikes(spot, vix, days)
        row = dict(d=d, e_star=w.e_star, tue=w.tue, sched_exit=w.sched_exit, data_end=w.data_end, spot=spot, vix=vix,
                   days=days, sd=k["sd"], note="")
        for m in MULTS:
            for leg in ("sc", "lc", "sp", "lp"):
                row[f"{leg}_{m}"] = k[m][leg]
        need = {(k[m][leg], "CE" if leg in ("sc", "lc") else "PE") for m in MULTS for leg in ("sc", "lc", "sp", "lp")}
        cons = u.expired_option_contracts(DN.UND, w.e_star.strftime("%Y-%m-%d"))
        cons = cons[["instrument_key", "strike_price", "instrument_type", "lot_size"]] if len(cons) else cons
        got = 0
        for strike, typ in sorted(need):
            c = cons[(cons.strike_price == strike) & (cons.instrument_type == typ)] if len(cons) else cons
            if not len(c):
                row["note"] += f" missing {typ}{strike:.0f};"
                continue
            key, lot = c.instrument_key.iloc[0], int(c.lot_size.iloc[0])
            b = DN.clean(u.expired_candles(key, "1minute", d.date(), w.data_end.date()))
            if not len(b):
                row["note"] += f" no bars {typ}{strike:.0f};"
                continue
            parts.append(b.assign(key=key, strike=strike, type=typ, expiry=w.e_star, d=d, lot=lot))
            row["lot"] = lot
            got += 1
        row["legs_fetched"] = got
        row["legs_needed"] = len(need)
        rows.append(row)
        print(d.date(), w.e_star.date(), f"spot {spot:.0f} vix {vix:.2f} sd {k['sd']:.0f}", f"{got}/{len(need)}",
              row["note"], u.n_requests, flush=True)
    pd.DataFrame(rows).to_csv(OUT / "weeks_ic.csv", index=False)
    pd.concat(parts).reset_index(drop=True).to_parquet(OUT / "opt_1m.parquet")
    print("requests", u.n_requests)


if __name__ == "__main__":
    main()
