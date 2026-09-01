#!/usr/bin/env python3
"""engine_models.py — Model Risk Management platform feed (web/data/mrm_models.json).

Reads pipeline/models_registry.json → each model repo's MODEL_CARD.json (single source of
truth) + result artifacts the card points to; maintains data/model_outputs.json (IBD-style
output snapshots, one per scoring date) and recomputes forward performance of every snapshot
from data/ohlcv.parquet + benchmarks.parquet on each run. Contract: pipeline/MODELS_SCHEMA.md.
"""
import json, os, sys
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
    top = pd.concat([df[df.screen], df[~df.screen].head(cfg.get("top_n", 40))]).head(cfg.get("top_n", 40) + int(df.screen.sum()))
    top = top.drop_duplicates("symbol").sort_values("rank")
    rows = []
    for _, r in top.iterrows():
        row = {}
        for k in keys:
            v = r.get(k)
            if isinstance(v, (np.floating, float)) and np.isnan(v): v = None
            elif isinstance(v, (np.integer,)): v = int(v)
            elif isinstance(v, (np.floating,)): v = round(float(v), 4)
            elif isinstance(v, (np.bool_,)): v = bool(v)
            row[k] = v
        rows.append(row)
    stamp = None
    m = load_json(os.path.join(root, "results", "shortlists_v3.json")) or load_json(os.path.join(root, "results", "scores_meta_v2.json"))
    if m: stamp = m.get("score_date")
    picks = list(df[df.screen].symbol) if df.screen.any() else list(df.symbol.head(20))
    return {"as_of": stamp, "universe_scored": int(len(df)), "ranking_column": rank_col,
            "columns": cfg["columns"], "rows": rows, "n_screened": int(df.screen.sum())}, picks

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
    hist_path = os.path.join(DATA, "model_outputs.json")
    hist = load_json(hist_path) or {}
    hm = hist.setdefault(m["id"], [])
    if out and out.get("as_of") and picks and not any(h["date"] == out["as_of"] for h in hm):
        hm.append({"date": out["as_of"], "version": m["version"], "n": len(picks), "picks": picks})
    for h in hm:
        h["forward"] = forward_perf(h["picks"], h["date"])
    json.dump(hist, open(hist_path, "w"), indent=0)
    m["outputs_history"] = sorted(hm, key=lambda h: h["date"], reverse=True)
    return m

def main():
    models = [x for x in (build_model(e) for e in REG["models"]) if x]
    feed = {"as_of": TODAY.date().isoformat(), "policy": POLICY, "models": models,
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
