#!/usr/bin/env python3
"""engine_models.py — Model Risk Management platform feed (web/data/mrm_models.json).

Reads pipeline/models_registry.json → each model repo's MODEL_CARD.json (single source of
truth) + result artifacts the card points to; maintains data/model_outputs.json (IBD-style
output snapshots, one per scoring date) and recomputes forward performance of every snapshot
from data/ohlcv.parquet + benchmarks.parquet on each run. Contract: pipeline/MODELS_SCHEMA.md.
"""
import json, os, re, sys
from datetime import date, datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# the dashboard this platform feeds (engine lives in the model-risk-platform repo)
DASH = os.environ.get("DASHBOARD_ROOT", "/Users/digant/Trading View/sp500-dashboard")
DATA = os.path.join(DASH, "data"); WEB = os.path.join(DASH, "web", "data")
REG = json.load(open(os.path.join(HERE, "models_registry.json")))
TODAY = pd.Timestamp(date.today())

POLICY = {
    "materiality_levels": ["High", "Medium", "Low"], "complexity_levels": ["High", "Medium", "Low"],
    "tier_matrix": {"High|High": 1, "High|Medium": 1, "High|Low": 2, "Medium|High": 2, "Medium|Medium": 2,
                    "Medium|Low": 3, "Low|High": 3, "Low|Medium": 3, "Low|Low": 4},
    "cadence": {"1": {"retrain_months": 1, "revalidate_months": 6, "monitor": "monthly PSI + outcome loop + challenger"},
                "2": {"retrain_months": 3, "revalidate_months": 12, "monitor": "monthly PSI + outcome loop"},
                "3": {"retrain_months": 6, "revalidate_months": 24, "monitor": "quarterly outcome check"},
                "4": {"retrain_months": 12, "revalidate_months": 36, "monitor": "annual / on trigger"}},
    "definitions": {
        "materiality": "High: ≥25% of capital, automatic sizing/exits, hard-to-reverse (options/leverage), or feeds other models. Medium: 5-25% or a dedicated sleeve, human review per trade. Low: research/screening, <5%.",
        "complexity": "High: ML ensemble/deep model, point-in-time data engineering, calibration layer, ≥30 features, regime-dependent, ≥2 upstream pipelines. Medium: <30 features, single source, no calibration; tuned rule engines. Low: deterministic screens/ratios.",
        "tiers": {"1": "Highest risk — monthly retrain, 6-month independent re-validation, monthly PSI + outcome loop + champion/challenger.",
                  "2": "Quarterly retrain, 12-month re-validation, monthly PSI + outcome loop.",
                  "3": "Semi-annual retrain, 24-month re-validation, quarterly outcome check.",
                  "4": "Annual retrain, 36-month or trigger-based re-validation, light validation scope."},
        "triggers": "PSI > 0.25 any month or > 0.10 sustained 3 months; realized top-decile hit rate below validated floor for 3 matured cohorts; a High observation opened; data/universe/label/feature change; regime gate closed > 6 months. Champion/challenger decisions forced within 60-90 days.",
        "ratings": "FIT FOR PURPOSE · FIT FOR LIMITED USE / RELIABLE WITH CONDITIONS · NOT RELIABLE. Observations: High = changes how outputs are used; Medium = materially qualifies; Low = documentation/robustness."},
    "source_doc": REG.get("policy_doc", ""),
    "guidance_doc": "https://github.com/Digantdc/model-risk-platform/blob/main/docs/MRM_GUIDANCE.md",
}

def load_json(path):
    try: return json.load(open(path))
    except Exception: return None

def walk(obj, key):
    for k in key.split("."):
        if not isinstance(obj, dict) or k not in obj: return None
        obj = obj[k]
    return obj

def add_months(d, m):
    return (pd.Timestamp(d) + pd.DateOffset(months=m)).date().isoformat()

