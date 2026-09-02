#!/usr/bin/env python3
"""engine_models.py — Model Risk Management platform feed (web/data/mrm_models.json).

Reads pipeline/models_registry.json → each model repo's MODEL_CARD.json (single source of
truth) + result artifacts the card points to; maintains data/model_outputs.json (IBD-style
output snapshots, one per scoring date) and recomputes forward performance of every snapshot
from data/ohlcv.parquet + benchmarks.parquet on each run. Contract: pipeline/MODELS_SCHEMA.md.

Schema v2 (2026-09-02). Three things changed and they all point the same way — a model should
be describable entirely by its card:
  * policy is data (pipeline/policy.json), including the monitoring triggers this engine evaluates;
  * every artifact the engine reads is card-declared. `panels` is a plain {id: path} map: the
    engine loads each declared file and embeds it verbatim at m[id], so a second model that
    ships only a MODEL_CARD.json renders its panels with no engine edit. The old hardcoded
    eval_v3 / shortlists_v3 / FULL_COLS special cases now come from the card (`derived`,
    `outputs.stamp`, `monitoring_regime`, `outputs.full_columns`);
  * failures are loud. Every load goes through validate_card + a recorded issue, so a dead path
    is a `card_issues` row, never a silent blank panel.

Usage:
    python3 pipeline/engine_models.py                      # write the real feed
    python3 pipeline/engine_models.py --test-breach /tmp/x.json
        inject a synthetic PSI 0.30 cell (in memory only) and write the feed to that scratch
        path — proves the trigger→alert path end to end without touching the live feed.
    python3 pipeline/engine_models.py --registry R.json --out OUT.json
        run against a scratch registry/output, e.g. to dry-run a new or broken card.
"""
import json, os, re, sys
from datetime import date, datetime
import numpy as np
import pandas as pd

SCHEMA_VERSION = 2
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from validate_card import validate_card      # noqa: E402  (needs HERE on the path first)
# the dashboard this platform feeds (engine lives in the model-risk-platform repo)
DASH = os.environ.get("DASHBOARD_ROOT", "/Users/digant/Trading View/sp500-dashboard")
DATA = os.path.join(DASH, "data"); WEB = os.path.join(DASH, "web", "data")
ARGS = sys.argv[1:]
def _arg(flag, default=None):
    return ARGS[ARGS.index(flag) + 1] if flag in ARGS and ARGS.index(flag) + 1 < len(ARGS) else default
REG = json.load(open(_arg("--registry", os.path.join(HERE, "models_registry.json"))))
TEST_BREACH = "--test-breach" in ARGS or os.environ.get("MRM_TEST_BREACH") == "1"
OUT_PATH = _arg("--out") or _arg("--test-breach")
SCRATCH = bool(OUT_PATH)            # a run with an explicit --out never rewrites persisted state
TODAY = pd.Timestamp(date.today())

# policy as data (item 24): the tier matrix, cadence table, definitions and triggers live in
# pipeline/policy.json so the engine and docs/MODEL_TIERING_POLICY.md cannot drift apart.
POLICY = json.load(open(os.path.join(HERE, "policy.json")))
POLICY["source_doc"] = REG.get("policy_doc", POLICY.get("source_doc", ""))
TRIGGERS = POLICY.get("triggers", [])
BANDS = POLICY.get("psi_bands", {"watch": 0.10, "breach": 0.25})

def load_json(path, issues=None, ptr=None, kind="artifact"):
    """Load a JSON artifact. When `issues` is passed a failure is recorded against the card's
    JSON pointer instead of being swallowed — the whole point of schema v2."""
    try:
        return json.load(open(path))
    except Exception as e:
        if issues is not None and ptr:
            issues.append({"path": ptr, "severity": "error",
                           "msg": f"{kind} could not be read ({type(e).__name__}: {e})"})
        return None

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

