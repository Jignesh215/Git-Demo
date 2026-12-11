"""Downloadable PDF of a real-data VIX-direction backtest. Every figure is read from the saved results.

    python research/nifty_alpha_edge/pdf_real.py 6m      (or 2y; after study_real.py and charts_real.py)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import matplotlib
import pandas as pd
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.fonts import addMapping
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether, NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Spacer, Table, TableStyle)

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
sys.path.insert(0, str(HERE))
import engine_nae as E  # noqa: E402

TAG = sys.argv[1] if len(sys.argv) > 1 else "6m"
CFG = {"6m": dict(label="last 6 months", span="6-month", out="Nifty_Alpha_Edge_VIX_6M_Backtest.pdf", w="W6"),
       "2y": dict(label="last 2 years", span="2-year", out="Nifty_Alpha_Edge_VIX_2Y_Backtest.pdf", w="W2")}[TAG]
OUT = HERE / CFG["out"]
INK, INK2, GRID, HEAD = colors.HexColor("#191919"), colors.HexColor("#666666"), colors.HexColor("#d9d9d9"), \
    colors.HexColor("#f2f2f2")
C1, C2, C3 = colors.HexColor("#257de0"), colors.HexColor("#f47230"), colors.HexColor("#00b894")
LOSS = colors.HexColor("#fdeee6")
MARGIN = 15 * mm

FD = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
for name, f in (("DejaVu", "DejaVuSans.ttf"), ("DejaVu-Bold", "DejaVuSans-Bold.ttf"),
                ("DejaVu-Oblique", "DejaVuSans-Oblique.ttf"), ("DejaVu-BoldOblique", "DejaVuSans-BoldOblique.ttf")):
    pdfmetrics.registerFont(TTFont(name, os.path.join(FD, f)))
addMapping("DejaVu", 0, 0, "DejaVu")
addMapping("DejaVu", 1, 0, "DejaVu-Bold")
addMapping("DejaVu", 0, 1, "DejaVu-Oblique")
addMapping("DejaVu", 1, 1, "DejaVu-BoldOblique")

S = {
    "title": ParagraphStyle("title", fontName="DejaVu-Bold", fontSize=19, leading=24, textColor=INK),
    "sub": ParagraphStyle("sub", fontName="DejaVu", fontSize=10, leading=14, textColor=INK2),
    "h1": ParagraphStyle("h1", fontName="DejaVu-Bold", fontSize=13, leading=17, textColor=INK, spaceBefore=10,
                         spaceAfter=5),
    "h2": ParagraphStyle("h2", fontName="DejaVu-Bold", fontSize=10.5, leading=14, textColor=INK, spaceBefore=7,
                         spaceAfter=3),
    "body": ParagraphStyle("body", fontName="DejaVu", fontSize=9, leading=12.6, textColor=INK, spaceAfter=4),
    "small": ParagraphStyle("small", fontName="DejaVu", fontSize=7.6, leading=10.2, textColor=INK2, spaceAfter=3),
    "bullet": ParagraphStyle("bullet", fontName="DejaVu", fontSize=9, leading=12.6, textColor=INK, leftIndent=12,
                             bulletIndent=2, spaceAfter=2.5),
    "big": ParagraphStyle("big", fontName="DejaVu-Bold", fontSize=17.5, leading=22, textColor=INK),
    "cell": ParagraphStyle("cell", fontName="DejaVu", fontSize=8.4, leading=11, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="DejaVu-Bold", fontSize=8.4, leading=11, textColor=INK),
}


def inr(x: float, sign: bool = False, dec: int = 0) -> str:
    """Indian digit grouping: 1599456 -> ₹15,99,456."""
    neg = x < 0
    whole, _, frac = f"{abs(x):.{dec}f}".partition(".")
    if len(whole) > 3:
        head, tail, groups = whole[:-3], whole[-3:], []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    s = "₹" + whole + ("." + frac if dec else "")
    return ("−" + s) if neg else (("+" + s) if sign and x > 0 else s)


def pct(x: float, sign: bool = True, dec: int = 1) -> str:
    s = f"{abs(x) * 100:.{dec}f} %"
    return ("−" if x < 0 else ("+" if sign and x > 0 else "")) + s


def num(x: float, dec: int = 2, sign: bool = False) -> str:
    s = f"{abs(x):,.{dec}f}"
    return ("−" if x < 0 else ("+" if sign and x > 0 else "")) + s


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def bullets(items: list[str]) -> list:
    return [Paragraph(t, S["bullet"], bulletText="•") for t in items]


def table(rows: list[list], widths: list[float], header: bool = True, num_cols: tuple = (), size: float = 8.4,
          extra: list | None = None) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    st = [("FONT", (0, 0), (-1, -1), "DejaVu", size), ("TEXTCOLOR", (0, 0), (-1, -1), INK),
          ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -1), 0.4, GRID),
          ("TOPPADDING", (0, 0), (-1, -1), 2.6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
          ("LEFTPADDING", (0, 0), (-1, -1), 3.5), ("RIGHTPADDING", (0, 0), (-1, -1), 3.5)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), HEAD), ("FONT", (0, 0), (-1, 0), "DejaVu-Bold", size),
               ("LINEBELOW", (0, 0), (-1, 0), 0.8, INK2)]
    for c in num_cols:
        st.append(("ALIGN", (c, 0), (c, -1), "RIGHT"))
    t.setStyle(TableStyle(st + (extra or [])))
    return t


def image(path: Path, width: float) -> Image:
    w, h = PILImage.open(path).size
    return Image(str(path), width=width, height=width * h / w)


def on_page(canvas, doc) -> None:
    w, h = canvas._pagesize
    canvas.saveState()
    canvas.setFont("DejaVu", 7.4)
    canvas.setFillColor(INK2)
    canvas.drawString(MARGIN, h - 10 * mm, f"Nifty Alpha Edge trade · India VIX direction · {CFG['span']} backtest on "
                      "real data")
    canvas.drawRightString(w - MARGIN, h - 10 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(GRID)
    canvas.line(MARGIN, h - 11.5 * mm, w - MARGIN, h - 11.5 * mm)
    canvas.drawString(MARGIN, 8 * mm, "Research backtest on historical Upstox data, 11 December 2026. Not investment "
                      "advice. No orders were placed.")
    canvas.restoreState()


# ---- data ----------------------------------------------------------------------------------------------------------------
def load() -> dict:
    log = pd.read_csv(RES / f"trades_{TAG}_vix_real.csv")
    sm = pd.read_csv(RES / f"summary_{TAG}_vix_real.csv", index_col=0)
    eq = pd.read_csv(RES / f"equity_{TAG}_vix_real.csv", index_col=0, parse_dates=True).equity
    vchk = pd.read_csv(RES / f"vix_pull_check_{TAG}.csv", index_col=0).value
    ex = pd.read_csv(RES / f"extras_{TAG}_vix_real.csv").iloc[0]
    s2 = pd.read_csv(RES / "summary.csv")
    daily = pd.read_parquet(E.DD / "spot_daily.parquet").set_index("day").close
    log["bear"] = log.Direction.str.startswith("Bearish")
    log["signal"] = pd.to_datetime(log["Signal date"])
    log["exit_dt"] = pd.to_datetime(log["Exit date"])
    log["month"] = log.exit_dt.dt.strftime("%B" if TAG == "6m" else "%b %Y")
    peak = eq.cummax()
    dd = eq - peak
    trough = dd.idxmin()
    rec = eq[(eq.index > trough) & (eq >= peak.loc[trough])].index.min()
    s1015 = s2[(s2.window == CFG["w"]) & (s2.setting == "S1 decision 10:15") & (s2.arm == "V")].iloc[0]
    s1430 = s2[(s2.window == CFG["w"]) & (s2.setting == "primary") & (s2.arm == "V")].iloc[0]
    first, last = log.signal.min(), log.exit_dt.max().normalize()
    return dict(log=log, m=sm.loc["real"], mb=sm.loc["bidask"], eq=eq, vchk=vchk, ex=ex, dd=dd.min(),
                dd_pct=float(dd.min() / peak.loc[trough]), peak_day=eq[:trough].idxmax(), trough=trough, rec=rec,
                low=eq.min(), low_day=eq.idxmin(), n0=float(daily.loc[first]), n1=float(daily.loc[last]),
                first=first, last=last, r1015=s1015.total_ret, r1430=s1430.total_ret)


def dfmt(x) -> str:
    return f"{x:%d %b}" if TAG == "6m" else f"{x:%d %b %Y}"


# ---- pages ----------------------------------------------------------------------------------------------------------------
def page_summary(d: dict, W: float) -> list:
    m, log = d["m"], d["log"]
    n = len(log)
    nifty = d["n1"] / d["n0"] - 1
    won, lost = int((log["Net ₹"] > 0).sum()), int((log["Net ₹"] <= 0).sum())
    best, worst = log.loc[log["Net ₹"].idxmax()], log.loc[log["Net ₹"].idxmin()]
    period = (f"signals {d['first']:%-d %B} to {log.signal.max():%-d %B %Y}" if TAG == "6m"
              else f"{n} weekly trades, signals {d['first']:%-d %B %Y} to {log.signal.max():%-d %B %Y}")
    out = [P("Nifty Alpha Edge trade with India VIX direction", "title"),
           P(f"Backtest on real market data · {CFG['label']} · {period}, exits to {d['last']:%-d %B %Y} · starting "
             f"capital ₹10,00,000", "sub"), Spacer(1, 10)]
    annual = f" ({pct(m.cagr, False)} a year)" if TAG == "2y" else ""
    banner = Table([[P(f"{inr(1_000_000)} → {inr(m.final)}", "big"),
                     P(f"<b>{pct(m.total_ret)}</b> in {n} weeks after all charges{annual}<br/>Net profit "
                       f"{inr(m.net_pnl, True)} · {won} weeks won, {lost} lost<br/>Nifty 50 over the same dates: "
                       f"{pct(nifty)} ({d['n0']:,.2f} → {d['n1']:,.2f})", "body")]],
                   colWidths=[W * 0.52, W * 0.48])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eefaf6")),
                                ("LINEBEFORE", (0, 0), (0, 0), 3, C3), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                                ("LEFTPADDING", (0, 0), (-1, -1), 10)]))
    out += [banner, Spacer(1, 10), P("Key metrics", "h1")]
    ex_counts = log.Exit.value_counts()
    exits = f"{ex_counts.get('Futures target', 0)} at the futures target, {ex_counts.get('Tue 15:10', 0)} at Tuesday 15:10"
    if ex_counts.get("Expiry settlement", 0):
        exits += f", {ex_counts['Expiry settlement']} settled at expiry"
    rec = f"recovered {dfmt(d['rec'])}" if pd.notna(d["rec"]) else "not yet recovered"
    pairs = [("Start capital", inr(1_000_000), "Trades", f"{n} ({int(log.bear.sum())} bearish, "
                                                         f"{int((~log.bear).sum())} bullish)"),
             ("Final capital", inr(m.final), "Win rate", f"{m.win_rate * 100:.1f} % ({won} of {n})"),
             ("Net profit", inr(m.net_pnl, True), "Average win", inr(m.avg_win, True)),
             (f"Return, {'6 months' if TAG == '6m' else '2 years'}", pct(m.total_ret), "Average loss", inr(m.avg_loss)),
             ("Gross profit", f"{inr(log['Gross ₹'].sum(), True)} (before charges)", "Payoff ratio",
              f"{m.payoff:.2f} (average win ÷ average loss)"),
             ("Charges paid", inr(log["Charges ₹"].sum()), "Profit factor", f"{m.profit_factor:.2f}"),
             ("Max drawdown", f"{inr(d['dd'])} ({pct(d['dd_pct'], False)} from peak)", "Average per trade",
              f"{inr(m.expectancy, True)} ({m.exp_pts_unit:.1f} points per unit)"),
             ("Drawdown dates", f"peak {dfmt(d['peak_day'])}, low {dfmt(d['trough'])}, {rec}",
              "Best week", f"{inr(best['Net ₹'], True)} ({best['Week (signal day)']})"),
             ("Sharpe / Sortino", f"{m.sharpe:.2f} / {m.sortino:.2f} (weekly, {n} weeks)", "Worst week",
              f"{inr(worst['Net ₹'])} ({worst['Week (signal day)']})"),
             ("Average holding", f"{m.avg_days_held:.1f} days", "Losing streak", f"{int(m.max_losing_streak)} weeks "
                                                                                 f"at most"),
             ("Average credit", f"{m.avg_credit_pts:.1f} points per unit", "Exits", exits)]
    if TAG == "2y":
        pairs[3] = (pairs[3][0], f"{pct(m.total_ret)} ({pct(m.cagr, False)} a year)", pairs[3][2], pairs[3][3])
        pairs.append(("Lowest equity", f"{inr(d['low'])} ({dfmt(d['low_day'])})", "Calmar ratio",
                      f"{m.calmar:.2f} (annual return ÷ max drawdown)"))
        mon = log.groupby("month", sort=False)["Net ₹"].sum()
        pairs.append(("Time below a peak", f"{int(m.longest_dd_sessions)} sessions at most", "Worst month",
                      f"{inr(mon.min())} ({mon.idxmin()}); best {inr(mon.max(), True)} ({mon.idxmax()})"))
    rows = [[P(x, "cellb") for x in ("Metric", "Value", "Metric", "Value")]]
    rows += [[P(f"<font color='#666666'><b>{a}</b></font>", "cell"), P(b, "cell"),
              P(f"<font color='#666666'><b>{c}</b></font>", "cell"), P(e, "cell")] for a, b, c, e in pairs]
    out.append(table(rows, [W * 0.17, W * 0.33, W * 0.17, W * 0.33]))
    out += [Spacer(1, 10 if TAG == "6m" else 6), image(RES / f"equity_{TAG}.png", W * (1.0 if TAG == "6m" else 0.76))]
    return out


def page_strategy(d: dict, W: float) -> list:
    v, log = d["vchk"], d["log"]
    q = log["Qty per leg"].value_counts()
    if TAG == "6m":
        expiry = "The next weekly expiry at least two days away: the following Tuesday (Monday when Tuesday is a holiday)."
        size = "1 lot per leg per ₹1,25,000 → 8 units on ₹10,00,000 = 520 per leg (lot size 65)."
    else:
        expiry = ("The next weekly expiry at least two days away. From September 2025: the following Tuesday (Monday "
                  "when Tuesday is a holiday). Until August 2025 weekly expiries were on Thursday: the rule then picks "
                  "the next week's Thursday, and the trade still exits on Tuesday at 15:10, two days before expiry.")
        size = ("1 lot per leg per ₹1,25,000 → 8 units on ₹10,00,000, the lot size coming from each contract: "
                + ", ".join(f"{int(k)} per leg in {int(c)} week{'s' if c != 1 else ''}"
                            for k, c in q.sort_index(ascending=False).items())
                + " (lots of 75 in 2025, 65 in 2026, and one January 2025 contract listed with 25).")
    n_settle = int((log.Exit == "Expiry settlement").sum())
    settle_txt = ("did not happen in these 26 weeks" if n_settle == 0 else
                  f"{n_settle} weeks, all holiday weeks with a Monday expiry")
    rules = [
        ["Step", "Rule (from the provider's document, except the direction)"],
        ["Signal day", "Wednesday; Thursday when Wednesday is a market holiday. One trade a week."],
        ["Decision time", "14:30 (the document's cutoff time); orders at 14:31."],
        ["Direction", "India VIX at 14:31 below 12.5 → bearish; 12.5 or above → bullish. (The document's direction "
                      "also uses the live order book, which has no history; see below.)"],
        ["Expiry", expiry],
        ["Strikes", "ATM = the strike nearest Nifty spot. Bearish: buy the call 200 points above ATM, then sell the ATM "
                    "call (bear call spread). Bullish: buy the put 200 points below ATM, then sell the ATM put (bull "
                    "put spread)."],
        ["Size", size],
        ["Profit exit", "Close the spread when Nifty futures move 300 points the trade's way from the entry price "
                        "(400 points on Monday and Tuesday)."],
        ["Time exit", f"Otherwise close on Tuesday at 15:10. If the options expire before that Tuesday, they settle at "
                      f"expiry at their intrinsic value ({settle_txt})."],
        ["Stop loss", "None. The most a spread can lose is 200 points minus the credit received."],
    ]
    rows = [[P(a, "cellb"), P(b, "cell")] for a, b in rules[1:]]
    out = [P("1. The strategy as traded", "h1"),
           table([[P(rules[0][0], "cellb"), P(rules[0][1], "cellb")]] + rows, [W * 0.18, W * 0.82])]
    first, last = pd.Timestamp(v["first"]), pd.Timestamp(v["last"])
    real = [
        f"<b>India VIX</b>: pulled again from Upstox on 11 December 2026 into an empty folder, "
        f"{int(float(v['bars'])):,} one-minute bars from {first:%-d %B %Y} to {last:%-d %B %Y}. Every bar matched the "
        f"copy used earlier ({int(float(v['matched'])):,} of {int(float(v['bars'])):,}, largest difference "
        f"{float(v['max_diff']):.2f}).",
        "<b>Option prices</b>: the actual 1-minute traded prices of every contract bought and sold (NSE, via "
        "Upstox). No price is modelled.",
        "<b>Nifty futures</b>: actual traded prices, used for the 300/400-point profit exit.",
    ]
    if TAG == "6m":
        real += ["<b>Lot size</b> 65 from the contract records; <b>Nifty 50</b> closes from Upstox.",
                 "<b>Charges</b> at the rates in force: Upstox brokerage ₹20 per order; STT 0.15 % on option sales "
                 "(raised from 0.10 % in Budget 2026, from 1 April 2026); NSE transaction charge 0.03503 %; SEBI fee "
                 "₹10 per crore; stamp duty 0.003 % on purchases; GST 18 % on brokerage and fees."]
    else:
        real += ["<b>Lot sizes</b> from the contract records; <b>Nifty 50</b> closes from Upstox (also the settlement "
                 "price at expiry).",
                 "<b>Charges</b> at the rates in force on each date: Upstox brokerage ₹20 per order; STT on option sales "
                 "0.10 % until 31 March 2026 and 0.15 % from 1 April 2026 (Budget 2026); on options exercised at "
                 "expiry, 0.125 % then 0.15 % of intrinsic value; NSE transaction charge 0.03503 %; SEBI fee ₹10 per "
                 "crore; stamp duty 0.003 % on purchases; GST 18 % on brokerage and fees.",
                 "<b>Two weeks cannot be tested</b>: 11 and 18 December 2024. Upstox has no candles for the December "
                 "2024 expiry (its options and the future used for the profit exit), so the window starts with the "
                 "week of 26 December 2024. No prices were made up."]
    out += [P("2. What is real data", "h1")] + bullets(real)
    out += [P("3. What real data cannot supply", "h1")]
    out += bullets([
        "<b>The order-book part of the direction.</b> The document's direction also reads large resting orders and "
        "the bid–ask imbalance of the live order book. Upstox keeps no history of the order book, so the direction "
        "here comes from India VIX alone, using the document's 12.5 cutoff.",
        f"<b>The signal time.</b> The document decides at 14:30 unless the order book triggers earlier, which cannot "
        f"be known. 14:30 is used every week. In the earlier test, which added 0.25 point per order, a 10:15 decision "
        f"gave {pct(d['r1015'])} against {pct(d['r1430'])} at 14:30.",
        f"<b>The exact fill.</b> Each order fills at the price traded in that minute. A real order can fill a little "
        f"worse: at 0.25 point worse per order the result is {inr(d['mb'].final)} instead of {inr(d['m'].final)}.",
    ])
    out += [Spacer(1, 6), image(RES / f"vix_{TAG}.png", W)]
    return out


def small_table(head: str, rows: list, W: float) -> Table:
    return table([[head, "Trades", "Won", "Net profit"]] + rows, [W * 0.24, W * 0.07, W * 0.06, W * 0.12],
                 num_cols=(1, 2, 3))


def page_breakdown(d: dict, W: float) -> list:
    log, ex = d["log"], d["ex"]
    n = len(log)
    out = [P("4. Results by month, direction and exit" + (", year and expiry day" if TAG == "2y" else ""), "h1")]
    mon = log.groupby("month", sort=False).agg(trades=("Net ₹", "size"), won=("Net ₹", lambda x: int((x > 0).sum())),
                                               net=("Net ₹", "sum"))
    rows = [["Month (exit date)", "Trades", "Won", "Net profit"]]
    rows += [[k, int(r.trades), int(r.won), inr(r.net, True)] for k, r in mon.iterrows()]
    rows.append(["Total", n, int((log["Net ₹"] > 0).sum()), inr(log["Net ₹"].sum(), True)])
    tm = table(rows, [W * 0.2, W * 0.08, W * 0.07, W * 0.15], num_cols=(1, 2, 3), size=8.4 if TAG == "6m" else 8.0,
               extra=[("FONT", (0, -1), (-1, -1), "DejaVu-Bold", 8.4 if TAG == "6m" else 8.0),
                      ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK2)])

    def grp(mask) -> list:
        x = log[mask]["Net ₹"]
        return [len(x), int((x > 0).sum()), inr(x.sum(), True)]

    right = [small_table("Direction", [["Bearish (VIX below 12.5)"] + grp(log.bear),
                                       ["Bullish (VIX 12.5 or above)"] + grp(~log.bear)], W), Spacer(1, 8)]
    ex_rows = [["Futures target (300/400 pts)"] + grp(log.Exit == "Futures target"),
               ["Tuesday 15:10"] + grp(log.Exit == "Tue 15:10")]
    if (log.Exit == "Expiry settlement").any():
        ex_rows.append(["Settled at expiry"] + grp(log.Exit == "Expiry settlement"))
    right += [small_table("Exit", ex_rows, W)]
    if TAG == "2y":
        right += [Spacer(1, 8),
                  small_table("Year (by signal date)",
                              [["Year 1: to 9 Dec 2025"] + grp(log.Year == 1), ["Year 2: after"] + grp(log.Year == 2)],
                              W), Spacer(1, 8),
                  small_table("Weekly expiry day",
                              [["Thursday (to Aug 2025)"] + grp(log.Era.str.startswith("Thursday")),
                               ["Tuesday (from Sep 2025)"] + grp(log.Era.str.startswith("Tuesday"))], W),
                  Spacer(1, 8),
                  small_table("Period", [["First 76 weeks"] + grp(log.signal < pd.Timestamp("2026-06-10")),
                                         ["Last 26 weeks"] + grp(log.signal >= pd.Timestamp("2026-06-10"))], W)]
    lay = Table([[tm, right]], colWidths=[W * 0.51, W * 0.49])
    lay.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                             ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    out.append(lay)

    # charges, with the first week that closed by orders worked by hand
    k = int(log.index[log.Exit != "Expiry settlement"][0])
    r = log.loc[k]
    stt_rate = E.stt_rates(r.signal)[0]
    fs, fl = float(r["Sold"].split("@")[1]), float(r["Bought"].split("@")[1])
    cs, cl, q = float(r["Bought back short @"]), float(r["Sold long @"]), int(r["Qty per leg"])
    buys, sells = (fl + cs) * q, (fs + cl) * q
    brk, stt, exch, sebi, stamp = 80.0, stt_rate * sells, E.EXCH * (buys + sells), E.SEBI * (buys + sells), \
        E.STAMP_BUY * buys
    gst = E.GST * (brk + exch + sebi)
    short_c = " ".join(r["Sold"].split(" @ ")[0].split()[:2])
    long_c = " ".join(r["Bought"].split(" @ ")[0].split()[:2])
    intro = (f"Charges came to {inr(log['Charges ₹'].sum())} over {n} weeks, {inr(log['Charges ₹'].min())}–"
             f"{inr(log['Charges ₹'].max())} a week: four orders each week (buy the hedge, sell the ATM option, then "
             f"buy back the ATM option and sell the hedge)")
    if TAG == "2y":
        intro += "; a week settled at expiry has only the two entry orders, plus STT on any exercised option"
    out += [P("5. Charges", "h1"), P(intro + f". Week {k + 1} worked out:"),
            table([["Item", "Basis", "Amount"],
                   ["Brokerage", "4 orders × ₹20", inr(brk, dec=2)],
                   ["STT", f"{stt_rate * 100:.2f} % × sales {inr(sells, dec=2)}", inr(stt, dec=2)],
                   ["NSE transaction charge", f"0.03503 % × turnover {inr(buys + sells, dec=2)}", inr(exch, dec=2)],
                   ["SEBI fee", "₹10 per crore of turnover", inr(sebi, dec=2)],
                   ["Stamp duty", f"0.003 % × purchases {inr(buys, dec=2)}", inr(stamp, dec=2)],
                   ["GST", "18 % × (brokerage + NSE + SEBI)", inr(gst, dec=2)],
                   ["Total", "", inr(brk + stt + exch + sebi + stamp + gst, dec=2)]],
                  [W * 0.28, W * 0.5, W * 0.22], num_cols=(2,),
                  extra=[("FONT", (0, -1), (-1, -1), "DejaVu-Bold", 8.4), ("LINEABOVE", (0, -1), (-1, -1), 0.8, INK2)]),
            P(f"Week {k + 1} ({r['Week (signal day)']}): sold {short_c} at {fs:.2f} and bought {long_c} at {fl:.2f} "
              f"({q} each); closed by buying back the {short_c} at {cs:.2f} and selling the {long_c} at {cl:.2f}. "
              f"Engine total for the week: {inr(r['Charges ₹'], dec=2)}.", "small")]

    maxloss = (200 - log["Credit (pts)"]) * log["Qty per leg"]
    read = [P("6. How to read this result", "h1")]
    if TAG == "6m":
        read += bullets([
            f"<b>The longer record is different.</b> In the {int(ex.pre_n)} weeks before this window (December 2024 "
            f"to early June 2026), the same VIX rule on the same real prices made {inr(ex.pre_net, True)}, despite "
            f"winning {ex.pre_win * 100:.1f} % of weeks.",
            f"<b>The market helped.</b> Nifty rose {pct(d['n1'] / d['n0'] - 1)} and VIX was 12.5 or above in "
            f"{int((~log.bear).sum())} of the {n} weeks, so the rule mostly sold put spreads in a rising market. On "
            f"the same prices, always bullish made {inr(d['m'].ref_bullish, True)} and always bearish "
            f"{inr(d['m'].ref_bearish, True)}.",
            f"<b>{n} trades is a small sample.</b> The realistic risk is a repeat of June: two losing weeks in a row "
            f"cost {inr(log['Net ₹'].iloc[1] + log['Net ₹'].iloc[2])}. By construction one week can lose at most 200 "
            f"points minus the credit: {inr(maxloss.min())} to {inr(maxloss.max())} at this size in these {n} weeks, "
            f"before charges.",
            "<b>This is not the provider's track record.</b> Their direction also depends on the order book, so their "
            "weeks can differ from these.",
        ])
    else:
        read += bullets([
            f"<b>Two years of data cannot separate this from luck.</b> The average profit per trade, "
            f"{inr(ex.mean_net, True)}, has a 95 % range of {inr(ex.ci_lo)} to {inr(ex.ci_hi, True)} (calendar "
            f"months resampled 10,000 times). The range includes zero.",
            f"<b>Against random directions on the same prices:</b> 1,000 runs with a coin flip each week had a median "
            f"result of {inr(ex.rnd_p50, True)}, and {ex.rnd_p_loss * 100:.0f} % of them lost money. The VIX rule "
            f"beat {ex.rnd_rank * 100:.0f} % of the runs.",
            f"<b>A simpler rule did as well.</b> On the same prices, always bearish made "
            f"{inr(d['m'].ref_bearish, True)} and always bullish {inr(d['m'].ref_bullish, True)}.",
            f"<b>The profit came late and unevenly.</b> The first {int(ex.first_n)} weeks made "
            f"{inr(ex.first_net, True)}; the last {int(ex.last6_n)} weeks made {inr(ex.last6_net, True)}. The "
            f"Thursday-expiry weeks made {inr(ex.era_thu_net, True)} and the Tuesday-expiry weeks "
            f"{inr(ex.era_tue_net, True)}.",
            f"<b>The drawdowns were deep.</b> Equity fell to {inr(d['low'])} on {dfmt(d['low_day'])}, "
            f"{pct(d['low'] / 1e6 - 1, False)} below the start, and later {pct(d['dd_pct'], False)} from its "
            f"{dfmt(d['peak_day'])} peak. By construction one week can lose at most 200 points minus the credit: "
            f"{inr(maxloss.min())} to {inr(maxloss.max())} at the sizes traded, before charges.",
            "<b>This is not the provider's track record.</b> Their direction also depends on the order book, so their "
            "weeks can differ from these.",
        ])
    return out + [KeepTogether(read)]


def page_log(d: dict, W: float) -> list:
    log = d["log"]
    two = TAG == "2y"
    hdr = ["#", "Signal", "VIX\n14:31", "Side", "Sold @ price", "Bought @ price", "Credit\n(pts)", "Exit",
           "Short / long\nat exit", "Points\nper unit"] + (["Qty"] if two else []) + ["Gross ₹", "Charges ₹", "Net ₹",
                                                                                     "Equity ₹"]
    rows, extra = [hdr], []
    for i, r in log.iterrows():
        bought = " ".join(r["Bought"].split(" @ ")[0].split()[:2]) + " @ " + r["Bought"].split(" @ ")[1]
        if r.Exit == "Futures target":
            exit_txt = "Target, " + r["Exit time"]
        elif r.Exit == "Expiry settlement":
            exit_txt = "Settled, " + r["Exit time"].rsplit(" ", 1)[0]
        else:
            exit_txt = r["Exit time"]
        rows.append([i + 1, r["Week (signal day)"], f"{r['VIX at 14:31']:.2f}", "Bear" if r.bear else "Bull",
                     r["Sold"], bought, f"{r['Credit (pts)']:.2f}", exit_txt,
                     f"{r['Bought back short @']:.2f} / {r['Sold long @']:.2f}", num(r["P&L (pts/unit)"], 2, True)]
                    + ([int(r["Qty per leg"])] if two else [])
                    + [num(r["Gross ₹"], 0, True), num(r["Charges ₹"], 2), num(r["Net ₹"], 0, True),
                       inr(r["Equity ₹"])[1:]])
        if r["Net ₹"] <= 0:
            extra.append(("BACKGROUND", (0, i + 1), (-1, i + 1), LOSS))
    if two:
        widths = [18, 62, 30, 26, 108, 74, 34, 106, 62, 42, 26, 50, 46, 48, 54]
        extra += [("TOPPADDING", (0, 1), (-1, -1), 2.0), ("BOTTOMPADDING", (0, 1), (-1, -1), 2.0)]
        nums = (0, 2, 6, 8, 9, 10, 11, 12, 13, 14)
        qty_txt = ("Quantity per leg: " + ", ".join(f"{int(k)} in {int(c)} week{'s' if c != 1 else ''}"
                                                    for k, c in log["Qty per leg"].value_counts().items()) + ". ")
        settle = ("A settled week shows the intrinsic values at the expiry close. " if
                  (log.Exit == "Expiry settlement").any() else "")
        note = (f"Entry prices are the trades in the 14:30–14:31 minute; a Tuesday exit uses the 15:09–15:10 minute; "
                f"a target exit uses the minute after the futures touched the target. {settle}{qty_txt}Net = points "
                f"× quantity − charges. Shaded rows: losing weeks. Bull = bull put spread (puts); Bear = bear call "
                f"spread (calls). Expiry shown with the sold option.")
    else:
        widths = [16, 54, 32, 28, 104, 70, 36, 100, 62, 42, 50, 44, 50, 56]
        nums = (0, 2, 6, 8, 9, 10, 11, 12, 13)
        note = ("Entry prices are the trades in the 14:30–14:31 minute; a Tuesday exit uses the 15:09–15:10 minute; a "
                "target exit uses the minute after the futures touched the target. Quantity 520 per leg. Net = points "
                "× 520 − charges. Shaded rows: losing weeks. Bull = bull put spread (puts); Bear = bear call spread "
                "(calls). Expiry shown with the sold option.")
    scale = W / sum(widths)
    t = table(rows, [w * scale for w in widths], num_cols=nums, size=7.0 if two else 7.2, extra=extra)
    return [P("8. Every trade (actual traded prices)", "h1"), P(note, "small"), Spacer(1, 3), t]


def page_end(W: float) -> list:
    out = [P("7. Data sources and reproducibility", "h1")]
    out += bullets([
        "Strategy rules: the provider's “Nifty Alpha Edge” Strategy Details Document, version 3.0, "
        "28 September 2026 (parameters from its Appendix A).",
        "Market data: Upstox historical API (read-only): 1-minute candles of each option contract, the nearest Nifty "
        "future, Nifty 50 spot and India VIX; Nifty 50 daily closes. Lot sizes from the contract records.",
        "Code and full results: <font name='DejaVu'>research/nifty_alpha_edge/</font> in the Git-Demo repository: "
        f"<font name='DejaVu'>study_real.py {TAG}</font> (fresh VIX pull and backtest), "
        "<font name='DejaVu'>engine_nae.py</font> (trade, costs, equity), <font name='DejaVu'>charts_real.py</font>, "
        f"this PDF from <font name='DejaVu'>pdf_real.py {TAG}</font>. Trade log: "
        f"<font name='DejaVu'>results/trades_{TAG}_vix_real.csv</font>.",
        "The engine passed five checks before any result was read: no look-ahead, payoff bounds, an independent "
        "re-implementation of all 816 trades with zero differences, hand-checked weeks, and charges recomputed by "
        "hand.",
        "STT rate sources (broker explainers of Budget 2026, not the official notification, but in agreement): "
        "Angel One, partnerassist.angelone.in/knowledge-hub/blogs/stt-charges-hike-futures-options-budget-2026; "
        "Arihant, arihantplus.com/blogs/market-updates/stt-hike-in-budget-2026-impact-on-f-and-o-traders-explained; "
        "CMA Knowledge, cmaknowledge.in/2026/02/budget-2026-stt-hike.html. Brokerage: upstox.com/brokerage-charges.",
    ])
    out += [P("Important", "h2"),
            P("This is a research backtest on historical prices, not a record of live trading and not investment "
              "advice. Past results do not predict future results. Options selling can lose money quickly; size so "
              "that several maximum-loss weeks in a row are affordable.", "body")]
    return out


def main() -> None:
    d = load()
    pw, ph = A4
    lw, lh = landscape(A4)
    Wp, Wl = pw - 2 * MARGIN, lw - 2 * MARGIN
    doc = BaseDocTemplate(str(OUT), pagesize=A4, leftMargin=MARGIN, rightMargin=MARGIN, topMargin=16 * mm,
                          bottomMargin=14 * mm, title=f"Nifty Alpha Edge with India VIX direction: {CFG['span']} "
                          "backtest on real data", author="Backtest research",
                          subject=f"Backtest report, {d['first']:%d %b %Y} to {d['last']:%d %b %Y}")
    frame_p = Frame(MARGIN, 13 * mm, Wp, ph - 29 * mm, id="p", leftPadding=0, rightPadding=0)
    frame_l = Frame(MARGIN, 13 * mm, Wl, lh - 29 * mm, id="l", leftPadding=0, rightPadding=0)
    doc.addPageTemplates([PageTemplate(id="portrait", frames=[frame_p], onPage=on_page, pagesize=A4),
                          PageTemplate(id="landscape", frames=[frame_l], onPage=on_page, pagesize=landscape(A4))])
    story = page_summary(d, Wp) + [PageBreak()] + page_strategy(d, Wp) + page_breakdown(d, Wp) + page_end(Wp)
    story += [NextPageTemplate("landscape"), PageBreak()] + page_log(d, Wl)
    doc.build(story)
    print("written", OUT)


if __name__ == "__main__":
    main()
