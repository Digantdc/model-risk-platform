"""Transaction-cost model. Per-side cost in bps = commission + half-spread(liquidity bucket) + impact.

Buckets are on 20-day median dollar volume (log_dv20 in M-022 data). Defaults are deliberately
conservative for a retail IBKR account trading US equities; M-022's flat 25 bp round trip sits inside
the mid buckets. Every promotion report shows results at 1x and at the 2x stress.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

DEFAULT = {
    "commission_bps": 1.0,
    # (min dollar volume, half-spread bps)
    "spread_buckets": [(1e9, 2.0), (1e8, 5.0), (1e7, 12.0), (0.0, 30.0)],
    "impact_k": 10.0,              # bps * sqrt(participation / 1%)
    "order_usd": 20_000.0,
    "stress": 2.0,
}


def per_side_bps(dollar_volume, cfg=DEFAULT, stress: float = 1.0):
    dv = np.asarray(dollar_volume, "float64")
    hs = np.full(dv.shape, cfg["spread_buckets"][-1][1])
    for lo, bps in reversed(cfg["spread_buckets"]):
        hs = np.where(dv >= lo, bps, hs)
    part = cfg["order_usd"] / np.clip(dv, 1.0, None)
    impact = cfg["impact_k"] * np.sqrt(part / 0.01)
    return stress * (cfg["commission_bps"] + hs + impact)


def round_trip(dollar_volume, cfg=DEFAULT, stress: float = 1.0):
    """Round-trip cost as a fraction (entry + exit)."""
    return 2 * per_side_bps(dollar_volume, cfg, stress) / 1e4


def apply(df: pd.DataFrame, ret="ret", dv="dollar_volume", cfg=DEFAULT, stress: float = 1.0) -> pd.Series:
    if dv in df:
        c = round_trip(df[dv].values, cfg, stress)
    else:
        c = np.full(len(df), 0.0025 * stress)        # M-022 flat convention as fallback
    return df[ret] - c
