"""Engine for the VWAP + 10 EMA pullback strategy (PREREGISTRATION.md section 3).

Every indicator at candle t uses candles up to t only; signals use the close of t; entries fill at the open of t+1.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DD = HERE.parent / "data_cache" / "v10"
ORDER = ["BAJFINANCE", "BAJAJFINSV", "RELIANCE", "TRENT", "TITAN", "MARUTI", "HINDUNILVR", "BRITANNIA",
         "HDFCBANK", "HINDPETRO", "DIXON", "PHOENIXLTD", "DLF", "GODREJPROP", "FORTIS", "GLENMARK", "GLAND"]
CORE = ORDER[:8]
SECTOR = {"BAJFINANCE": "Nifty Fin Service", "BAJAJFINSV": "Nifty Fin Service", "RELIANCE": "NIFTY OIL AND GAS",
          "TRENT": "Nifty Consumption", "TITAN": "NIFTY CONSR DURBL", "MARUTI": "Nifty Auto",
          "HINDUNILVR": "Nifty FMCG", "BRITANNIA": "Nifty FMCG", "HDFCBANK": "Nifty Bank",
          "HINDPETRO": "NIFTY OIL AND GAS", "DIXON": "NIFTY CONSR DURBL", "PHOENIXLTD": "Nifty Realty",
          "DLF": "Nifty Realty", "GODREJPROP": "Nifty Realty", "FORTIS": "NIFTY HEALTHCARE",
          "GLENMARK": "NIFTY HEALTHCARE", "GLAND": "NIFTY HEALTHCARE"}
SECTORS = sorted(set(SECTOR.values()))
FIRST_HM, LAST_HM = 915, 1525          # regular-session candles (start times)
SIG_FROM, SIG_TO = 925, 1425           # signal candles closing 09:30 .. 14:30
SQ_HM = 1515                           # square-off at the close of this candle (15:20)
JUMP = 0.15

START = pd.Timestamp("2022-03-24")     # first session with all nine sector indices
MIN_BARS = 60                          # shorter sessions (Muhurat specials) are skipped
PRIMARY = dict(structure=True, sector=True, breadth=True, touch=True, vwap_side=True, stop_mode="rule",
               far="half", target=2.0, scale=False, sig_to=SIG_TO, stocks=ORDER, slip=0.0002, screen=False)
CAPITAL = 1_000_000.0
FULL, HALF = 2.5, 1.25                 # position notional as multiples of the day's starting equity
MAX_OPEN, MAX_DAY = 2, 4


# ---------------------------------------------------------------- data
def load_bars() -> pd.DataFrame:
    b = pd.read_parquet(DD / "bars_5m.parquet")
    b["hm"] = b.ts.dt.hour * 100 + b.ts.dt.minute
    b = b[(b.hm >= FIRST_HM) & (b.hm <= LAST_HM)].copy()
    b["date"] = b.ts.dt.normalize()
    return b.sort_values(["sym", "ts"]).reset_index(drop=True)


def pivots(h: np.ndarray, l: np.ndarray, seg: np.ndarray):
    """Swing highs and lows: a candle higher (lower) than the two before it and not lower (higher) than the two after
    it, within one series segment. Known at the close of the second candle after it."""
    n = len(h)
    sh = np.zeros(n, bool)
    sl = np.zeros(n, bool)
    for i in range(2, n - 2):
        if not (seg[i - 2] == seg[i] == seg[i + 2]):
            continue
        if h[i] > h[i - 1] and h[i] > h[i - 2] and h[i] >= h[i + 1] and h[i] >= h[i + 2]:
            sh[i] = True
        if l[i] < l[i - 1] and l[i] < l[i - 2] and l[i] <= l[i + 1] and l[i] <= l[i + 2]:
            sl[i] = True
    return sh, sl


def structure(h, l, seg):
    """At each candle t: +1 if the last two swing highs and lows known by t are both rising, -1 if both falling."""
    sh, sl = pivots(h, l, seg)
    n = len(h)
    out = np.zeros(n, np.int8)
    hs, ls = [], []
    cur_seg = None
    for t in range(n):
        if seg[t] != cur_seg:
            hs, ls, cur_seg = [], [], seg[t]
        i = t - 2                                  # a pivot at t-2 becomes known at the close of t
        if i >= 0 and seg[i] == seg[t]:
            if sh[i]:
                hs.append(h[i])
            if sl[i]:
                ls.append(l[i])
        if len(hs) >= 2 and len(ls) >= 2:
            if hs[-1] > hs[-2] and ls[-1] > ls[-2]:
                out[t] = 1
            elif hs[-1] < hs[-2] and ls[-1] < ls[-2]:
                out[t] = -1
    return out


def prep_stock(g: pd.DataFrame) -> pd.DataFrame:
    g = g.sort_values("ts").reset_index(drop=True).copy()
    days = g.groupby("date", sort=True).agg(o=("open", "first"), c=("close", "last"), v=("volume", "sum"),
                                            nb=("close", "size"))
    days["special"] = days.nb < MIN_BARS
    days["prev_c"] = days.c.shift(1)
    days["prev_v"] = days.v.shift(1)
    days["jump"] = (days.o / days.prev_c - 1).abs() >= JUMP
    days["seg"] = days.jump.cumsum()
    days["screen"] = (days.prev_c >= 200) & (days.prev_v >= 300_000)
    g = g.join(days[["prev_c", "jump", "seg", "screen", "special"]], on="date")
    tp = (g.high + g.low + g.close) / 3
    pv = (tp * g.volume).groupby(g.date).cumsum()
    vv = g.volume.groupby(g.date).cumsum()
    g["vwap"] = np.where(vv > 0, pv / vv.replace(0, np.nan), tp)
    g["ema"] = g.groupby("seg").close.transform(lambda s: s.ewm(span=10, adjust=False).mean())
    g["struct"] = structure(g.high.to_numpy(float), g.low.to_numpy(float), g.seg.to_numpy())
    g["same_day_prev"] = g.date.eq(g.date.shift(1))
    return g


def sector_frame(b: pd.DataFrame) -> pd.DataFrame:
    """Each sector index's change from its previous session close, at every 5-minute timestamp."""
    out = {}
    for s in SECTORS:
        x = b[b.sym == s].sort_values("ts")
        dc = x.groupby("date").close.last()
        prev = dc.shift(1)
        chg = x.close.to_numpy() / x.date.map(prev).to_numpy() - 1
        out[s] = pd.Series(chg, index=x.ts.to_numpy())
    f = pd.DataFrame(out).sort_index()
    f = f.groupby(f.index.normalize()).ffill()                       # carry within the day only
    return f


