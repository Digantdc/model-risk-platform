"""Point-in-time guards run by the scorer before any statistic is computed."""
from __future__ import annotations
import pandas as pd


def check(df: pd.DataFrame, date="fdate", horizon=21, asof=None, avail_suffix="_avail"):
    """Returns a list of findings (empty = clean).
    - every <feature>_avail timestamp (if present) must be <= the formation date (decision at close)
    - labels must be matured: fdate + horizon sessions <= as-of date (else they're forward-filled guesses)
    - duplicate (date, symbol) rows
    - survivorship disclosure: share of symbols that stop before the panel end (0% = survivor-only panel)
    """
    out = []
    fd = pd.to_datetime(df[date])
    for c in [c for c in df.columns if c.endswith(avail_suffix)]:
        bad = int((pd.to_datetime(df[c]) > fd).sum())
        if bad:
            out.append({"sev": "High", "check": "availability", "col": c, "rows": bad})
    if "symbol" in df and df.duplicated([date, "symbol"]).any():
        out.append({"sev": "High", "check": "duplicates", "rows": int(df.duplicated([date, "symbol"]).sum())})
    cal = pd.DatetimeIndex(sorted(fd.unique()))
    lab = [c for c in ("y", "y21", "label") if c in df]
    if asof is None:
        out.append({"sev": "Info", "check": "immature_labels", "note": "skipped: pass asof (last bar date of the price panel)"})
    elif lab:
        last_mature = pd.Timestamp(asof) - pd.offsets.BDay(horizon)      # session-based, works for weekly cohorts
        n = int(((fd > last_mature) & df[lab[0]].notna()).sum())
        if n:
            out.append({"sev": "High", "check": "immature_labels", "rows": n, "after": str(last_mature.date())})
    if "symbol" in df:
        last = df.groupby("symbol")[date].max()
        share = float((pd.to_datetime(last) < cal.max() - pd.Timedelta(days=30)).mean())
        out.append({"sev": "Info" if share > 0 else "Medium", "check": "survivorship", "dead_share": round(share, 4),
                    "note": "0 = survivor-only panel: absolute returns biased up" if share == 0 else "delisted names present"})
    return out
