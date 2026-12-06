"""Demo on a real free sample: 97 US large caps x 10y of TradingView daily bars (anonymous websocket,
pulled with the cockpit's own tv_ws_history.py). Pre-registers a toy candidate (rank-average of 12-1
momentum and low-vol), then grades it against the mandatory ladder through the full scorer.
Large-cap, survivor-only sample: an illustration of the harness, NOT evidence about any model."""
import json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from harness import benchmarks, prereg, run

SRC = os.environ.get("SAMPLE", "/workspace/markets-platform/feasibility/us100_10y.parquet")
OUT = os.environ.get("OUT", "/workspace/markets-platform/feasibility/harness_demo")
os.makedirs(OUT, exist_ok=True)
p = pd.read_parquet(SRC)
p["symbol"] = p.symbol.str.split(":").str[-1]
p = p.sort_values(["symbol", "date"])
p["dollar_volume"] = (p.close * p.volume).groupby(p.symbol).transform(lambda s: s.rolling(20, min_periods=10).median())
sig = benchmarks.signals(p); lab = benchmarks.forward_excess(p, 21)
d = sig.merge(lab, on=["symbol", "fdate"]).merge(p[["symbol", "date", "dollar_volume"]].rename(columns={"date": "fdate"}))
wk = d.fdate.dt.to_period("W")
d = d[d.fdate == d.groupby(wk).fdate.transform("min")].dropna(subset=["y", "mom_12_1", "low_vol_63"])
led = os.path.join(OUT, "ledger.jsonl")
cfg = {"score": "mean(rank(mom_12_1), rank(low_vol_63))", "universe": "97 US large caps", "k": 10, "h": 21}
prereg.register("DEMO", "mom_lowvol_blend", cfg, None, "2017-2026", led)
r = d.groupby("fdate")
preds = d[["fdate", "symbol"]].assign(score=(r.mom_12_1.rank(pct=True) + r.low_vol_63.rank(pct=True)).values / 2)
rep, S = run.score(preds, d, "DEMO", "mom_lowvol_blend", k=10, ledger=led, asof=p.date.max())
json.dump(rep, open(os.path.join(OUT, "report.json"), "w"), indent=1, default=str)
open(os.path.join(OUT, "report.md"), "w").write(run.to_md(rep))
S.to_csv(os.path.join(OUT, "topk_series.csv"))
print(run.to_md(rep))