# ---------------- summary block (schema v2) ----------------
"""One row of the inventory table, straight from the card. A card that predates the
`summary` block still renders: every field below has a fallback derived from the
development narrative the card already carries, so nothing here invents a claim."""
REGION_KEYS = [                      # code, word-boundary keywords searched in the card's text
    ("US", ["us", "u\\.s\\.", "usa", "united states", "american", "nasdaq", "nyse"]),
    ("India", ["india", "indian", "nse", "bse", "nifty"]),
    ("Singapore", ["singapore", "sgx", "straits times"]),
    ("Europe", ["europe", "european", "eurozone", "euro", "stoxx"]),
    ("UK", ["uk", "united kingdom", "britain", "british", "lse", "ftse"]),
    ("Global", ["global", "world", "worldwide", "cross-market", "multi-market", "all markets"]),
]

def _sentence(text, n=1):
    """First n sentences of a narrative field, whitespace-collapsed."""
    s = " ".join(str(text or "").split())
    if not s: return ""
    parts = re.split(r"(?<=[.?!])\s+", s)
    return " ".join(parts[:n]).strip()

def _clause(text):
    """First clause — up to the first sentence end, semicolon or em-dash."""
    s = " ".join(str(text or "").split())
    if not s: return ""
    return re.split(r"(?<=[.?!])\s|;| — | – ", s)[0].strip()

def derive_region(*texts):
    blob = " ".join(str(t or "") for t in texts).lower()
    out = []
    for code, keys in REGION_KEYS:
        if any(re.search(r"(?<![\w-])" + k + r"(?![\w-])", blob) for k in keys) and code not in out:
            out.append(code)
    return out

def derive_scope(regions):
    if not regions: return ""
    if "Global" in regions: return "global"
    # Europe is a bloc, not a country: one Europe code is still multi-country
    return "multi-country" if (len(regions) > 1 or "Europe" in regions) else "single-country"

def build_summary(card, outputs):
    """`summary` (schema v2): the at-a-glance row for the model inventory. Pass-through of
    card.summary, with a fallback derived from card.development for every missing field;
    `top_picks` is always engine-written so the UI never scans the outputs table."""
    s = dict(card.get("summary") or {})
    dev = card.get("development") or {}
    if not s.get("region"):
        s["region"] = derive_region(card.get("asset_class"), card.get("category"), dev.get("purpose"))
    if isinstance(s.get("region"), str): s["region"] = [s["region"]]
    if not s.get("scope"): s["scope"] = derive_scope(s.get("region") or [])
    if not s.get("problem"): s["problem"] = _sentence(dev.get("purpose"))
    if not s.get("method"): s["method"] = _clause(dev.get("methodology"))
    if not s.get("inputs"): s["inputs"] = _clause(dev.get("data_inputs"))
    if not s.get("output"): s["output"] = _sentence(dev.get("use"))
    if not s.get("universe"): s["universe"] = ""
    if not s.get("horizon"): s["horizon"] = ""
    if not s.get("used_for"): s["used_for"] = []
    if isinstance(s.get("used_for"), str): s["used_for"] = [s["used_for"]]
    if not s.get("perf"):
        h = ((dev.get("performance") or {}).get("headline")) or []
        s["perf"] = [list(p)[:2] for p in h[:3] if isinstance(p, (list, tuple)) and len(p) >= 2]
    recs = ((outputs or {}).get("recommendations")) or []
    s["top_picks"] = [{"symbol": r.get("symbol"), "rank": r.get("rank"), "thesis": r.get("thesis", "")}
                      for r in recs[:3] if r.get("symbol")]
    s["as_of_picks"] = (outputs or {}).get("as_of")
    return s

