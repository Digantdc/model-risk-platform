"""Mandatory free benchmarks (fixes V-04 / F-V3-12: every entrant must beat the single-feature ladder).

All signals are computed point-in-time from a long panel [symbol, date, close] using only bars on or
before the formation date. Ladder per docs/BENCHMARK_PROTOCOL.md (M-022) section 4, trimmed to the
signals that need no extra data: 12-1 momentum, low volatility, 21-day reversal, random.
"""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import stats

LADDER = ["mom_12_1", "low_vol_63", "rev_21", "random"]


def signals(panel: pd.DataFrame) -> pd.DataFrame:
    p = panel.sort_values(["symbol", "date"]).copy()
    g = p.groupby("symbol", group_keys=False).close
    p["mom_12_1"] = g.shift(21) / g.shift(252) - 1
    r = g.pct_change()
    p["low_vol_63"] = -r.groupby(p.symbol).transform(lambda s: s.rolling(63, min_periods=50).std())
    p["rev_21"] = -(p.close / g.shift(21) - 1)
    p["random"] = np.random.default_rng(7).random(len(p))
    return p[["symbol", "date"] + LADDER].rename(columns={"date": "fdate"})


def forward_excess(panel: pd.DataFrame, horizon=21, entry="next_open") -> pd.DataFrame:
    """Label: H-session forward return minus the cross-sectional equal-weight mean (excess)."""
    p = panel.sort_values(["symbol", "date"]).copy()
    g = p.groupby("symbol", group_keys=False)
    if entry == "next_open" and "open" in p:
        ent = g.open.shift(-1)
    else:
        ent = p.close
    ext = g.close.shift(-horizon)
    p["fwd"] = ext / ent - 1
    p["y"] = p.fwd - p.groupby("date").fwd.transform("mean")
    return p[["symbol", "date", "fwd", "y"]].rename(columns={"date": "fdate"})


def topk_series(df: pd.DataFrame, score: str, label="y", k=10, date="fdate") -> pd.Series:
    d = df.dropna(subset=[score, label])
    top = d.sort_values([date, score], ascending=[True, False]).groupby(date).head(k)
    return top.groupby(date)[label].mean()


def ladder_report(df: pd.DataFrame, model_col="score", label="y", k=10, horizon=21, step=5, cost=0.0):
    """Per-date top-k excess for the model and each benchmark; paired model-minus-benchmark CIs."""
    block = max(int(np.ceil(horizon / step)), 1)
    out = {"k": k, "series": {}, "paired": {}}
    cols = [model_col] + [c for c in LADDER if c in df]
    S = {}
    for c in cols:
        s = topk_series(df, c, label, k) - cost
        S[c] = s
        ic = stats.ic_by_date(df.dropna(subset=[c, label]), c, label)
        out["series"][c] = {"topk_excess": stats.block_bootstrap_mean(s, block), "ic": stats.block_bootstrap_mean(ic, block),
                            "icir": float(ic.mean() / ic.std(ddof=1)) if len(ic) > 2 else np.nan}
    real = [c for c in LADDER if c in S and c != "random"]
    best = max(real, key=lambda c: S[c].mean()) if real else None
    for c in real:
        diff = (S[model_col] - S[c]).dropna()
        out["paired"][c] = stats.block_bootstrap_mean(diff, block)
    out["best_benchmark"] = best
    out["beats_best"] = bool(best is not None and out["paired"][best]["lo"] > 0)
    return out, pd.DataFrame(S)