# ---------------- verdict-first summaries (schema v2, items 1 + 2) ----------------
"""Development and Validation each get one block that answers the question the screen exists
to answer — "does this work" and "what may I use it for". The card may author them; when it
does not, the engine composes them from text the card already carries. Nothing here invents a
claim: every fallback is a slice of the card's own narrative, and a card with neither a summary
nor the narrative renders an empty block rather than a wrong one."""

def _split_vs(value):
    """'17.9% vs 4.9% base' → ('17.9%', '4.9% base'). A metric without its comparison is not
    evidence, so the pair is kept structurally rather than as one string."""
    s = " ".join(str(value or "").split())
    if " vs " in s:
        a, b = s.split(" vs ", 1)
        return a.strip(), b.strip()
    return s, None

def _git_commit(root):
    try:
        import subprocess
        return subprocess.run(["git", "-C", root, "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=5).stdout.strip() or None
    except Exception:
        return None

def build_dev_summary(card, m, root):
    dev = m.get("development") or {}
    s = dict(dev.get("summary") or {})
    if not s.get("verdict"):
        s["verdict"] = _sentence(dev.get("use")) or _sentence(dev.get("purpose"))
    if not s.get("evidence"):
        ev, seen = [], set()
        pairs = list((m.get("summary") or {}).get("perf") or [])
        pairs += [list(p)[:2] for p in ((dev.get("performance") or {}).get("headline") or [])]
        for p in pairs:
            if not isinstance(p, (list, tuple)) or len(p) < 2 or p[0] in seen: continue
            v, vs = _split_vs(p[1]); seen.add(p[0])
            ev.append({"label": p[0], "value": v, "vs": vs})
            if len(ev) == 6: break
        s["evidence"] = ev
    if not s.get("caveats"):
        s["caveats"] = [_sentence(x) for x in (dev.get("limitations") or [])[:2] if x]
    b = dict(s.get("build") or {})
    vers = m.get("versions") or []
    last = next((v for v in reversed(vers) if isinstance(v, dict)), {})
    b.setdefault("version", m.get("version"))
    b.setdefault("trained_through", (last.get("metrics") or {}).get("fit_cutoff")
                 or (card.get("cadence") or {}).get("last_retrain"))
    b.setdefault("data_snapshot", (m.get("outputs") or {}).get("as_of"))
    if not b.get("commit"): b["commit"] = _git_commit(root)
    b["run_date"] = TODAY.date().isoformat()
    s["build"] = b
    return s

def _split_reliance(text):
    """The validation's one-line reliance sentence is written 'CAN rely on … CANNOT rely on …';
    split it into the two lists the use decision actually needs."""
    s = " ".join(str(text or "").split())
    can = re.search(r"\bCAN rely on\b(.*?)(?=\bCANNOT\b|$)", s, re.I)
    cannot = re.search(r"\bCANNOT rely on\b(.*)$", s, re.I)
    may = [can.group(1).strip().rstrip(".").strip()] if can and can.group(1).strip() else []
    must = []
    if cannot:
        for p in re.split(r",\s*(?:or\s+)?|;\s*", cannot.group(1).strip().rstrip(".")):
            if p.strip(): must.append(p.strip())
    return may, must

def build_val_summary(card, m):
    val = m.get("validation") or {}
    s = dict(val.get("summary") or {})
    s.setdefault("rating", val.get("rating"))
    s.setdefault("date", val.get("date"))
    s.setdefault("validator", _sentence(val.get("validator")))
    if not s.get("verdict"): s["verdict"] = _sentence(val.get("reliance"))
    if not s.get("may_use") or not s.get("must_not"):
        may, must = _split_reliance(val.get("reliance"))
        if not s.get("may_use"): s["may_use"] = may
        if not s.get("must_not"): s["must_not"] = must
    obs = val.get("observations") or []
    if not s.get("top_findings"):
        rank = {"High": 0, "Medium": 1, "Low": 2}
        top = sorted([o for o in obs if o.get("status") != "closed"],
                     key=lambda o: rank.get(o.get("severity"), 3))[:3]
        s["top_findings"] = [{"id": o.get("id"), "severity": o.get("severity"), "title": o.get("title")}
                             for o in top]
    s["open_high"] = int(val.get("open_high") or 0)
    ages = [int((TODAY - pd.Timestamp(o.get("raised") or val.get("date"))).days)
            for o in obs if o.get("severity") == "High" and o.get("status") != "closed"
            and (o.get("raised") or val.get("date"))]
    s["oldest_open_days"] = max(ages) if ages else None
    s["open_conditions"] = [c.get("id") for c in (val.get("conditions") or [])
                            if isinstance(c, dict) and "done" not in str(c.get("status", "")).lower()
                            and "closed" not in str(c.get("status", "")).lower()]
    return s

def make_verdict_strip(m):
    """One line, ≤160 chars, that the UI can print above every sub-view."""
    vs = (m.get("validation") or {}).get("summary") or {}
    bits = [vs.get("rating") or (m.get("validation") or {}).get("rating") or "unrated"]
    oh, od = vs.get("open_high") or 0, vs.get("oldest_open_days")
    bits.append(f"{oh} open High" + (f" (oldest {od}d)" if oh and od is not None else ""))
    perf = (m.get("summary") or {}).get("perf") or []
    if perf and isinstance(perf[0], (list, tuple)) and len(perf[0]) >= 2:
        bits.append(f"{perf[0][0]} {perf[0][1]}")
    nr = (m.get("cadence") or {}).get("next_retrain")
    if nr: bits.append(f"retrain due {nr}")
    s = " · ".join(str(b) for b in bits if b)
    return s if len(s) <= 160 else s[:159] + "…"

# ---------------- trigger engine (items 6 + 7) ----------------
"""Every trigger in pipeline/policy.json is evaluated on every run. A trigger that cannot be
computed yet is `not_measurable` with the reason and the date it becomes measurable — never
omitted, and never reported as `ok`, because an unevaluated trigger silently reads as a pass."""

def _psi_cells(panel, scope="cross_sectional"):
    months = panel.get("months") or []
    def month(i): return months[i] if i < len(months) else str(i)
    cells = []
    for f in panel.get("features") or []:
        if scope and f.get("kind", "cross_sectional") != scope: continue
        for i, v in enumerate(f.get("psi") or []):
            if v is not None: cells.append((f.get("name"), month(i), float(v)))
    for i, v in enumerate(panel.get("score_psi") or []):
        if v is not None: cells.append(("score", month(i), float(v)))
    return cells

def _longest_run(panel, level, scope="cross_sectional"):
    months = panel.get("months") or []
    seqs = [(f.get("name"), f.get("psi") or []) for f in (panel.get("features") or [])
            if not scope or f.get("kind", "cross_sectional") == scope]
    seqs.append(("score", panel.get("score_psi") or []))
    best = (0, None, None)
    for name, seq in seqs:
        run, start = 0, None
        for i, v in enumerate(seq):
            if v is not None and float(v) > level:
                if run == 0: start = months[i] if i < len(months) else str(i)
                run += 1
                if run > best[0]: best = (run, name, start)
            else:
                run, start = 0, None
    return best

def eval_triggers(m, panel, panel_status=None):
    """`panel_status` is the card's panels.monitoring_v2.status, so an undeclared panel and a
    declared-but-broken one give different reasons rather than the same shrug."""
    missing = ("no monitoring panel declared on the card (panels.monitoring_v2)" if not panel_status
               else f"monitoring panel declared but not loaded (status: {panel_status}) — see card_issues")
    rows = []
    for t in TRIGGERS:
        r = {"id": t["id"], "name": t.get("name"), "metric": t.get("metric"),
             "threshold": t.get("threshold"), "rule": t.get("rule"), "severity": t.get("severity", "amber"),
             "view": t.get("view", "monitoring"), "action": t.get("action"),
             "value": None, "state": "not_measurable", "since": None, "note": None}
        tid = t["id"]
        if tid in ("psi_breach", "psi_sustained"):
            if not panel:
                r["note"] = missing
            elif tid == "psi_breach":
                cells = _psi_cells(panel, t.get("scope"))
                if not cells:
                    r["note"] = "monitoring panel carries no PSI cells yet"
                else:
                    name, mon, v = max(cells, key=lambda c: c[2])
                    r["value"], r["since"] = round(v, 4), mon
                    r["state"] = ("breach" if v > t["threshold"] else
                                  "watch" if v > t.get("watch_at", BANDS["watch"]) else "ok")
                    r["note"] = f"worst of {len(cells)} feature-months: {name} @ {mon} (PSI {v:.3f})"
            else:
                run, name, since = _longest_run(panel, t.get("level", BANDS["watch"]), t.get("scope"))
                r["value"], r["since"] = run, since
                r["state"] = ("breach" if run >= t["threshold"]
                              else "watch" if run >= t.get("watch_at", 2) else "ok")
                r["note"] = (f"longest run: {name}, {run} consecutive month(s) above PSI {t.get('level', BANDS['watch'])}"
                             if name else f"no month above PSI {t.get('level', BANDS['watch'])}")
        elif tid == "outcome_floor":
            oc = (panel or {}).get("outcome") or {}
            floor = oc.get("hit_rate_floor"); r["threshold"] = floor
            need = int(t.get("consecutive", 3))
            mat = [c for c in (oc.get("matured_cohorts") or [])
                   if c.get("matured") and c.get("hit_rate") is not None]
            if not panel:
                r["note"] = missing
            elif len(mat) < need:
                nxt = oc.get("next_measurable")
                r["measurable_from"] = nxt
                r["note"] = (f"{len(mat)} of {need} matured pick cohorts available"
                             + (f"; first cohort matures {nxt}" if nxt else "; no pick vintages persisted yet"))
            else:
                last = mat[-need:]
                below = [c for c in last if c["hit_rate"] < floor]
                r["value"] = round(float(np.mean([c["hit_rate"] for c in last])), 4)
                r["since"] = last[0].get("vintage")
                r["state"] = "breach" if len(below) == need else "watch" if below else "ok"
                r["note"] = f"{len(below)} of the last {need} matured cohorts below the {floor:.1%} floor"
        elif tid == "open_high_observation":
            val = m.get("validation") or {}
            oh = val.get("open_high")
            if oh is None:
                r["note"] = "no observations parsed — the card declares no validation_synthesis artifact"
            else:
                r["value"] = int(oh); r["since"] = val.get("date")
                r["state"] = "breach" if int(oh) > int(t.get("threshold") or 0) else "ok"
                r["note"] = (f"{oh} High observation(s) open since the {r['since']} validation" if oh
                             else "no High observation open")
        elif tid in ("retrain_overdue", "validation_overdue"):
            cad = m.get("cadence") or {}
            due = cad.get("next_retrain" if tid == "retrain_overdue" else "next_validation")
            if not due:
                r["note"] = "cadence date missing on the card (cadence.last_retrain / last_validation)"
            else:
                days = int((TODAY - pd.Timestamp(due)).days)
                r["value"], r["since"] = days, due
                r["state"] = "breach" if days > 0 else "watch" if days > -30 else "ok"
                r["note"] = f"{days}d overdue" if days > 0 else f"due in {-days}d ({due})"
        rows.append(r)
    return rows

def alerts_for(m, triggers):
    out = []
    for t in triggers:
        if t.get("state") != "breach": continue
        out.append({"id": f"{m['id']}:{t['id']}", "severity": t.get("severity", "amber"),
                    "model_id": m["id"], "model": m.get("name"), "trigger_id": t["id"],
                    "view": t.get("view", "monitoring"), "since": t.get("since"),
                    "text": f"{m.get('name')}: {t.get('name')} — {t.get('note') or t.get('value')}"})
    return out

def fill_outcome(panel, m):
    """The monitoring panel states the floor and lists the vintages; only the engine holds the
    price panel, so it is the engine that says whether a matured cohort cleared the floor."""
    oc = (panel or {}).get("outcome")
    if not isinstance(oc, dict): return
    floor = oc.get("hit_rate_floor")
    hist = {h["date"]: h for h in (m.get("outputs_history") or [])}
    for c in oc.get("matured_cohorts") or []:
        if not c.get("matured"): continue
        h = hist.get(c.get("vintage"))
        fwd = (h or {}).get("forward_basket") or (h or {}).get("forward") or {}
        if fwd.get("hit150") is None: continue
        c["hit_rate"] = fwd["hit150"]; c["n"] = fwd.get("n")
        c["pass"] = None if floor is None else bool(fwd["hit150"] >= floor)
        c["basis"] = "point-to-latest-close hit rate of the persisted basket"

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
    if not (cfg or {}).get("source"): return None, []      # a model need not publish an output table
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
    # column set for the full scored universe: card-declared (outputs.full_columns), falling back
    # to the recommendation columns so a model that declares none still renders a table
    declared = cfg.get("full_columns") or cfg.get("columns")
    full_cols = [c for c in declared if c.get("key") in df.columns]
    recs = (df[df.screen] if df.screen.any() else df.head(cfg.get("top_n", 40))).copy()
    # core basket = the validated basket size (precision@K was measured at K=20): first K screened by score
    K = int(cfg.get("basket_k", 20))
    recs["basket"] = False
    recs.iloc[:K, recs.columns.get_loc("basket")] = True
    # snapshot date: card-declared stamp files, first one that carries the key
    stamp = None
    st = cfg.get("stamp") or {}
    for f in (st.get("files") or []):
        d = load_json(os.path.join(root, f))
        if d and d.get(st.get("key", "score_date")):
            stamp = d[st.get("key", "score_date")]; break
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
    m["schema_version"] = SCHEMA_VERSION
    # card_issues: the validator's findings plus every artifact this run failed to read. The UI
    # shows them as an amber chip — a dead path is never a silently blank panel.
    issues = validate_card(card, root, POLICY)
    m["card_issues"] = issues
    m["development"] = dict(m.get("development") or {})
    m["validation"] = dict(m.get("validation") or {})
    m["versions"] = list(m.get("versions") or [])
    m["links"] = dict(m.get("links") or {}); m["links"].setdefault("github", entry.get("github"))
    key = f"{(card.get('materiality') or {}).get('rating')}|{(card.get('complexity') or {}).get('rating')}"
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
    shap = (load_json(os.path.join(root, card["artifacts"]["shap"]), issues, "/artifacts/shap")
            if (card.get("artifacts") or {}).get("shap") else None)
    if shap:
        m["development"]["features"] = {
            "n": sum(g.get("n_features", 0) for g in shap.get("grouped_importance", {}).values()),
            "blocks": [{"name": k, "share_pct": round(v["pct_of_total"], 1), "n": v.get("n_features")}
                       for k, v in sorted(shap.get("grouped_importance", {}).items(), key=lambda x: -x[1]["pct_of_total"])],
            "top": [{"feature": r["feature"], "share_pct": round(r["shap_share_pct"], 1),
                     "direction": "+" if r["direction_spearman"] > 0.15 else "−" if r["direction_spearman"] < -0.15 else "~"}
                    for r in shap.get("top20_shap", [])]}
    # observations from validation synthesis table
    syn = (load_json(os.path.join(root, card["artifacts"]["validation_synthesis"]), issues,
                     "/artifacts/validation_synthesis")
           if (card.get("artifacts") or {}).get("validation_synthesis") else None)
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
    # `derived`: card-declared pulls out of result artifacts into the version list and the
    # performance block — replaces the old hardcoded eval_v3 / eval_v3_6m branches, so a second
    # model wires its own gate metrics without an engine edit. Values are dotted key paths.
    der = card.get("derived") or {}
    _cache = {}
    def _art(rel, ptr):
        if rel not in _cache:
            _cache[rel] = load_json(os.path.join(root, rel), issues, ptr, kind="derived artifact")
        return _cache[rel]
    for i, d in enumerate(der.get("versions") or []):
        src = _art(d.get("file", ""), f"/derived/versions/{i}/file")
        if not src: continue
        for v in m["versions"]:
            if v.get("v") != d.get("v"): continue
            if d.get("only_if_empty") and v.get("metrics"): continue
            v["metrics"] = {k: walk(src, p) for k, p in (d.get("map") or {}).items()}
    for i, d in enumerate(der.get("performance") or []):
        src = _art(d.get("file", ""), f"/derived/performance/{i}/file")
        if not src or not d.get("key"): continue
        m["development"].setdefault("performance", {})
        m["development"]["performance"][d["key"]] = {k: walk(src, p) for k, p in (d.get("map") or {}).items()}
    # monitoring series
    series = []
    for i, sdef in enumerate(card.get("monitoring_series", [])):
        d = load_json(os.path.join(root, sdef.get("file", "")), issues,
                      f"/monitoring_series/{i}/file", kind="monitoring series")
        pts = walk(d, sdef["key"]) if d else None
        if isinstance(pts, dict):
            pts = dict(sdef.get("extra", {}), **pts)
            series.append({"name": sdef["name"], "points": [[k, v] for k, v in sorted(pts.items())]})
    reg = card.get("monitoring_regime") or {}
    sl = (load_json(os.path.join(root, reg["file"]), issues, "/monitoring_regime/file")
          if reg.get("file") else None)
    m["monitoring"] = {"series": series, "psi_alerts": card.get("psi_alerts", []),
                       "regime": walk(sl, reg.get("key", "regime")) if sl else None}
    # card-declared panels: {id: path}. The engine loads each and embeds it verbatim at m[id];
    # `panels[id].status` tells the UI whether to render, grey out or show the load error. This
    # is the whole generic path — a second model needs a card and nothing else.
    m["panels"] = {}
    for pid, rel in (card.get("panels") or {}).items():
        p = {"status": "missing", "path": rel, "as_of": None}
        full = os.path.join(root, rel) if not os.path.isabs(rel) else rel
        if not rel or not os.path.exists(full):
            p["error"] = f"path does not exist: {rel}"
        else:
            payload = load_json(full, issues, f"/panels/{pid}", kind="panel")
            if payload is None:
                p["status"] = "error"; p["error"] = f"could not be parsed: {rel}"
            else:
                m[pid] = payload
                p["status"] = "ok"
                p["as_of"] = payload.get("as_of") if isinstance(payload, dict) else None
        m["panels"][pid] = p
    # outputs + history with forward performance
    out, picks = build_outputs(root, card.get("outputs") or {})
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
    if not SCRATCH:                     # a scratch/dry run never touches the persisted history
        json.dump(hist, open(hist_path, "w"), indent=0)
    m["outputs_history"] = sorted([{k: v for k, v in h.items() if k != "picks"} | {"picks": [p["symbol"] if isinstance(p, dict) else p for p in h["picks"]]} for h in hm],
                                  key=lambda h: h["date"], reverse=True)
    m["tracking"] = sorted(tracking, key=lambda r: (r["vintage"], -r["ret_now"]), reverse=True)
    # verdict-first blocks, then the triggers that read them
    m["development"]["summary"] = build_dev_summary(card, m, root)
    m["validation"]["summary"] = build_val_summary(card, m)
    m["verdict_strip"] = make_verdict_strip(m)
    panel = m.get("monitoring_v2") if m.get("panels", {}).get("monitoring_v2", {}).get("status") == "ok" else None
    fill_outcome(panel, m)
    if TEST_BREACH: inject_breach(panel, m)
    trig = eval_triggers(m, panel, (m.get("panels") or {}).get("monitoring_v2", {}).get("status"))
    if isinstance(panel, dict): panel["triggers"] = trig    # contracted home: monitoring_v2.triggers
    m["triggers"] = trig                                    # mirror, so a panel-less model still reports
    m["alerts"] = alerts_for(m, trig)
    m["trigger_state"] = ("breach" if any(t["state"] == "breach" for t in trig)
                          else "watch" if any(t["state"] == "watch" for t in trig) else "ok")
    m["card_issue_counts"] = {"error": sum(i["severity"] == "error" for i in issues),
                              "warn": sum(i["severity"] == "warn" for i in issues)}
    return m

def inject_breach(panel, m):
    """--test-breach: put a synthetic PSI 0.30 into one feature-month, in memory only, so the
    trigger → alert → header-chip path can be proved end to end without waiting for real drift."""
    if not isinstance(panel, dict): return
    feats = [f for f in (panel.get("features") or []) if f.get("kind", "cross_sectional") == "cross_sectional"]
    if not feats or not feats[0].get("psi"): return
    f = feats[0]; i = len(f["psi"]) - 1
    f["psi"][i] = 0.30
    f["synthetic"] = True
    panel["synthetic_breach"] = {"feature": f.get("name"), "month": (panel.get("months") or ["?"])[i],
                                 "psi": 0.30, "note": "SYNTHETIC — injected by --test-breach, in memory only"}
    print(f"  [--test-breach] injected PSI 0.30 at {m['id']} {f.get('name')} @ "
          f"{(panel.get('months') or ['?'])[i]}")

def main():
    if TEST_BREACH and not OUT_PATH:
        print("--test-breach needs a scratch output path: engine_models.py --test-breach /tmp/feed.json",
              file=sys.stderr)
        return 2
    models = [x for x in (build_model(e) for e in REG["models"]) if x]
    # as_of = last settled session in the price panel (not the run date) so the freshness
    # badge ages this tab like every other tab
    try: as_of = prices()[0].index.max().date().isoformat()
    except Exception: as_of = TODAY.date().isoformat()
    alerts = [a for m in models for a in m.get("alerts", [])]
    issues = sum(len(m.get("card_issues") or []) for m in models)
    feed = {"schema_version": SCHEMA_VERSION,
            "as_of": as_of, "run_date": TODAY.date().isoformat(), "policy": POLICY, "models": models,
            "alerts": sorted(alerts, key=lambda a: (a["severity"] != "red", a["model_id"], a["trigger_id"])),
            "summary": {"n_models": len(models),
                        "by_status": pd.Series([m["status"] for m in models]).value_counts().to_dict(),
                        "by_tier": pd.Series([m["tier"] for m in models]).value_counts().to_dict(),
                        "overdue": sum(m["cadence"]["overdue_retrain"] or m["cadence"]["overdue_validation"] for m in models),
                        "open_high": sum(m["validation"].get("open_high", 0) for m in models),
                        "alerts_by_severity": {s: sum(a["severity"] == s for a in alerts) for s in ("red", "amber")},
                        "card_issues": issues,
                        "card_errors": sum(m.get("card_issue_counts", {}).get("error", 0) for m in models)}}
    # models.json belongs to the Model Lab tab — this feed is only ever mrm_models.json
    dest = OUT_PATH or os.path.join(WEB, "mrm_models.json")
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    os.makedirs(WEB, exist_ok=True)
    json.dump(feed, open(dest, "w"), indent=0, default=str)
    print(f"{os.path.basename(dest)}: {len(models)} models; "
          f"alerts {feed['summary']['alerts_by_severity']}; card issues {issues}; " + "; ".join(
        f"{m['id']} {m['name']} tier {m['tier']} v{m['version']} outputs={'ok' if m['outputs'] else 'none'} "
        f"hist={len(m['outputs_history'])}" for m in models))

if __name__ == "__main__":
    sys.exit(main() or 0)