# ---------------- price panel (loaded once, lazily) ----------------
_px = {}
def prices():
    if "wide" not in _px:
        uni = pd.read_csv(os.path.join(DATA, "universe.csv"))
        us = set(uni[uni.region == "US"].symbol)
        p = pd.read_parquet(os.path.join(DATA, "ohlcv.parquet"), columns=["symbol", "date", "close"])
        p = p[p.symbol.isin(us)]
        _px["wide"] = p.pivot(index="date", columns="symbol", values="close").sort_index()
        b = pd.read_parquet(os.path.join(DATA, "benchmarks.parquet"), columns=["symbol", "date", "close"])
        _px["spy"] = b[b.symbol == "SPY"].set_index("date").close.sort_index()
    return _px["wide"], _px["spy"]

def forward_perf(picks, start):
    """Return performance of a pick list from `start` to the latest close."""
    wide, spy = prices()
    start = pd.Timestamp(start)
    if start > wide.index.max(): return {"days": 0}
    i0 = wide.index.get_indexer([start], method="pad")[0]
    if i0 < 0: return {"days": 0}
    d0, d1 = wide.index[i0], wide.index[-1]
    syms = [s for s in picks if s in wide.columns]
    if not syms: return {"days": 0}
    r = (wide.loc[d1, syms] / wide.loc[d0, syms] - 1).dropna()
    # equal-weight eligible universe: names with a price on both dates
    both = wide.loc[[d0, d1]].dropna(axis=1)
    ew = float((both.iloc[1] / both.iloc[0] - 1).mean()) if both.shape[1] else None
    s0 = spy[spy.index <= d0]; s1 = spy[spy.index <= d1]
    spy_ret = float(s1.iloc[-1] / s0.iloc[-1] - 1) if len(s0) and len(s1) else None
    return {"days": int((d1 - d0).days), "n": int(len(r)), "mean_ret": round(float(r.mean()), 4),
            "median_ret": round(float(r.median()), 4),
            "hit50": round(float((r >= 0.5).mean()), 4), "hit100": round(float((r >= 1.0).mean()), 4),
            "hit150": round(float((r >= 1.5).mean()), 4), "pct_negative": round(float((r < 0).mean()), 4),
            "spy_ret": None if spy_ret is None else round(spy_ret, 4),
            "ew_universe_ret": None if ew is None else round(ew, 4),
            "best": [[s, round(float(v), 3)] for s, v in r.nlargest(3).items()],
            "worst": [[s, round(float(v), 3)] for s, v in r.nsmallest(3).items()]}

# ---------------- IBD-style per-pick tracking ----------------
FULL_COLS = [("symbol", "Symbol", None), ("name", "Name", None), ("sector", "Sector", None),
             ("rank", "#", None), ("score", "Score 12m", "0.000"), ("p150", "p(+150%)", "pct"),
             ("rank6", "# 6m", None), ("s50_6m_raw", "Score 6m", "0.000"), ("p50_6m", "p(+50%/6m)", "pct"),
             ("screen", "Screen", None), ("liq_ok", "≥$10M/d", None), ("dvol_m", "$Vol/d $M", "0.0"),
             ("mcap_b", "Mcap $B", "0.0"), ("r_12m", "12m ret", "pct"), ("px_ath", "vs ATH", "pct"),
             ("rvol_12m", "Vol 12m", "pct"), ("rev_g", "Rev g%", "0"), ("op_margin", "Op m%", "0")]

def bucket_now(r):
    return (">=+150%" if r >= 1.5 else "+100..150%" if r >= 1.0 else "+50..100%" if r >= 0.5 else
            "0..+50%" if r >= 0 else "-25..0%" if r >= -0.25 else "<-25%")