def prepare(b: pd.DataFrame | None = None) -> dict:
    b = load_bars() if b is None else b
    sec = sector_frame(b)
    S = {}
    for s in ORDER:
        g = prep_stock(b[b.sym == s])
        sc = sec[SECTOR[s]].reindex(g.ts.to_numpy())
        g["sector_chg"] = sc.to_numpy()
        ups = (sec.reindex(g.ts.to_numpy()) > 0).sum(axis=1).to_numpy()
        dns = (sec.reindex(g.ts.to_numpy()) < 0).sum(axis=1).to_numpy()
        g["breadth"] = ups - dns
        S[s] = g
    return S


# ---------------------------------------------------------------- signals
def signals(g: pd.DataFrame, p: dict) -> pd.DataFrame:
    o, h, l, c = (g[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    po, ph, pl, pc = (np.r_[np.nan, x[:-1]] for x in (o, h, l, c))
    pe = np.r_[np.nan, g.ema.to_numpy(float)[:-1]]
    vw = g.vwap.to_numpy(float)
    same = g.same_day_prev.to_numpy(bool)
    hm = g.hm.to_numpy()
    base = same & (hm >= SIG_FROM) & (hm <= p["sig_to"]) & ~g.jump.to_numpy(bool) & ~g.special.to_numpy(bool)
    base &= (g.date >= START).to_numpy()
    if p.get("screen"):
        base &= g.screen.to_numpy(bool)
    with np.errstate(invalid="ignore"):
        touch = (pl <= pe) & (ph >= pe)
        if not p["touch"]:
            touch = np.ones(len(g), bool)
        long_ = base & (pc < po) & touch & (c > o) & (o <= pc) & (c >= po)
        short = base & (pc > po) & touch & (c < o) & (o >= pc) & (c <= po)
        if p["vwap_side"]:
            long_ &= c > vw
            short &= c < vw
        if p["structure"]:
            st = g.struct.to_numpy()
            long_ &= st == 1
            short &= st == -1
        if p["sector"]:
            sc = g.sector_chg.to_numpy(float)
            long_ &= sc > 0
            short &= sc < 0
    idx = np.flatnonzero(long_ | short)
    return pd.DataFrame(dict(i=idx, side=np.where(long_[idx], 1, -1)))


# ---------------------------------------------------------------- one trade's path
_ARR: dict = {}


def arrays(g: pd.DataFrame) -> dict:
    A = _ARR.get(id(g))
    if A is None or A["n"] != len(g) or A["ref"] is not g:
        A = dict(n=len(g), o=g.open.to_numpy(float), h=g.high.to_numpy(float), l=g.low.to_numpy(float),
                 c=g.close.to_numpy(float), vw=g.vwap.to_numpy(float), hm=g.hm.to_numpy(),
                 dayid=g.date.to_numpy("datetime64[D]").astype(np.int64), ts=pd.DatetimeIndex(g.ts),
                 date=pd.DatetimeIndex(g.date), breadth=g.breadth.to_numpy(float) if "breadth" in g else
                 np.zeros(len(g)), ref=g)
        _ARR[id(g)] = A
    return A


def simulate(g: pd.DataFrame, i: int, side: int, p: dict, stop_pct: float | None = None, half: bool | None = None):
    """Outcome of a signal at candle i (entry at i+1). Returns None if no trade. stop_pct/half override the stop
    distance and quantity flag (used by the random-entry null)."""
    A = arrays(g)
    n = A["n"]
    dayid = A["dayid"]
    if i + 1 >= n or dayid[i + 1] != dayid[i]:
        return None
    o, h, l, c = A["o"], A["h"], A["l"], A["c"]
    vw = A["vw"][i]
    slip = p["slip"]
    far = abs(c[i] - vw) / c[i] > 0.005
    if stop_pct is not None:
        stop = o[i + 1] * (1 - side * stop_pct)
        half_q = bool(half)
    else:
        mode = p["stop_mode"]
        if mode == "vwap" or (mode == "rule" and not far):
            stop = vw
        else:
            stop = l[i] if side == 1 else h[i]
        half_q = (mode == "rule" and far and p["far"] == "half")
        if mode == "rule" and far and p["far"] == "skip":
            return None
    raw = o[i + 1]
    if side * (raw - stop) <= 0:
        return None
    entry = raw * (1 + side * slip)
    risk = side * (entry - stop)
    if risk <= 0:
        return None
    t1 = entry + side * p["target"] * risk
    t2 = entry + side * 3.0 * risk if p["scale"] else None
    day = dayid[i]
    hm = A["hm"]
    legs = [[t1, None, None]] if not p["scale"] else [[t1, None, None], [t2, None, None]]
    j = i + 1
    jx = None
    while j < n and dayid[j] == day:
        for leg in legs:
            if leg[1] is not None:
                continue
            tgt = leg[0]
            if j > i + 1 and side * (o[j] - stop) <= 0:
                leg[1], leg[2] = o[j] * (1 - side * slip), "stop"
            elif j > i + 1 and side * (o[j] - tgt) >= 0:
                leg[1], leg[2] = o[j], "target"
            elif (side == 1 and l[j] <= stop) or (side == -1 and h[j] >= stop):
                leg[1], leg[2] = stop * (1 - side * slip), "stop"
            elif (side == 1 and h[j] >= tgt) or (side == -1 and l[j] <= tgt):
                leg[1], leg[2] = tgt, "target"
        if all(leg[1] is not None for leg in legs):
            jx = j
            break
        if hm[j] >= SQ_HM:
            for leg in legs:
                if leg[1] is None:
                    leg[1], leg[2] = c[j] * (1 - side * slip), "eod"
            jx = j
            break
        j += 1
    if jx is None:                                          # data ended inside the day
        jx = j - 1
        for leg in legs:
            if leg[1] is None:
                leg[1], leg[2] = c[jx] * (1 - side * slip), "eod"
    exit_px = float(np.mean([leg[1] for leg in legs]))
    kinds = "+".join(sorted({leg[2] for leg in legs}))
    return dict(i=i, entry_i=i + 1, exit_i=jx, side=side, entry=entry, raw_entry=raw, stop=stop, risk=risk,
                target=t1, exit=exit_px, legs=[(leg[1], leg[2]) for leg in legs], kind=kinds, half=half_q,
                far=far, vwap=vw, entry_ts=A["ts"][i + 1], exit_ts=A["ts"][jx], date=A["date"][i],
                breadth=A["breadth"][i])


def charges(buy_val: float, sell_val: float, n_orders: int = 2) -> float:
    brk = 20.0 * n_orders
    exch = 0.0000297 * (buy_val + sell_val)
    sebi = 0.000001 * (buy_val + sell_val)
    return brk + 0.00025 * sell_val + exch + sebi + 0.00003 * buy_val + 0.18 * (brk + exch + sebi)


def candidates(S: dict, p: dict) -> pd.DataFrame:
    rows = []
    for rank, s in enumerate(ORDER):
        if s not in p["stocks"]:
            continue
        g = S[s]
        sg = signals(g, p)
        for r in sg.itertuples(index=False):
            t = simulate(g, int(r.i), int(r.side), p)
            if t is not None:
                t.update(sym=s, rank=rank)
                rows.append(t)
    return pd.DataFrame(rows)


def portfolio(cand: pd.DataFrame, p: dict, capital: float = CAPITAL, compound: bool = True
              ) -> tuple[pd.DataFrame, pd.Series]:
    """Apply the account limits in time order, then book rupees day by day. compound=True sizes from the day's
    starting equity (the pre-registered account); compound=False sizes every day from the starting capital."""
    if not len(cand):
        return cand, pd.Series(dtype=float)
    cand = cand.sort_values(["entry_ts", "rank"]).reset_index(drop=True)
    taken, open_pos, per_day = [], [], {}
    for k, r in cand.iterrows():
        open_pos = [x for x in open_pos if x[1] >= r.entry_ts]           # still open at this candle's open
        if any(x[0] == r.sym for x in open_pos):
            continue
        if len(open_pos) >= MAX_OPEN or per_day.get(r.date, 0) >= MAX_DAY:
            continue
        taken.append(k)
        open_pos.append((r.sym, r.exit_ts))
        per_day[r.date] = per_day.get(r.date, 0) + 1
    T = cand.loc[taken].copy()
    eq = capital
    out = []
    for day, g in T.groupby("date", sort=True):
        start = eq if compound else capital
        for r in g.itertuples():
            half = r.half or (p["breadth"] and r.breadth * r.side < 0)
            mult = HALF if half else FULL
            qty = int(np.floor(mult * start / r.raw_entry)) if start > 0 else 0
            if qty < 1:
                out.append(dict(idx=r.Index, qty=0, gross=0.0, cost=0.0, net=0.0, half_final=half))
                continue
            if len(r.legs) == 1:
                q_legs = [qty]
            else:
                q_legs = [qty // 2, qty - qty // 2]
            gross, cost = 0.0, 0.0
            for k_leg, ((px, _), q) in enumerate(zip(r.legs, q_legs)):
                if q == 0:
                    continue
                buy = (r.entry if r.side == 1 else px) * q
                sell = (px if r.side == 1 else r.entry) * q
                gross += sell - buy
                cost += charges(buy, sell, 2 if k_leg == 0 else 1)     # one entry order, one exit order per leg
            out.append(dict(idx=r.Index, qty=qty, gross=gross, cost=cost, net=gross - cost, half_final=half))
            eq += gross - cost
    B = pd.DataFrame(out).set_index("idx")
    T = T.join(B)
    T = T[T.qty > 0].copy()
    T["risk_rs"] = T.risk * T.qty
    T["net_r"] = T.net / T.risk_rs
    T["gross_r"] = T.gross / T.risk_rs
    T["ret_pct"] = T.net / (T.raw_entry * T.qty)
    daily = T.groupby("date").net.sum()
    return T, daily
