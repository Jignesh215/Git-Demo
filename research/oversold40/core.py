"""Oversold-40F core: data cleaning, indicators, eligibility, signal, and Book (the per-session portfolio).

Rules are in DESIGN.md section 2 and the parameters in config.json. This module has no network and no broker access.
The same Book runs the historical replay (replay.py) and the daily paper ledger (run_daily.py), so the two cannot drift
apart. Its order of operations within a session copies research/oversold_system/engine_os.portfolio exactly
(checked by checks.py V2).
"""
import json
import math
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent


def load_config(path=HERE / "config.json"):
    raw = Path(path).read_bytes()
    cfg = json.loads(raw)
    cfg["_hash"] = sha256(raw).hexdigest()[:12]
    return cfg


def load_universe(path=HERE / "universe.json"):
    return json.load(open(path))


# ---- data cleaning (research/oversold_system/engine_os.py, PREREGISTRATION section 3) -------------------------------
def missing_sessions(dates, cal):
    """Sessions of the calendar `cal` missing between consecutive rows (0 for the first row)."""
    pos = cal.searchsorted(np.asarray(dates))
    if not len(pos):
        return pos
    return np.diff(pos, prepend=pos[0]) - 1


def clean(raw, cal, restart_gap, drop_before=None):
    """Drop rows with a non-positive price, rows before `drop_before`, and everything before the last hole of
    `restart_gap` or more missing sessions (pre-listing fragments)."""
    d = raw[~(raw[["open", "high", "low", "close"]] <= 0).any(axis=1)]
    if drop_before:
        d = d[d.date >= pd.Timestamp(drop_before)]
    d = d.reset_index(drop=True)
    big = np.flatnonzero(missing_sessions(d.date.values, cal) >= restart_gap)
    if len(big):
        d = d.iloc[big[-1]:].reset_index(drop=True)
    return d


def split(d, breaks):
    """Split a series at each break date (first session of the new segment)."""
    cuts = [pd.Timestamp(x) for x in breaks]
    bounds = [pd.Timestamp.min] + cuts + [pd.Timestamp.max]
    return [d[(d.date >= lo) & (d.date < hi)].reset_index(drop=True) for lo, hi in zip(bounds[:-1], bounds[1:])]


# ---- indicators and signal -------------------------------------------------------------------------------------------
def wilder_rsi(close, n):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = (-delta).clip(lower=0)
    ag = gain.ewm(alpha=1 / n, adjust=False).mean()
    al = loss.ewm(alpha=1 / n, adjust=False).mean()
    rsi = 100 - 100 / (1 + ag / al)
    return rsi.where(al > 0, 100.0).where(delta.notna().cumsum() > 0)


def market_up(nifty, cfg):
    """Nifty close above its SMA200, indexed by Nifty's dates."""
    sma = nifty.close.rolling(cfg["sma_len"], min_periods=cfg["sma_len"]).mean()
    return pd.Series((nifty.close > sma).to_numpy(), index=pd.DatetimeIndex(nifty.date))


def indicators(d, cal, mkt_up, cfg, start=None):
    """Adds rsi5, sma200, liquidity, eligibility (ok), the market state and the two signals:
    setup = RSI5 < 20 & close > SMA200 & liquid & ok   (shadow track)
    signal = setup & Nifty above its SMA200              (main track)"""
    d = d.copy()
    c = d.close
    d["rsi5"] = wilder_rsi(c, cfg["rsi_len"])
    d["sma200"] = c.rolling(cfg["sma_len"], min_periods=cfg["sma_len"]).mean()
    unch = (d.close == d.close.shift(1)).astype(float)
    flat = (d.high == d.low).astype(float)
    w, mp, lim = cfg["quant_window"], cfg["quant_min_periods"], cfg["quant_limit"]
    quant = ((unch.rolling(w, min_periods=mp).mean() > lim) | (flat.rolling(w, min_periods=mp).mean() > lim)).to_numpy()
    miss = missing_sessions(d.date.values, cal)
    block = np.zeros(len(d), bool)
    for i in np.flatnonzero(miss >= cfg["gap_min"]):
        block[i:i + cfg["gap_block"]] = True
    base = (d.sma200.notna() & d.rsi5.notna()).to_numpy().copy()
    if start is not None:
        base &= (d.date >= pd.Timestamp(start)).to_numpy()
    d["ok"] = base & ~block & ~quant
    d["liq"] = (d.close * d.volume).rolling(cfg["liq_window"], min_periods=cfg["liq_window"]).median()
    d["liquid"] = (d.liq >= cfg["liq_floor_rs"]).to_numpy()
    d["mkt_up"] = mkt_up.reindex(d.date, method="ffill").fillna(False).to_numpy(bool)
    r = d.rsi5.to_numpy(float)
    with np.errstate(invalid="ignore"):
        e1 = (r < cfg["rsi_entry_below"]) & (d.close.to_numpy(float) > d.sma200.to_numpy(float))
    d["setup"] = e1 & d.liquid.to_numpy() & d.ok.to_numpy()
    d["signal"] = d.setup.to_numpy() & d.mkt_up.to_numpy()
    return d