def track_picks(picks, start):
    """IBD-style rows: entry/now/return/MFE/MAE/hit flags for each pick since the snapshot date."""
    wide, spy = prices()
    start = pd.Timestamp(start)
    i0 = wide.index.get_indexer([start], method="pad")[0]
    if i0 < 0: return []
    d0 = wide.index[i0]; path = wide.iloc[i0:]
    s0 = spy[spy.index <= d0]; s1 = spy
    spy_ret = float(s1.iloc[-1] / s0.iloc[-1] - 1) if len(s0) else None
    rows = []
    for p in picks:
        sym = p["symbol"] if isinstance(p, dict) else p
        if sym not in path.columns: continue
        ser = path[sym].dropna()
        if ser.empty: continue
        entry = float((p.get("entry_close") if isinstance(p, dict) else None) or ser.iloc[0])
        last = float(ser.iloc[-1]); ret = last / entry - 1
        mfe = float(ser.max() / entry - 1); mae = float(ser.min() / entry - 1)
        rows.append({"symbol": sym, "entry_date": d0.date().isoformat(), "entry_close": round(entry, 4),
                     "last_date": ser.index[-1].date().isoformat(), "close": round(last, 4),
                     "ret_now": round(ret, 4), "mfe_pct": round(mfe, 4), "mae_pct": round(mae, 4),
                     "hi_since_date": ser.idxmax().date().isoformat(), "lo_since_date": ser.idxmin().date().isoformat(),
                     "days_since": int((ser.index[-1] - d0).days), "sessions_since": int(len(ser) - 1),
                     "spy_ret": None if spy_ret is None else round(spy_ret, 4),
                     "alpha_now": None if spy_ret is None else round(ret - spy_ret, 4),
                     "hit50": bool(ret >= 0.5), "hit100": bool(ret >= 1.0), "hit150": bool(ret >= 1.5),
                     "hit150_ever": bool(mfe >= 1.5), "hit50_ever": bool(mfe >= 0.5),
                     "state_now": bucket_now(ret),
                     "verdict": ("MOONSHOT ≥+150%" if mfe >= 1.5 else "hit +100%" if mfe >= 1.0 else
                                 "hit +50%" if mfe >= 0.5 else "working" if ret >= 0 else "underwater"),
                     "thesis": p.get("thesis", "") if isinstance(p, dict) else "",
                     "basket": bool(p.get("basket", False)) if isinstance(p, dict) else False,
                     "name": p.get("name") if isinstance(p, dict) else None,
                     "sector": p.get("sector") if isinstance(p, dict) else None,
                     "rank": p.get("rank") if isinstance(p, dict) else None})
    return rows

