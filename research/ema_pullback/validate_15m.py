import glob, os, sys, warnings
import pandas as pd
warnings.filterwarnings("ignore")
TF = sys.argv[sys.argv.index("--tf") + 1] if "--tf" in sys.argv else "15m"
LAST = {"15m": 1515, "5m": 1525}[TF]
rows = []
for f in sorted(glob.glob(f"panel/*_{TF}.parquet")):
    s = os.path.basename(f)[: -len(f"_{TF}.parquet")]; d = pd.read_parquet(f)
    hm = d.ts.dt.hour * 100 + d.ts.dt.minute; d = d[hm <= LAST]
    per = d.groupby(d.ts.dt.date).size()
    r = d.close.pct_change(); intrabar = (d.close / d.open - 1)
    rows.append(dict(sym=s, rows=len(d), sessions=len(per), short_sessions=(per < (20 if TF == "15m" else 60)).sum(), dup=d.ts.duplicated().sum(),
                     bad_ohlc=((d.low > d[["open", "close"]].min(axis=1) + 1e-9) | (d.high < d[["open", "close"]].max(axis=1) - 1e-9)).sum(),
                     nonpos=(d[["open", "high", "low", "close"]] <= 0).any(axis=1).sum(), max_bar_move=intrabar.abs().max(),
                     max_c2c=r.abs().max(), zero_range_bars=(d.high == d.low).mean()))
q = pd.DataFrame(rows); print(q.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
print("\nSUMMARY sessions min/max:", q.sessions.min(), q.sessions.max(), "| any dup:", q.dup.sum(), "| bad_ohlc total:", q.bad_ohlc.sum(),
      "| nonpos:", q.nonpos.sum(), "| max single-bar move:", q.max_bar_move.max().round(3))