# ---- the portfolio ---------------------------------------------------------------------------------------------------
class Book:
    """Slot portfolio, one session at a time. Exits, then entries, at the open; exit conditions and new signals at the
    close; idle cash earns the cash rate.

    Research mode (integer=False): fractional units sized at the fill open, as in engine_os.portfolio.
    Paper mode (integer=True): whole shares sized at the signal-day close (the order is prepared before the open),
    filled at the open, cut back if cash is short; a stock priced above its allocation is skipped."""

    def __init__(self, syms, cfg, cost, capital=1.0, integer=False):
        self.syms = list(syms)
        n = len(self.syms)
        self.idx = {s: j for j, s in enumerate(self.syms)}
        self.cost, self.integer, self.capital = float(cost), bool(integer), float(capital)
        self.rf, self.slots, self.weight = cfg["cash_rate"], cfg["slots"], cfg["weight"]
        self.max_new, self.exit_thr, self.time_stop = cfg["max_new"], cfg["rsi_exit_above"], cfg["time_stop"]
        self.held = np.zeros(n, bool)
        self.pend = np.zeros(n, bool)
        self.pend_why = [""] * n
        self.units = np.zeros(n)
        self.ent_px = np.zeros(n)
        self.alloc = np.zeros(n)
        self.ent_k = np.zeros(n, int)
        self.ent_day = [None] * n
        self.sig_day = [None] * n
        self.cash = float(capital)
        self.prev_eq = float(capital)
        self.last_day = None
        self.k = -1                       # sessions processed - 1
        self.cand = []                    # (rsi, j, signal day, signal close)
        self.trades = []                  # closed trades
        self.fills = []                   # every fill (buy and sell)
        self.events = []                  # skips, unaffordable, corporate-action exits
        self.skipped = 0
        self.unaffordable = 0

    # -- helpers
    def _close(self, j, day, px, why):
        proceeds = self.units[j] * px * (1 - self.cost / 2)
        self.cash += proceeds
        self.trades.append(dict(sym=self.syms[j], sig_date=self.sig_day[j], entry_date=self.ent_day[j], exit_date=day,
                                entry=self.ent_px[j], exit=px, alloc=self.alloc[j], units=self.units[j],
                                hold=self.k - self.ent_k[j], why=why))
        self.fills.append(dict(date=day, sym=self.syms[j], side="SELL", units=self.units[j], price=px,
                               cash_flow=proceeds, why=why))
        self.held[j] = self.pend[j] = False
        self.pend_why[j] = ""
        self.units[j] = 0.0

    def session(self, day, O, C, R, S, Cf, ends, n_since):
        """Process one session. O, C, R, S, Cf, ends are arrays over self.syms (NaN / False where the stock has no
        candle); Cf is the last known close; n_since(j, signal_day) counts the stock's own sessions after its signal
        day up to this one (the time stop)."""
        self.k += 1
        if self.last_day is not None:
            self.cash *= (1 + self.rf) ** ((day - self.last_day).days / 365)
        for j in np.flatnonzero(self.held & self.pend):                    # exits at the open
            if not np.isnan(O[j]):
                self._close(j, day, O[j], "exit_" + self.pend_why[j])
        n_new = 0
        for r, j, sig_day, c_sig in sorted(self.cand, key=lambda x: (x[0], x[1])):   # entries, lowest RSI first
            if self.held[j] or np.isnan(O[j]):
                continue
            if n_new >= self.max_new or self.held.sum() >= self.slots:
                self.skipped += 1
                self.events.append(dict(date=day, sym=self.syms[j], event="skip_full", rsi=r))
                continue
            alloc = min(self.weight * self.prev_eq, self.cash)
            if alloc <= 1e-12 * self.capital:
                self.skipped += 1
                self.events.append(dict(date=day, sym=self.syms[j], event="skip_no_cash", rsi=r))
                continue
            if self.integer:
                q = math.floor(alloc * (1 - self.cost / 2) / c_sig)
                spend = q * O[j] / (1 - self.cost / 2)
                if spend > self.cash:
                    q = math.floor(self.cash * (1 - self.cost / 2) / O[j])
                    spend = q * O[j] / (1 - self.cost / 2)
                if q < 1:
                    self.unaffordable += 1
                    self.events.append(dict(date=day, sym=self.syms[j], event="unaffordable", rsi=r))
                    continue
                units = float(q)
            else:
                units = alloc * (1 - self.cost / 2) / O[j]
                spend = alloc
            self.units[j] = units
            self.cash -= spend
            self.held[j], self.ent_px[j], self.ent_k[j], self.alloc[j] = True, O[j], self.k, spend
            self.ent_day[j], self.sig_day[j] = day, sig_day
            self.fills.append(dict(date=day, sym=self.syms[j], side="BUY", units=units, price=O[j], cash_flow=-spend,
                                   why=f"rsi5 {r:.2f} on {pd.Timestamp(sig_day).date()}"))
            n_new += 1
        for j in np.flatnonzero(self.held & ~self.pend):                   # exit conditions at the close
            if ends[j]:
                self._close(j, day, C[j], "data_end")
                continue
            if not np.isnan(C[j]):
                if R[j] > self.exit_thr:
                    self.pend[j], self.pend_why[j] = True, "rsi"
                elif self.time_stop and n_since(j, self.sig_day[j]) >= self.time_stop:
                    self.pend[j], self.pend_why[j] = True, "time"
        mv = float(np.nansum(self.units * Cf))
        equity = self.cash + mv
        self.cand = [(R[j], j, day, C[j]) for j in np.flatnonzero(S & ~self.held)]
        self.prev_eq = equity
        self.last_day = day
        return dict(date=day, equity=equity, cash=self.cash, invested=mv, exposure=mv / equity,
                    positions=int(self.held.sum()), new=n_new)

    def liquidate(self, day, Cf, why="period_end"):
        for j in np.flatnonzero(self.held):
            self._close(j, day, Cf[j], why)
        return self.cash

    def close_corporate_action(self, sym, day_booked, cum_date, cum_close):
        """A recorded break on a held stock: sell at the last close before the break (DESIGN.md section 5)."""
        j = self.idx[sym]
        if not self.held[j]:
            return False
        self._close(j, day_booked, cum_close, "corp_action")
        self.trades[-1]["exit_date"] = cum_date
        self.events.append(dict(date=day_booked, sym=sym, event="corp_action_exit", rsi=np.nan))
        return True

    def rescale(self, sym, ratio):
        """The vendor re-adjusted past prices by `ratio` (new / old) on a held stock: keep the value unchanged."""
        j = self.idx[sym]
        if self.held[j]:
            self.units[j] /= ratio
            self.ent_px[j] *= ratio
        self.cand = [(r, jj, d, c * ratio if jj == j else c) for r, jj, d, c in self.cand]

    # -- state for the paper ledger (exact float round-trip through JSON)
    def to_state(self):
        def ds(x):
            return None if x is None else str(pd.Timestamp(x).date())
        pos = [dict(sym=self.syms[j], units=float(self.units[j]), entry_px=float(self.ent_px[j]),
                    entry_date=ds(self.ent_day[j]), sig_date=ds(self.sig_day[j]), alloc=float(self.alloc[j]),
                    ent_k=int(self.ent_k[j]), pending_exit=bool(self.pend[j]), pending_why=self.pend_why[j])
               for j in np.flatnonzero(self.held)]
        cand = [dict(sym=self.syms[j], rsi=float(r), sig_date=ds(d), close=float(c)) for r, j, d, c in self.cand]
        return dict(cash=self.cash, prev_eq=self.prev_eq, capital=self.capital, cost=self.cost, integer=self.integer,
                    last_session=ds(self.last_day), k=self.k, positions=pos, candidates=cand, skipped=self.skipped,
                    unaffordable=self.unaffordable)

    @classmethod
    def from_state(cls, st, syms, cfg):
        b = cls(syms, cfg, st["cost"], st["capital"], st["integer"])
        b.cash, b.prev_eq, b.k = st["cash"], st["prev_eq"], st["k"]
        b.last_day = None if st["last_session"] is None else pd.Timestamp(st["last_session"])
        b.skipped, b.unaffordable = st["skipped"], st["unaffordable"]
        for p in st["positions"]:
            j = b.idx[p["sym"]]
            b.held[j], b.units[j], b.ent_px[j], b.alloc[j] = True, p["units"], p["entry_px"], p["alloc"]
            b.ent_day[j], b.sig_day[j] = pd.Timestamp(p["entry_date"]), pd.Timestamp(p["sig_date"])
            b.ent_k[j], b.pend[j], b.pend_why[j] = p["ent_k"], p["pending_exit"], p["pending_why"]
        b.cand = [(c["rsi"], b.idx[c["sym"]], pd.Timestamp(c["sig_date"]), c["close"]) for c in st["candidates"]]
        return b


def trades_frame(trades, cost, rf):
    cols = ["sym", "sig_date", "entry_date", "exit_date", "entry", "exit", "alloc", "units", "hold", "why"]
    tr = pd.DataFrame(trades, columns=cols)
    for c in ("sig_date", "entry_date", "exit_date"):
        tr[c] = pd.to_datetime(tr[c])
    tr["gross"] = tr.exit / tr.entry - 1
    tr["net"] = tr.gross - cost
    tr["fin"] = rf * (tr.exit_date - tr.entry_date).dt.days / 365
    tr["net_x"] = tr.net - tr.fin
    return tr