# ---------------- outputs ----------------
def build_outputs(root, cfg):
    src = os.path.join(root, cfg["source"]); rank_col = cfg["ranking_column"]
    if not os.path.exists(src):
        src = os.path.join(root, cfg.get("fallback", "")); rank_col = cfg.get("fallback_ranking_column", rank_col)
    if not os.path.exists(src): return None, []
    df = pd.read_csv(src)
    if rank_col not in df.columns: return None, []
    df = df.sort_values(rank_col, ascending=False).reset_index(drop=True)
    df["rank"] = np.arange(1, len(df) + 1)
    df["score"] = df[rank_col]
    scol = cfg.get("screen_column"); tcol = cfg.get("thesis_column")
    df["screen"] = df[scol].astype(bool) if scol in df.columns else False
    if tcol in df.columns: df["thesis"] = df[tcol].fillna("")
    else:
        df["thesis"] = df.apply(lambda r: f"{abs(r.get('px_ath', 0))*100:.0f}% below ATH, "
                                          f"{r.get('rvol_12m', 0)*100:.0f}% ann. vol", axis=1)
    if "dvol_m" not in df.columns and "log_dv" in df.columns: df["dvol_m"] = np.exp(df.log_dv) / 1e6
    if "mcap_b" not in df.columns and "mcap" in df.columns: df["mcap_b"] = pd.to_numeric(df.mcap, errors="coerce") / 1e9
    keys = [c["key"] for c in cfg["columns"]]
    def clean(v):
        if isinstance(v, (np.floating, float)) and np.isnan(v): return None
        if isinstance(v, (np.integer,)): return int(v)
        if isinstance(v, (np.floating,)): return round(float(v), 4)
        if isinstance(v, (np.bool_,)): return bool(v)
        return v
    def to_rows(frame, cols):
        return [{k: clean(r.get(k)) for k in cols} for _, r in frame.iterrows()]
    if "rank6" not in df.columns and "s50_6m_raw" in df.columns:
        df["rank6"] = df.s50_6m_raw.rank(ascending=False, method="first").astype(int)
    full_keys = [k for k, _, _ in FULL_COLS if k in df.columns]
    full_cols = [{"key": k, "label": l, "fmt": f} for k, l, f in FULL_COLS if k in df.columns]
    recs = (df[df.screen] if df.screen.any() else df.head(cfg.get("top_n", 40))).copy()
    # core basket = the validated basket size (precision@K was measured at K=20): first K screened by score
    K = int(cfg.get("basket_k", 20))
    recs["basket"] = False
    recs.iloc[:K, recs.columns.get_loc("basket")] = True
    stamp = None
    m = load_json(os.path.join(root, "results", "shortlists_v3.json")) or load_json(os.path.join(root, "results", "scores_meta_v2.json"))
    if m: stamp = m.get("score_date")
    picks = [{"symbol": r.symbol, "rank": int(r["rank"]), "score": clean(r.score), "thesis": r.thesis,
              "basket": bool(r.basket), "name": r.get("name"), "sector": r.get("sector"),
              "dvol_m": clean(r.get("dvol_m")), "mcap_b": clean(r.get("mcap_b"))}
             for _, r in recs.iterrows()]
    rec_keys = keys + ["basket"] + [k for k in ("name", "sector") if k in df.columns and k not in keys]
    # the whole scored universe stays on GitHub (owner decision 2026-09-02): the site shows picks only
    full_url = cfg.get("full_url")
    return {"as_of": stamp, "universe_scored": int(len(df)), "ranking_column": rank_col,
            "columns": cfg["columns"] + [{"key": "basket", "label": "Basket"}],
            "recommendations": to_rows(recs, rec_keys), "basket_k": K, "n_basket": int(recs.basket.sum()),
            "full_url": full_url, "full_columns": full_cols,
            "n_screened": int(df.screen.sum()), "rows": to_rows(recs, rec_keys)}, picks

# ---------------- per model ----------------
def build_model(entry):
    root = entry["path"]; card = load_json(os.path.join(root, entry.get("card", "MODEL_CARD.json")))
    if not card: return None
    m = {k: card.get(k) for k in ("id", "name", "slug", "category", "asset_class", "status", "owner",
                                    "created", "version", "versions", "materiality", "complexity",
                                    "links", "data_sources", "development", "validation")}
    m["links"] = dict(m.get("links") or {}); m["links"].setdefault("github", entry.get("github"))
    key = f"{card['materiality']['rating']}|{card['complexity']['rating']}"
    tier = POLICY["tier_matrix"].get(key, 3); cad = POLICY["cadence"][str(tier)]
    lr = card.get("cadence", {}).get("last_retrain"); lv = card.get("cadence", {}).get("last_validation")
    nr = add_months(lr, cad["retrain_months"]) if lr else None
    nv = add_months(lv, cad["revalidate_months"]) if lv else None
    m["tier"] = tier
    m["cadence"] = {"retrain_months": cad["retrain_months"], "revalidate_months": cad["revalidate_months"],
                    "monitor": cad["monitor"], "last_retrain": lr, "next_retrain": nr,
                    "last_validation": lv, "next_validation": nv,
                    "overdue_retrain": bool(nr and pd.Timestamp(nr) < TODAY),
                    "overdue_validation": bool(nv and pd.Timestamp(nv) < TODAY)}
    # features from SHAP artifact
    shap = load_json(os.path.join(root, card.get("artifacts", {}).get("shap", "")))
    if shap:
        m["development"]["features"] = {
            "n": sum(g.get("n_features", 0) for g in shap.get("grouped_importance", {}).values()),
            "blocks": [{"name": k, "share_pct": round(v["pct_of_total"], 1), "n": v.get("n_features")}
                       for k, v in sorted(shap.get("grouped_importance", {}).items(), key=lambda x: -x[1]["pct_of_total"])],
            "top": [{"feature": r["feature"], "share_pct": round(r["shap_share_pct"], 1),
                     "direction": "+" if r["direction_spearman"] > 0.15 else "−" if r["direction_spearman"] < -0.15 else "~"}
                    for r in shap.get("top20_shap", [])]}
    # observations from validation synthesis table
    syn = load_json(os.path.join(root, card.get("artifacts", {}).get("validation_synthesis", "")))
    obs = []
    if syn:
        for s in syn.get("sections", []):
            t = s.get("table")
            if t and t["cols"][:2] == ["ID", "Sev."]:
                for r in t["rows"]:
                    sev = r[1]["t"] if isinstance(r[1], dict) else r[1]
                    sev = {"Med": "Medium"}.get(sev, sev)
                    obs.append({"id": r[0], "severity": sev, "title": r[2], "remediation": r[3],
                                "status": "closed" if ("positive" in r[3].lower() or "closed" in r[3].lower() or r[3].startswith("None")) else "open"})
    m["validation"]["observations"] = obs
    if obs:
        m["validation"]["counts"] = {k: sum(o["severity"] == k for o in obs) for k in ("High", "Medium", "Low")}
        m["validation"]["open_high"] = sum(o["severity"] == "High" and o["status"] == "open" for o in obs)
    # version metrics from v3 eval if present
    ev3 = load_json(os.path.join(root, card.get("artifacts", {}).get("eval_v3", "")))
    if ev3:
        for v in m["versions"]:
            if v["v"] == "v3" and not v.get("metrics"):
                ge = ev3["gate_eval"]
                v["metrics"] = {"gate_auc": ge["auc"], "gate_ks": ge["ks"], "prec20": ge["precision_at20"],
                                "dec10_lift": ge["deciles"]["10"]["lift"], "gate_window": ev3["gate_window"],
                                "gates": ev3["gates"]["verdict"], "fit_cutoff": ev3["fit_cutoff"]}
        m["development"]["performance"]["v3_gate"] = {"window": ev3["gate_window"], "auc": ev3["gate_eval"]["auc"],
            "precision_at20": ev3["gate_eval"]["precision_at20"], "base_rate": ev3["gate_eval"]["base_rate"],
            "verdict": ev3["gates"]["verdict"], "fit_cutoff": ev3["fit_cutoff"], "train_rows": ev3["final_train_rows"],
            "calibration_plateau_share": ev3.get("today_scores_above_oof_max_share")}
    ev6 = load_json(os.path.join(root, card.get("artifacts", {}).get("eval_v3_6m", "")))
    if ev6:
        m["development"]["performance"]["v3_6m_gate"] = {"window": ev6["gate_window"], "auc": ev6["gate_eval"]["auc"],
            "precision_at20": ev6["gate_eval"]["precision_at20"], "base_rate": ev6["gate_eval"]["base_rate"],
            "verdict": ev6["gates"]["verdict"], "fit_cutoff": ev6["fit_cutoff"]}
    # monitoring series
    series = []
    for sdef in card.get("monitoring_series", []):
        d = load_json(os.path.join(root, sdef["file"]))
        pts = walk(d, sdef["key"]) if d else None
        if isinstance(pts, dict):
            pts = dict(sdef.get("extra", {}), **pts)
            series.append({"name": sdef["name"], "points": [[k, v] for k, v in sorted(pts.items())]})
    sl = load_json(os.path.join(root, card.get("artifacts", {}).get("shortlists_v3", "")))
    m["monitoring"] = {"series": series, "psi_alerts": card.get("psi_alerts", []),
                       "regime": (sl or {}).get("regime")}
    # outputs + history with forward performance
    out, picks = build_outputs(root, card["outputs"])
    m["outputs"] = out
    m["summary"] = build_summary(card, out)      # inventory row (schema v2) — card first, derived second
    hist_path = os.path.join(DATA, "model_outputs.json")
    hist = load_json(hist_path) or {}
    hm = hist.setdefault(m["id"], [])
    if out and out.get("as_of") and picks and not any(h["date"] == out["as_of"] for h in hm):
        wide, _ = prices()
        i0 = wide.index.get_indexer([pd.Timestamp(out["as_of"])], method="pad")[0]
        for p in picks:  # persist entry price at snapshot so tracking never drifts with panel edits
            if i0 >= 0 and p["symbol"] in wide.columns:
                v = wide.iloc[i0][p["symbol"]]
                p["entry_close"] = None if pd.isna(v) else round(float(v), 4)
        hm.append({"date": out["as_of"], "version": m["version"], "n": len(picks), "picks": picks})
    tracking = []
    for h in hm:
        syms = [p["symbol"] if isinstance(p, dict) else p for p in h["picks"]]
        h["forward"] = forward_perf(syms, h["date"])
        # the validated K-name core basket scored separately from the wider screen
        bsyms = [p["symbol"] for p in h["picks"] if isinstance(p, dict) and p.get("basket")]
        h["forward_basket"] = forward_perf(bsyms, h["date"]) if bsyms else None
        h["n_basket"] = len(bsyms)
        rows = track_picks(h["picks"], h["date"])
        for r in rows: r["vintage"] = h["date"]; r["version"] = h.get("version")
        tracking.extend(rows)
        def excursions(rs, fwd):
            if rs and fwd:
                fwd["median_mfe"] = round(float(np.median([r["mfe_pct"] for r in rs])), 4)
                fwd["median_mae"] = round(float(np.median([r["mae_pct"] for r in rs])), 4)
                fwd["hit150_ever"] = round(float(np.mean([r["hit150_ever"] for r in rs])), 4)
        excursions(rows, h["forward"])
        excursions([r for r in rows if r.get("basket")], h.get("forward_basket"))
        h["basket_picks"] = bsyms
    json.dump(hist, open(hist_path, "w"), indent=0)
    m["outputs_history"] = sorted([{k: v for k, v in h.items() if k != "picks"} | {"picks": [p["symbol"] if isinstance(p, dict) else p for p in h["picks"]]} for h in hm],
                                  key=lambda h: h["date"], reverse=True)
    m["tracking"] = sorted(tracking, key=lambda r: (r["vintage"], -r["ret_now"]), reverse=True)
    return m

def main():
    models = [x for x in (build_model(e) for e in REG["models"]) if x]
    # as_of = last settled session in the price panel (not the run date) so the freshness
    # badge ages this tab like every other tab
    try: as_of = prices()[0].index.max().date().isoformat()
    except Exception: as_of = TODAY.date().isoformat()
    feed = {"as_of": as_of, "run_date": TODAY.date().isoformat(), "policy": POLICY, "models": models,
            "summary": {"n_models": len(models),
                        "by_status": pd.Series([m["status"] for m in models]).value_counts().to_dict(),
                        "by_tier": pd.Series([m["tier"] for m in models]).value_counts().to_dict(),
                        "overdue": sum(m["cadence"]["overdue_retrain"] or m["cadence"]["overdue_validation"] for m in models),
                        "open_high": sum(m["validation"].get("open_high", 0) for m in models)}}
    os.makedirs(WEB, exist_ok=True)
    json.dump(feed, open(os.path.join(WEB, "mrm_models.json"), "w"), indent=0, default=str)  # models.json belongs to the Model Lab tab
    print(f"mrm_models.json: {len(models)} models; " + "; ".join(
        f"{m['id']} {m['name']} tier {m['tier']} v{m['version']} outputs={'ok' if m['outputs'] else 'none'} "
        f"hist={len(m['outputs_history'])}" for m in models))

if __name__ == "__main__":
    main()
