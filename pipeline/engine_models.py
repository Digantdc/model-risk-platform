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

Schema v3 (2026-09-03) — the inventory houses TOOLS beside MODELS (state: MODEL_HUB_STATE.md):
  * `classification` (model|tool + subtype, the T1-T3 test, owner override) and `frequency`
    (scoring / retrain / revalidation / monitoring) pass through from the card and are derived
    when absent — the test lives in policy.json `classification_test`, the cadence in the tier;
  * `outputs_status` is "ok" | "empty": an entry that publishes no ranked list says so in
    `outputs_note` instead of the UI inventing one. `outputs.source` may be a CSV or an
    exporter-written outputs.json (see MODELS_SCHEMA.md, schema v3);
  * registry `include[]` globs auto-discover dashboard-native cards; explicit entries win on id.

Feed size (2026-09-25, MODELS_SCHEMA.md v3.2). The feed crossed Cloudflare Pages' 25 MiB per-file cap
(25.9 MiB, written one value per line) and the public deploy failed. 82% of it was per-pick `tracking`,
which no view renders (the UI went results-only on 2026-09-02). M-021 tracks its whole ~2,250-name
screen, so tracking grew ~1.6 MiB with every scoring date. Now:
  * `tracking` leaves the feed. Each model's rows go to <cockpit>/data/model_tracking/<id>.json, one
    file per model, same row shape, next to the snapshot history they are derived from. They stay
    pipeline-side and are never published. The model entry keeps `tracking_file` and `tracking_rows`;
  * `outputs.rows` is no longer written. It was a byte-identical copy of `outputs.recommendations`,
    and every reader prefers recommendations;
  * the feed is written compact and atomically (temp file + rename), with a warning above 20 MiB.

Tracking cost (2026-09-25, MODELS_SCHEMA.md v3.3). Moving the rows out of the feed left their cost in the
engine. The cost scaled with M-021's screen, so runtime, memory and disk all grew with every scoring date. Now:
  * each vintage is tracked with one slice of the price panel instead of a pandas loop per symbol, and
    the Results-by-vintage excursion stats are read from those arrays. Row dicts are built only for the
    rows that are persisted. All values use the same float operations as before, so the feed is unchanged;
  * a vintage with more than TRACK_SCREEN_PICKS picks is a screen, not a pick list. It persists only its
    core-basket rows, except the model's latest vintage, which keeps every row. Everything is still
    tracked, and `tracking_rows` still counts every tracked row;
  * data/model_outputs.json is read once per run and written once, atomically. Before this, build_model
    re-read and rewrote the whole file for every registry entry (33 × 12 MB per run).

History safety (2026-09-25). data/model_outputs.json is the only copy of past vintages, and they cannot be
regenerated. `load_json(...) or {}` used to read a truncated file as an empty history, and the next write
then kept only the current vintage. Now a history that exists but does not parse, or that is missing while
its .bak exists, stops the run before anything is written (exit 3). Each live run keeps the file it loaded as
model_outputs.json.bak, and no save may drop a loaded vintage or change any of its pick records.

Usage:
    python3 pipeline/engine_models.py                      # write the real feed
    python3 pipeline/engine_models.py --test-breach /tmp/x.json
        inject a synthetic PSI 0.30 cell (in memory only) and write the feed to that scratch
        path — proves the trigger→alert path end to end without touching the live feed.
    python3 pipeline/engine_models.py --registry R.json --out OUT.json
        run against a scratch registry/output, e.g. to dry-run a new or broken card.

Paths: registry paths are relative to the projects root (the folder the repos are cloned beside).
    MRM_PROJECTS_ROOT   that folder (default: the registry's `root`, ".." = the parent of this repo)
    DASHBOARD_ROOT      the cockpit folder the feed is written into (default: <projects root>/<registry `dashboard`>)
"""
import glob, hashlib, json, os, re, shutil, sys
from datetime import date, datetime
import numpy as np
import pandas as pd

SCHEMA_VERSION = 3      # v3 (2026-09-03): classification / frequency / outputs_status / registry include
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from validate_card import validate_card, status_kind      # noqa: E402  (needs HERE on the path first)
ARGS = sys.argv[1:]

def _nan_safe(o):
    """NaN/Infinity are not JSON: a single one in an embedded panel blanks the whole Model Hub tab (2026-09-09 incident)."""
    import math
    if isinstance(o, float): return None if (math.isnan(o) or math.isinf(o)) else o
    if isinstance(o, dict): return {k: _nan_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [_nan_safe(v) for v in o]
    return o

def _arg(flag, default=None):
    return ARGS[ARGS.index(flag) + 1] if flag in ARGS and ARGS.index(flag) + 1 < len(ARGS) else default
REG = json.load(open(_arg("--registry", os.path.join(HERE, "models_registry.json"))))
# Registry paths (`models[].path`, `include[]`, `dashboard`) are relative to the PROJECTS ROOT: the
# folder the model repos are cloned beside. $MRM_PROJECTS_ROOT wins; else the registry's `root`,
# resolved against this repo's root (default ".." = the folder model-risk-platform sits in). Absolute
# paths pass through unchanged, and a scratch --registry copy resolves exactly like the real one.
PROJECTS_ROOT = os.path.abspath(os.path.expanduser(
    os.environ.get("MRM_PROJECTS_ROOT") or os.path.join(os.path.dirname(HERE), REG.get("root") or "..")))
def project_path(p):
    return os.path.normpath(os.path.join(PROJECTS_ROOT, os.path.expanduser(str(p))))
# the dashboard this platform feeds (engine lives in the model-risk-platform repo); $DASHBOARD_ROOT wins
DASH = os.environ.get("DASHBOARD_ROOT") or project_path(REG.get("dashboard") or "sp500-dashboard")
DATA = os.path.join(DASH, "data"); WEB = os.path.join(DASH, "web", "data")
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

def _wordcap(text, cap, ellipsis=True):
    """Truncate to `cap` chars at a word boundary. `ellipsis` appends '…' when truncated
    (used for inputs_short/output_short); method_name wants a clean short name, no ellipsis."""
    s = " ".join(str(text or "").split())
    if len(s) <= cap:
        return s
    cut = s[:cap]
    if " " in cut:
        cut = cut[:cut.rfind(" ")]
    cut = cut.rstrip(" ,;:—–-")
    return (cut + "…") if ellipsis else cut

def _method_name_fallback(method_text, cap=32):
    """schema v3.1 §E: cut `summary.method` at the first ',' / ' — ' / '(' then word-cap to 32."""
    s = " ".join(str(method_text or "").split())
    if not s: return ""
    idx = len(s)
    for delim in (",", " — ", "("):
        i = s.find(delim)
        if i != -1 and i < idx: idx = i
    return _wordcap(s[:idx].strip(), cap, ellipsis=False)

def _rating_head(rating):
    """The leading clause of `validation.rating`, upper-cased — everything before the first
    ' — ' / ' · ' / '(' qualifier. A card that carves an exception out *after* its verdict
    ('FIT FOR LIMITED USE — … NOT VALIDATED on NSE') is rated on the verdict; a card that leads
    with the failure ('NOT VALIDATED (structure, direction, strikes) — FIT FOR LIMITED USE
    (vol-regime legs only)') is rated on the failure. Mirrors mrmRatingShort() in web/app.js."""
    s = " ".join(str(rating or "").split())
    return re.split(r"\s+[\u2014\u2013\u00b7]\s+|\s*\(", s)[0].strip().upper()

def _rating_short(validation):
    """schema v3.1 §D: validation.rating -> FIT | LIMITED | NOT VALIDATED | NOT RELIABLE | n/a
    (tools / no rating / wording the vocabulary cannot place). Matched on the *head* of the rating
    so a two-sided rating resolves to the clause the card leads with, and unplaceable wording falls
    back to n/a — never a chip truncated mid-word. `rating_note` carries the full rating text when
    it says more than the short badge."""
    val = validation or {}
    rating = val.get("rating")
    # no rating (tools) or an explicitly n/a validation -> head is "" and falls through to n/a
    head = "" if str(val.get("status") or "").lower() == "n/a" else _rating_head(rating)
    if "NOT RELIABLE" in head or "UNRELIABLE" in head:
        short = "NOT RELIABLE"
    elif "NOT VALIDATED" in head or "NOT FIT" in head:
        short = "NOT VALIDATED"
    elif "LIMITED" in head or "CONDITION" in head:
        short = "LIMITED"
    elif head.startswith(("FIT", "RELIABLE", "APPROVED")):
        short = "FIT"
    else:
        short = "n/a"
    note = rating if rating and len(str(rating)) > len(short) else None
    return short, note

def _rating_class(validation):
    """Model Hub v5 rating class (Phase B E3): n/a | NOT FIT | NOT RELIABLE | NOT VALIDATED |
    LIMITED | FIT | UNRECOGNISED. Unlike `rating_short` (kept for back-compat), NOT FIT is its own
    class (validated, then failed) and LIMITED / WITH CONDITIONS anywhere in the rating wins over a
    FIT head. Head = the text before the first ' — ', ' – ' or '('. Same rule as rating_class() in
    the cockpit's pipeline/build_mrm_hub.py, which reads this field once it is present."""
    val = validation or {}
    rating = " ".join(str(val.get("rating") or "").split())
    if str(val.get("status") or "").strip().lower() == "n/a" or not rating:
        return "n/a"
    full = rating.upper()
    head = re.split(r" \u2014 | \u2013 |\(", full, maxsplit=1)[0].strip()
    if head.startswith("NOT FIT"): return "NOT FIT"
    if "NOT RELIABLE" in head or "UNRELIABLE" in head: return "NOT RELIABLE"
    if "NOT VALIDATED" in head: return "NOT VALIDATED"
    if "LIMITED" in full or "WITH CONDITIONS" in full: return "LIMITED"
    if head.startswith("FIT") or "RELIABLE" in head: return "FIT"
    return "UNRECOGNISED"

_CLOSED_RX = re.compile(r"^\s*(closed|done|resolved|mitigated)\b", re.I)

def _status_class(status):
    """An observation's free-text status -> 'closed' (it leads with closed / done / resolved /
    mitigated), 'open' (any other recorded status) or None (no status recorded). Cards write
    'closed — gates recoded …' or 'open — disclosed …', so only the leading word classifies."""
    s = str(status or "").strip()
    if not s: return None
    return "closed" if _CLOSED_RX.match(s) else "open"

def _sev_word(sev):
    """'High' | 'Medium' | 'Low' from any spelling ('high', 'Med', 'H'), else None."""
    return {"h": "High", "m": "Medium", "l": "Low"}.get(str(sev or "").strip()[:1].lower())

def _last_validation(card_date, report_date):
    """Phase B E4: (last validation, source). The later of the card's cadence.last_validation and
    its validation.date. Source is 'validation.date', 'cadence' or 'both' (they agree). Only ISO
    dates compete. A card with neither keeps whatever its cadence says."""
    a, b = (str(x)[:10] if re.match(r"\d{4}-\d{2}-\d{2}", str(x or "")) else None
            for x in (card_date, report_date))
    if a and b: return max(a, b), ("both" if a == b else "validation.date" if b > a else "cadence")
    if b: return b, "validation.date"
    if a: return a, "cadence"
    return card_date or None, ("cadence" if card_date else None)

def _status_note(status_text, kind):
    """The card's free-text `status` minus the `status_kind` word, when the former says more —
    e.g. 'retired to heuristic' (retired) -> 'to heuristic'; 'production (private)' -> 'private'."""
    s = " ".join(str(status_text or "").split())
    if not s or not kind or len(s) <= len(kind):
        return None
    out = re.sub(re.escape(kind), "", s, flags=re.I).strip(" -–—:;,·")
    if out.startswith("(") and out.endswith(")"):
        out = out[1:-1].strip()
    return out or None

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
    # schema v3.1 (§E): compact inventory-row fields, card-authored first, engine fallback second
    if not s.get("method_name"): s["method_name"] = _method_name_fallback(s.get("method"))
    if not s.get("inputs_short"): s["inputs_short"] = _wordcap(s.get("inputs"), 48)
    if not s.get("output_short"): s["output_short"] = _wordcap(s.get("output"), 48)
    if not s.get("universe"): s["universe"] = ""
    if not s.get("horizon"): s["horizon"] = ""
    if not s.get("used_for"): s["used_for"] = []
    if isinstance(s.get("used_for"), str): s["used_for"] = [s["used_for"]]
    if not s.get("perf"):
        h = ((dev.get("performance") or {}).get("headline")) or []
        s["perf"] = [list(p)[:2] for p in h[:3] if isinstance(p, (list, tuple)) and len(p) >= 2]
    # schema v3.1 (§D): governance chip vocabulary — always engine-derived, never authored
    s["rating_short"], s["rating_note"] = _rating_short(card.get("validation"))
    s["rating_class"] = _rating_class(card.get("validation"))    # Model Hub v5 (Phase B E3)
    s["status_note"] = _status_note(card.get("status"), status_kind(card.get("status")))
    recs = ((outputs or {}).get("recommendations")) or []
    s["top_picks"] = [{"symbol": r.get("symbol"), "rank": r.get("rank"), "thesis": r.get("thesis", "")}
                      for r in recs[:3] if r.get("symbol")]
    s["as_of_picks"] = (outputs or {}).get("as_of")
    s["surface"] = s.get("surface") if isinstance(s.get("surface"), dict) else {}   # v3.1: {tab, face} = where it runs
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
        top = sorted([o for o in obs if o.get("status_class") != "closed"],
                     key=lambda o: rank.get(o.get("severity"), 3))[:3]
        s["top_findings"] = [{"id": o.get("id"), "severity": o.get("severity"), "title": o.get("title")}
                             for o in top]
    # Phase B E2: null = finding status not recorded. It used to be 0 on every such card, which the
    # UI printed as a green "0 open High".
    s["open_high"] = None if val.get("open_high") is None else int(val["open_high"])
    ages = [int((TODAY - pd.Timestamp(o.get("raised") or val.get("date"))).days)
            for o in obs if o.get("severity") == "High" and o.get("status_class") != "closed"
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
    oh, od = vs.get("open_high"), vs.get("oldest_open_days")
    bits.append("open High not recorded" if oh is None else
                f"{oh} open High" + (f" (oldest {od}d)" if oh and od is not None else ""))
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

# ---------------- snapshot history (read once, written once) ----------------
"""data/model_outputs.json holds every vintage's pick list and entry closes, and nothing else has a
copy of them. Each model touches only its own key. Until 2026-09-25 build_model re-read and rewrote
the whole file for every registry entry: 33 reads and 33 non-atomic writes of 12 MB per live run,
growing ~1 MB with each M-021 vintage.

Past vintages cannot be regenerated, so the file is never replaced by an empty or partial copy
(2026-09-25). The old `load_json(path) or {}` read a truncated file as an empty history, and the next
save kept only the current vintage. Now:
  * a file that exists but does not parse, or is not an object keyed by model id, raises HistoryError
    before anything is written. Scratch runs raise too, and main() exits 3;
  * a missing file starts an empty history only when no .bak sits beside it. A missing file with a .bak
    means the history was lost, so the run stops;
  * the first save of a live run copies the file as loaded to model_outputs.json.bak: one rolling local
    copy, the previous run's history;
  * every save checks that each loaded vintage is still present with its pick records unchanged, and
    refuses to write if one is not. The check is a per-vintage fingerprint of the whole pick list, so a
    pick that lost a field (thesis, entry_close) is caught, not only a lost pick."""
HIST_PATH = os.path.join(DATA, "model_outputs.json")
HIST_BAK = HIST_PATH + ".bak"

class HistoryError(RuntimeError):
    """The snapshot history cannot be trusted, so this run writes nothing more."""

def _vintages(h):
    """{model id: {vintage date: (pick count, md5 of its pick records)}}: what every later save must still
    contain, unchanged. The engine never edits a stored vintage's picks, so any difference is a defect."""
    return {mid: {r.get("date"): (len(r.get("picks") or []),
                                  hashlib.md5(json.dumps(r.get("picks"), sort_keys=True, default=str).encode()).hexdigest())
                  for r in rows if isinstance(r, dict)}
            for mid, rows in h.items() if isinstance(rows, list)}

_hist = {}
def history():
    if "h" not in _hist:
        if not os.path.exists(HIST_PATH):
            if os.path.exists(HIST_BAK):
                raise HistoryError(f"{HIST_PATH} is missing but its .bak exists: restore it (cp {HIST_BAK} "
                                   f"{HIST_PATH}), or delete the .bak to start an empty history on purpose")
            print("  [history] no model_outputs.json and no .bak: starting an empty snapshot history")
            h = {}
        else:
            try:
                with open(HIST_PATH) as f: h = json.load(f)
            except Exception as e:
                raise HistoryError(f"{HIST_PATH} exists but cannot be parsed ({type(e).__name__}: {e}). It is left "
                                   "untouched: restore model_outputs.json.bak or the latest release copy, then rerun") from e
            if not isinstance(h, dict):
                raise HistoryError(f"{HIST_PATH} holds a JSON {type(h).__name__}, not an object keyed by model id. "
                                   "It is left untouched")
        _hist["h"], _hist["loaded"] = h, _vintages(h)
    return _hist["h"]

def save_history():
    """Atomic, in the file's existing layout (indent=0). Called by build_model when it appends a vintage
    (the vintage reaches disk at once) and once by main(). A scratch/dry run runs the same check, so it
    fails where the live run would, but never writes."""
    if "h" not in _hist: return
    now = _vintages(_hist["h"])
    lost = [f"{mid} {d} ({fp[0]} picks)" for mid, vs in _hist["loaded"].items() for d, fp in vs.items()
            if now.get(mid, {}).get(d) != fp]
    if lost:
        raise HistoryError(f"refusing to write {HIST_PATH}: {len(lost)} loaded vintage(s) missing or changed "
                           f"({', '.join(lost[:5])}{', …' if len(lost) > 5 else ''})")
    if SCRATCH: return
    if not _hist.get("bak_done"):
        _hist["bak_done"] = True
        if os.path.exists(HIST_PATH):        # copy, never move: the history file exists at every instant
            shutil.copy2(HIST_PATH, HIST_BAK + ".tmp"); os.replace(HIST_BAK + ".tmp", HIST_BAK)
    write_json_atomic(HIST_PATH, _hist["h"], indent=0)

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

TRACK_SCREEN_PICKS = 500   # a vintage with more picks than this is a screen, not a pick list (v3.3)

def track_picks(picks, start):
    """Tracking arrays for one snapshot: one slot per pick with a close since the snapshot date, in
    pick order; None when the snapshot predates the price panel. One slice of the panel (sessions
    since the snapshot × picks) replaces the old per-symbol pandas loop. Every value comes from the
    same float operation the loop used: the first date of the high/low (as idxmax/idxmin), and entry =
    the persisted entry_close or, failing that, the first close."""
    wide, spy = prices()
    start = pd.Timestamp(start)
    i0 = wide.index.get_indexer([start], method="pad")[0]
    if i0 < 0: return None
    d0 = wide.index[i0]
    s0 = spy[spy.index <= d0]; s1 = spy
    spy_ret = float(s1.iloc[-1] / s0.iloc[-1] - 1) if len(s0) else None
    col = wide.columns.get_indexer([p["symbol"] if isinstance(p, dict) else p for p in picks])
    slot = np.flatnonzero(col >= 0)                      # picks the panel prices
    A = wide.to_numpy()[i0:, col[slot]]                  # sessions since d0 × those picks
    ok = ~np.isnan(A)
    has = ok.any(axis=0)                                 # at least one close since d0
    slot, A, ok = slot[has], A[:, has], ok[:, has]
    j = np.arange(A.shape[1])
    last = A.shape[0] - 1 - ok[::-1].argmax(axis=0)      # last close since d0
    hi = np.nanargmax(A, axis=0); lo = np.nanargmin(A, axis=0)
    first_px = A[ok.argmax(axis=0), j].tolist()          # the first close, when no entry_close was persisted
    ec = [picks[k].get("entry_close") if isinstance(picks[k], dict) else None for k in slot]
    entry = np.array([float(e or f) for e, f in zip(ec, first_px)], dtype=float)
    last_px = A[last, j]
    return {"picks": picks, "slot": slot, "d0": d0, "dates": wide.index[i0:], "spy_ret": spy_ret,
            "entry": entry, "last_px": last_px, "last": last, "hi": hi, "lo": lo, "n_obs": ok.sum(axis=0),
            "ret": last_px / entry - 1, "mfe": A[hi, j] / entry - 1, "mae": A[lo, j] / entry - 1,
            "basket": np.array([bool(picks[k].get("basket", False)) if isinstance(picks[k], dict) else False
                                for k in slot], dtype=bool)}

def excursions(t, sel, fwd):
    """Add median_mfe / median_mae / hit150_ever to a forward block, taken over the tracked slots
    in `sel`. The medians are taken over the 4-dp values a tracking row carries, as they always were."""
    if t is None or not fwd: return
    mfe, mae = t["mfe"][sel], t["mae"][sel]
    if not len(mfe): return
    fwd["median_mfe"] = round(float(np.median([round(x, 4) for x in mfe.tolist()])), 4)
    fwd["median_mae"] = round(float(np.median([round(x, 4) for x in mae.tolist()])), 4)
    fwd["hit150_ever"] = round(float(np.mean(mfe >= 1.5)), 4)

def tracking_rows(t, keep=None):
    """IBD-style rows (entry/now/return/MFE/MAE/hit flags since the snapshot date) for the tracked
    slots where `keep` is True, or for every slot when keep is None."""
    if t is None: return []
    d0, dates, spy_ret = t["d0"], t["dates"], t["spy_ret"]
    rows = []
    for s in (range(len(t["slot"])) if keep is None else np.flatnonzero(keep)):
        p = t["picks"][t["slot"][s]]
        sym = p["symbol"] if isinstance(p, dict) else p
        entry, last, ret = float(t["entry"][s]), float(t["last_px"][s]), float(t["ret"][s])
        mfe, mae, li = float(t["mfe"][s]), float(t["mae"][s]), int(t["last"][s])
        rows.append({"symbol": sym, "entry_date": d0.date().isoformat(), "entry_close": round(entry, 4),
                     "last_date": dates[li].date().isoformat(), "close": round(last, 4),
                     "ret_now": round(ret, 4), "mfe_pct": round(mfe, 4), "mae_pct": round(mae, 4),
                     "hi_since_date": dates[t["hi"][s]].date().isoformat(),
                     "lo_since_date": dates[t["lo"][s]].date().isoformat(),
                     "days_since": int((dates[li] - d0).days), "sessions_since": int(t["n_obs"][s] - 1),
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
def _read_table(src):
    """outputs.source is a CSV, or (schema v3) an exporter-written outputs.json: either a list of
    row objects or {"as_of": "YYYY-MM-DD", "rows": [...]} — the dict form's other keys are meta."""
    if src.lower().endswith(".json"):
        d = json.load(open(src))
        rows = d.get("rows") if isinstance(d, dict) else d
        return pd.DataFrame(rows or []), (d if isinstance(d, dict) else {})
    return pd.read_csv(src), {}

def build_outputs(root, cfg):
    """Returns (outputs, picks, note). `note` is the reason outputs is None — it becomes the
    entry's `outputs_status: "empty"` explanation (schema v3), never a silent blank."""
    if not (cfg or {}).get("source"): return None, [], "card declares no outputs source"
    src = os.path.join(root, cfg["source"]); rank_col = cfg.get("ranking_column")
    if not os.path.exists(src):
        src = os.path.join(root, cfg.get("fallback", "")); rank_col = cfg.get("fallback_ranking_column", rank_col)
    if not os.path.exists(src): return None, [], f"outputs source not found: {cfg['source']}"
    try: df, meta = _read_table(src)
    except Exception as e: return None, [], f"outputs source could not be read ({os.path.basename(src)}): {e}"
    if df.empty: return None, [], f"outputs source has no rows: {os.path.basename(src)}"
    if not rank_col: return None, [], "outputs.ranking_column is not declared on the card"
    if rank_col not in df.columns: return None, [], f"ranking_column {rank_col!r} is not a column of {os.path.basename(src)}"
    if "symbol" not in df.columns: return None, [], f"outputs source has no `symbol` column: {os.path.basename(src)}"
    df = df[pd.to_numeric(df[rank_col], errors="coerce").notna()].copy()
    df[rank_col] = pd.to_numeric(df[rank_col])
    if df.empty: return None, [], f"ranking_column {rank_col!r} has no numeric values"
    df = df.sort_values(rank_col, ascending=False).reset_index(drop=True)
    df["rank"] = np.arange(1, len(df) + 1)
    df["score"] = df[rank_col]
    scol = cfg.get("screen_column"); tcol = cfg.get("thesis_column")
    df["screen"] = df[scol].astype(bool) if scol in df.columns else False
    if tcol in df.columns: df["thesis"] = df[tcol].fillna("").astype(str)
    elif "px_ath" in df.columns and "rvol_12m" in df.columns:     # moonshot-style columns only
        df["thesis"] = df.apply(lambda r: f"{abs(r.get('px_ath', 0) or 0)*100:.0f}% below ATH, "
                                          f"{(r.get('rvol_12m', 0) or 0)*100:.0f}% ann. vol", axis=1)
    else: df["thesis"] = ""                                        # never invented
    if "dvol_m" not in df.columns and "log_dv" in df.columns: df["dvol_m"] = np.exp(df.log_dv) / 1e6
    if "mcap_b" not in df.columns and "mcap" in df.columns: df["mcap_b"] = pd.to_numeric(df.mcap, errors="coerce") / 1e9
    cols_cfg = [c for c in (cfg.get("columns") or DEFAULT_OUT_COLS) if isinstance(c, dict) and c.get("key")]
    keys = [c["key"] for c in cols_cfg]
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
    declared = cfg.get("full_columns") or cols_cfg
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
    if not stamp: stamp = meta.get("as_of") or (str(df["as_of"].dropna().max())[:10] if "as_of" in df.columns and df["as_of"].notna().any() else None)
    picks = [{"symbol": r.symbol, "rank": int(r["rank"]), "score": clean(r.score), "thesis": r.thesis,
              "basket": bool(r.basket), "name": r.get("name"), "sector": r.get("sector"),
              "dvol_m": clean(r.get("dvol_m")), "mcap_b": clean(r.get("mcap_b"))}
             for _, r in recs.iterrows()]
    rec_keys = keys + ["basket"] + [k for k in ("name", "sector") if k in df.columns and k not in keys]
    # the whole scored universe stays on GitHub (owner decision 2026-09-02): the site shows picks only
    full_url = cfg.get("full_url")
    # no `rows` alias (2026-09-25): it was a byte-identical second copy of recommendations
    # (1.1 MiB for M-021 alone) and every reader takes recommendations first
    return {"as_of": stamp, "universe_scored": int(len(df)), "ranking_column": rank_col,
            "columns": cols_cfg + [{"key": "basket", "label": "Basket"}],
            "recommendations": to_rows(recs, rec_keys), "basket_k": K, "n_basket": int(recs.basket.sum()),
            "full_url": full_url, "full_columns": full_cols,
            "n_screened": int(df.screen.sum())}, picks, None

# ---------------- schema v3: classification + frequency ----------------
"""Model vs tool. The test (policy.json `classification_test`, MODEL_TIERING_POLICY.md §0) is
three questions in order — T1 estimates an unknown, T2 applies theory/fitted parameters that
could be wrong, T3 changes a decision; the first "no" makes the entry a tool. The card may state
the class outright; when it does not, the engine derives it from the tests, and when it states
neither, from the id prefix (M-/T-). An owner `override` always wins and is recorded as such."""
CLASS_TESTS = ("estimates_unknown", "theory_assumptions", "decision_use")
SUBTYPE_LABEL = {"ml": "ML/Stat", "structural": "Structural", "rule": "Rule",
                 "calculator": "Calculator", "data": "Data", "report": "Report"}
MODEL_SUBTYPES = ("ml", "structural", "rule"); TOOL_SUBTYPES = ("calculator", "data", "report")
RETRAIN_BY_MONTHS = {1: "monthly", 3: "quarterly", 6: "semi-annual", 12: "annual"}
RETRAIN_ABBR = {"monthly": "M", "quarterly": "Q", "semi-annual": "6m", "annual": "A"}
DEFAULT_OUT_COLS = [{"key": "symbol", "label": "Symbol"}, {"key": "rank", "label": "#"},
                    {"key": "score", "label": "Score"}]

def build_classification(card):
    c = dict(card.get("classification") or {})
    derived = []
    tests = dict(c.get("tests") or {})
    for k in ("complex",) + CLASS_TESTS + ("fitted_to_data",): tests.setdefault(k, None)
    known = [tests.get(k) for k in CLASS_TESTS]
    test_class = None if any(v is None for v in known) else ("model" if all(bool(v) for v in known) else "tool")
    if tests.get("complex") is False: test_class = "tool"       # T0 (SR 26-2): not complex ⇒ not a model
    declared = c.get("class") if c.get("class") in ("model", "tool") else None
    cid = str(card.get("id") or "")
    base = declared or test_class or ("tool" if cid.startswith("T-") else "model")
    if not declared: derived.append("class")
    ov = c.get("override") if isinstance(c.get("override"), dict) else None
    applied = bool(ov and ov.get("class") in ("model", "tool"))
    eff = ov["class"] if applied else base
    sub = c.get("subtype")
    if sub not in SUBTYPE_LABEL:
        # silent card: a model whose own methodology names a fitted method is ML/Stat, else structural
        blob = " ".join(str(x or "") for x in ((card.get("development") or {}).get("methodology"),
                                               (card.get("summary") or {}).get("method"))).lower()
        ml = bool(re.search(r"random ?forest|gradient.?boost|xgboost|lightgbm|catboost|classifier|neural|"
                            r"machine.?learning|logistic|regression|ensemble|bayes", blob))
        sub = ("ml" if ml else "structural") if eff == "model" else "calculator"; derived.append("subtype")
    c.update({"class": eff, "subtype": sub, "tests": tests, "rationale": c.get("rationale") or "",
              "feeds": list(c.get("feeds") or []), "review_as_model": bool(c.get("review_as_model")),
              "override": ov, "declared_class": declared, "test_class": test_class,
              "effective_class": eff, "override_applied": applied, "derived": derived})
    return c

def build_frequency(card, cls, cad):
    """Pass-through of card.frequency; retrain / revalidation / monitoring derived from the tier
    cadence when absent. `scoring` is never invented — an empty string means the card is silent."""
    f = dict(card.get("frequency") or {})
    derived = []
    fitted = bool((cls.get("tests") or {}).get("fitted_to_data"))
    if not f.get("retrain"):
        if cls["class"] == "tool" and not fitted: f["retrain"] = "n/a (no fitted parameters)"
        else: f["retrain"] = RETRAIN_BY_MONTHS.get(cad["retrain_months"], f"every {cad['retrain_months']}m")
        derived.append("retrain")
    if not f.get("revalidation"): f["revalidation"] = f"{cad['revalidate_months']}m"; derived.append("revalidation")
    if not f.get("monitoring"): f["monitoring"] = cad["monitor"]; derived.append("monitoring")
    for k in ("scoring", "scoring_note", "data_refresh"):
        if not f.get(k): f[k] = ""
    f["derived"] = derived
    return f

def freq_label(f):
    """Compact inventory string: "Daily · retrain Q", "Nightly · no retrain", "retrain M" (scoring unknown)."""
    sc = str(f.get("scoring") or "").strip()
    sc_lbl = ("No scoring" if sc.lower() == "n/a" else sc[:1].upper() + sc[1:]) if sc else ""
    rt = str(f.get("retrain") or "").strip().lower()
    rt_lbl = "no retrain" if (not rt or rt.startswith("n/a")) else f"retrain {RETRAIN_ABBR.get(rt, rt)}"
    return " · ".join(p for p in (sc_lbl, rt_lbl) if p)

def class_label(c):
    return f"{str(c.get('class') or '').capitalize()} · {SUBTYPE_LABEL.get(c.get('subtype'), str(c.get('subtype') or '').capitalize())}"

def registry_entries(reg):
    """Explicit `models[]` entries plus every card matched by `include[]` globs (schema v3
    auto-discovery: path = the card's directory, card = its basename, github = links.github).
    An explicit entry wins on a duplicate id. Discovered cards are logged, never silent."""
    entries = [dict(e, path=project_path(e["path"])) if e.get("path") else dict(e) for e in (reg.get("models") or [])]
    seen = {e.get("id") for e in entries}
    for pat in reg.get("include") or []:
        for cp in sorted(glob.glob(project_path(pat))):
            card = load_json(cp)
            if not isinstance(card, dict):
                print(f"  [registry] include: unreadable card skipped: {cp}"); continue
            cid = card.get("id")
            if cid in seen:
                print(f"  [registry] include: {cid} is registered explicitly — explicit entry wins ({os.path.basename(os.path.dirname(cp))})")
                continue
            entries.append({"id": cid, "path": os.path.dirname(cp), "card": os.path.basename(cp),
                            "github": (card.get("links") or {}).get("github") or None, "discovered": True})
            if cid: seen.add(cid)
    disc = [str(e.get("id")) for e in entries if e.get("discovered")]
    print(f"  [registry] {len(entries)} entries, {len(disc)} discovered via include: {', '.join(disc) or '—'}")
    return entries

def _id_key(m):
    """Inventory order: M-### before T-###, numeric within a prefix, anything else last."""
    s = str(m.get("id") or ""); pre = s[:2]
    num = re.sub(r"\D", "", s[2:]) if pre in ("M-", "T-") else ""
    return ({"M-": 0, "T-": 1}.get(pre, 2), int(num) if num else 10**9, s)

_GH_REPO = re.compile(r"^https://github\.com/[^/\s]+/[^/\s]+?/?$")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")

def own_repo_url(gh, entry):
    """The GitHub repo root for an EXPLICITLY registered model repo (its card sits at the repo
    root), else None. Discovered dashboard-native cards keep their site-relative links."""
    if not gh or entry.get("discovered") or not _GH_REPO.match(str(gh)): return None
    return str(gh).rstrip("/")

def repo_links(links, repo):
    """Relative link values in a model repo's card (`code/`, `docs/DEV.md`) are paths in that repo:
    point them at GitHub (`/tree/main/` for a folder, `/blob/main/` for a file). URLs, free text
    and absolute paths are left as they are; list values are mapped element-wise."""
    def one(v):
        if not isinstance(v, str) or not v.strip() or _SCHEME.match(v) or " " in v.strip() or os.path.isabs(v):
            return v
        rel = v.strip(); rel = rel[2:] if rel.startswith("./") else rel
        return f"{repo}/{'tree' if rel.endswith('/') else 'blob'}/main/{rel.strip('/')}"
    return {k: (v if k == "github" else [one(x) for x in v] if isinstance(v, list) else one(v))
            for k, v in links.items()}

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
    m["links"] = dict(m.get("links") or {})
    # registry fallback when the card's links.github is absent OR null (setdefault kept a null)
    m["links"]["github"] = m["links"].get("github") or entry.get("github")
    own_repo = own_repo_url(m["links"]["github"], entry)
    if own_repo: m["links"] = repo_links(m["links"], own_repo)
    key = f"{(card.get('materiality') or {}).get('rating')}|{(card.get('complexity') or {}).get('rating')}"
    tier = POLICY["tier_matrix"].get(key, 3); cad = POLICY["cadence"][str(tier)]
    lr = card.get("cadence", {}).get("last_retrain"); lv_card = card.get("cadence", {}).get("last_validation")
    # Phase B E4: on some cards the validation report is newer than cadence.last_validation (a
    # re-validation that never reached the cadence block). The clock runs from the later date, and
    # the card's own date is kept beside it so readers can still show both.
    lv, lv_src = _last_validation(lv_card, (card.get("validation") or {}).get("date"))
    nr = add_months(lr, cad["retrain_months"]) if lr else None
    nv = add_months(lv, cad["revalidate_months"]) if lv else None
    m["tier"] = tier
    m["cadence"] = {"retrain_months": cad["retrain_months"], "revalidate_months": cad["revalidate_months"],
                    "monitor": cad["monitor"], "last_retrain": lr, "next_retrain": nr,
                    "last_validation": lv, "last_validation_source": lv_src, "last_validation_card": lv_card,
                    "next_validation": nv,
                    "overdue_retrain": bool(nr and pd.Timestamp(nr) < TODAY),
                    "overdue_validation": bool(nv and pd.Timestamp(nv) < TODAY)}
    # schema v3: model vs tool, and how often it scores / retrains / is re-validated
    cls = build_classification(card); m["classification"] = cls
    m["frequency"] = build_frequency(card, cls, cad)
    is_tool = cls["class"] == "tool"
    m["policy_scope"] = ("model" if not is_tool else
                         "tool_reviewed_as_model" if cls.get("review_as_model") else "tool")
    m["card_source"] = {"discovered": bool(entry.get("discovered")), "dir": os.path.basename(root.rstrip("/"))}
    m["status_kind"] = status_kind(m.get("status"))          # production | research | context-only | retired | other
    m["components"] = list(card.get("components") or [])   # pass-through (composite entries, sub-engines)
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
    # Phase B E1: a card that lists its own observations (no synthesis artifact) keeps them. They used
    # to be overwritten with the empty synthesis list. Only synthesis rows rewrite `counts`; a card's
    # own counts stand as authored.
    val = m["validation"]
    if obs:
        val["counts"] = {k: sum(o["severity"] == k for o in obs) for k in ("High", "Medium", "Low")}
    else:
        obs = [dict(o) for o in (val.get("observations") or []) if isinstance(o, dict)]
    for o in obs:
        o["status_class"] = _status_class(o.get("status"))
    val["observations"] = obs
    # Phase B E2: open findings only where their status is recorded. (1) Observations with a status:
    # count the ones not closed. (2) Else the card's open_high / open_medium / open_low. (3) Else
    # null, shown as "not recorded". The raised `counts` include closed findings and are never used.
    if any(o["status_class"] for o in obs):
        oc = {k: sum(_sev_word(o.get("severity")) == k and o["status_class"] != "closed" for o in obs)
              for k in ("High", "Medium", "Low")}
        val["open_high"], val["open_medium"], val["open_low"] = oc["High"], oc["Medium"], oc["Low"]
    elif val.get("open_high") is not None:
        oc = {"High": val.get("open_high"), "Medium": val.get("open_medium"), "Low": val.get("open_low")}
    else:
        oc = None
    val["open_counts"], val["status_known"] = oc, oc is not None
    # raised (open or closed) with case-normalised keys: `counts`, else the listed observations, else
    # the severity prefix of a tool's findings[] strings. Null when nothing is recorded.
    words = ([(k, n) for k, n in val["counts"].items() if isinstance(n, (int, float))]
             if isinstance(val.get("counts"), dict) and val["counts"] else
             [(o.get("severity"), 1) for o in obs] if obs else
             [((re.match(r"\s*(high|medium|low)\b", f, re.I) or [None, None])[1], 1)
              for f in (val.get("findings") or []) if isinstance(f, str)])
    rc = {"High": 0, "Medium": 0, "Low": 0} if words else None
    for k, n in words:
        k = _sev_word(k) or "Other"; rc[k] = rc.get(k, 0) + int(n)
    val["raised_counts"] = rc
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
    out, picks, note = build_outputs(root, card.get("outputs") or {})
    if out and own_repo and not out.get("full_url"):
        # the whole scored universe lives in the model's repo: link the card's own source file there
        # (without this the UI falls back to M-001's results/scores_today_v3.csv name — a dead link)
        src = repo_links({"s": (card.get("outputs") or {}).get("source")}, own_repo)["s"]
        if isinstance(src, str) and src.startswith("https://"): out["full_url"] = src
    m["outputs"] = out
    m["outputs_status"] = "ok" if out else "empty"
    m["outputs_note"] = card.get("outputs_note") or (None if out else "This entry publishes no ranked list.")
    m["outputs_reason"] = note                    # engine's own reason (None when ok), for tooling
    if not out and (card.get("outputs") or {}).get("source") and not any(i["path"] == "/outputs/source" for i in issues):
        issues.append({"path": "/outputs", "severity": "warn", "msg": f"outputs declared but empty — {note}"})
    m["summary"] = build_summary(card, out)      # inventory row (schema v2) — card first, derived second
    m["summary"]["class"] = cls["class"]; m["summary"]["class_label"] = class_label(cls)
    m["summary"]["freq"] = freq_label(m["frequency"]); m["summary"]["outputs_status"] = m["outputs_status"]
    m["summary"]["status_kind"] = m["status_kind"]
    hist = history()
    hm = hist.get(m["id"]) or []                  # no empty history rows for entries without outputs
    appended = False
    if out and out.get("as_of") and picks and not any(h["date"] == out["as_of"] for h in hm):
        hist[m["id"]] = hm
        wide, _ = prices()
        i0 = wide.index.get_indexer([pd.Timestamp(out["as_of"])], method="pad")[0]
        for p in picks:  # persist entry price at snapshot so tracking never drifts with panel edits
            if i0 >= 0 and p["symbol"] in wide.columns:
                v = wide.iloc[i0][p["symbol"]]
                p["entry_close"] = None if pd.isna(v) else round(float(v), 4)
        hm.append({"date": out["as_of"], "version": m["version"], "n": len(picks), "picks": picks})
        appended = True
    # every pick of every vintage is tracked (the excursion stats need them all); a screen-wide
    # vintage persists only its core-basket rows unless it is the latest one (v3.3)
    tracking, n_tracked, capped = [], 0, []
    latest = max((h["date"] for h in hm), default=None)
    for h in hm:
        syms = [p["symbol"] if isinstance(p, dict) else p for p in h["picks"]]
        h["forward"] = forward_perf(syms, h["date"])
        # the validated K-name core basket scored separately from the wider screen
        bsyms = [p["symbol"] for p in h["picks"] if isinstance(p, dict) and p.get("basket")]
        h["forward_basket"] = forward_perf(bsyms, h["date"]) if bsyms else None
        h["n_basket"] = len(bsyms)
        t = track_picks(h["picks"], h["date"])
        if t is not None:
            n_tracked += len(t["slot"])
            excursions(t, slice(None), h["forward"])
            excursions(t, t["basket"], h.get("forward_basket"))
        screen = len(h["picks"]) > TRACK_SCREEN_PICKS and h["date"] != latest
        if screen: capped.append(h["date"])
        rows = tracking_rows(t, t["basket"] if screen and t is not None else None)
        for r in rows: r["vintage"] = h["date"]; r["version"] = h.get("version")
        tracking.extend(rows)
        h["basket_picks"] = bsyms
    if appended: save_history()         # a new vintage reaches disk at once; main() saves the rest
    m["outputs_history"] = sorted([{k: v for k, v in h.items() if k != "picks"} | {"picks": [p["symbol"] if isinstance(p, dict) else p for p in h["picks"]]} for h in hm],
                                  key=lambda h: h["date"], reverse=True)
    m["tracking"] = {"rows": sorted(tracking, key=lambda r: (r["vintage"], -r["ret_now"]), reverse=True),
                     "n_tracked": n_tracked, "capped_vintages": sorted(capped, reverse=True)}
    # verdict-first blocks, then the triggers that read them
    m["development"]["summary"] = build_dev_summary(card, m, root)
    m["validation"]["summary"] = build_val_summary(card, m)
    m["verdict_strip"] = make_verdict_strip(m)
    val_na = str(m["validation"].get("status") or "").lower() == "n/a"
    if is_tool and val_na:
        # a tool is reviewed, not validated: no rating, no open-High arithmetic, no retrain clock
        m["validation"]["summary"]["status"] = "n/a"
        if not m["validation"]["summary"].get("verdict"):
            m["validation"]["summary"]["verdict"] = _sentence(m["validation"].get("note")) or "Validation not applicable — tool."
        bits = [class_label(cls), "validation n/a"]
        if cls.get("review_as_model"): bits.append("reviewed as a model")
        if cls.get("feeds"): bits.append("feeds " + ", ".join(str(x) for x in cls["feeds"]))
        s = " · ".join(bits); m["verdict_strip"] = s if len(s) <= 160 else s[:159] + "…"
    panel = m.get("monitoring_v2") if m.get("panels", {}).get("monitoring_v2", {}).get("status") == "ok" else None
    fill_outcome(panel, m)
    if TEST_BREACH: inject_breach(panel, m)
    trig = eval_triggers(m, panel, (m.get("panels") or {}).get("monitoring_v2", {}).get("status"))
    if m["policy_scope"] == "tool":
        for t in trig:                            # graceful: policy triggers are for models (and DQM tools)
            if t["state"] == "not_measurable":
                t["note"] = "not applicable — tool (classification.class = tool, review_as_model = false)"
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

PAGES_WARN_BYTES = 20 * 1024 * 1024     # Cloudflare Pages rejects any single file over 25 MiB

def write_json_atomic(path, obj, indent=None):
    """JSON via a temp file + rename, so the local server or build_public's copy never reads a
    half-written file. Compact, unless `indent` keeps a file's existing layout. The temp file is fsynced
    before the rename, so a power cut cannot leave the name on unwritten data, and it is removed if the
    write fails. Returns the size in bytes."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    # json.dumps, not json.dump: the same bytes ~4x faster (dump streams through the pure-Python encoder),
    # and a value that cannot be serialised fails here, before any temp file exists
    text = (json.dumps(_nan_safe(obj), separators=(",", ":"), default=str) if indent is None
            else json.dumps(_nan_safe(obj), indent=indent))
    tmp = path + ".tmp"
    try:
        with open(tmp, "w") as f:
            f.write(text); f.flush(); os.fsync(f.fileno())
    except BaseException:
        try: os.remove(tmp)
        except OSError: pass
        raise
    os.replace(tmp, path)
    return os.path.getsize(path)

def split_tracking(models, as_of, track_dir, rel_root):
    """Move every model's per-pick tracking out of the feed into track_dir/<id>.json (see the module
    docstring, "Feed size" and "Tracking cost"). One file per model that tracked any pick. `n` is the
    rows in the file, `n_tracked` every row tracked this run, and `capped_vintages` the screen-wide
    vintages that persist only their core-basket rows. The folder mirrors the feed, so a file whose
    model no longer tracks anything is removed. Returns (files, rows persisted, rows tracked, bytes)."""
    os.makedirs(track_dir, exist_ok=True)
    written, n_rows, n_tracked, n_bytes = set(), 0, 0, 0
    for m in models:
        tr = m.pop("tracking", None) or {}
        rows, n = tr.get("rows") or [], int(tr.get("n_tracked") or 0)
        if not n: continue
        fn = f"{m['id']}.json"
        path = os.path.join(track_dir, fn)
        n_bytes += write_json_atomic(path, {
            "schema_version": SCHEMA_VERSION, "id": m["id"], "as_of": as_of, "run_date": TODAY.date().isoformat(),
            "n": len(rows), "n_tracked": n, "capped_vintages": tr.get("capped_vintages") or [],
            "vintages": sorted({r["vintage"] for r in rows if r.get("vintage")}, reverse=True),
            "tracking": rows})
        m["tracking_file"] = os.path.relpath(path, rel_root)    # relative: no local path in the feed
        m["tracking_rows"] = n          # every row tracked: the population behind the excursion stats
        written.add(fn); n_rows += len(rows); n_tracked += n
    for fn in os.listdir(track_dir):
        if fn.endswith((".json", ".json.tmp")) and fn not in written:
            os.remove(os.path.join(track_dir, fn))
    return len(written), n_rows, n_tracked, n_bytes

def main():
    if TEST_BREACH and not OUT_PATH:
        print("--test-breach needs a scratch output path: engine_models.py --test-breach /tmp/feed.json",
              file=sys.stderr)
        return 2
    entries = registry_entries(REG)
    try:
        history()           # first: a history that cannot be trusted stops the run before any model is built
        models = sorted([x for x in (build_model(e) for e in entries) if x], key=_id_key)   # M- before T-
        save_history()      # once, after the last model (each one refreshed its own vintages' forward blocks)
    except HistoryError as e:
        print(f"ERROR: snapshot history: {e}. The feed and the tracking files were not written this run.",
              file=sys.stderr)
        return 3
    # as_of = last settled session in the price panel (not the run date) so the freshness
    # badge ages this tab like every other tab
    try: as_of = prices()[0].index.max().date().isoformat()
    except Exception: as_of = TODAY.date().isoformat()
    alerts = [a for m in models for a in m.get("alerts", [])]
    # v3.1: owner decision queue (pipeline/decisions.json) — open governance calls surfaced by validations
    try: decisions = (json.load(open(os.path.join(HERE, "decisions.json"))) or {}).get("items") or []
    except Exception as e: decisions = []; print(f"  [decisions] not loaded: {e}")
    for m in models:
        m["decisions_open"] = sum(1 for d in decisions if d.get("model_id") == m["id"] and d.get("status") == "open")
    issues = sum(len(m.get("card_issues") or []) for m in models)
    feed = {"schema_version": SCHEMA_VERSION,
            "as_of": as_of, "run_date": TODAY.date().isoformat(), "policy": POLICY, "models": models,
            "alerts": sorted(alerts, key=lambda a: (a["severity"] != "red", a["model_id"], a["trigger_id"])),
            "decisions": decisions,
            "summary": {"n_models": len(models),
                        "by_status": pd.Series([m["status"] for m in models]).value_counts().to_dict(),
                        "by_tier": pd.Series([m["tier"] for m in models]).value_counts().to_dict(),
                        "overdue": sum(m["cadence"]["overdue_retrain"] or m["cadence"]["overdue_validation"] for m in models),
                        "open_high": sum(m["validation"].get("open_high", 0) for m in models),
                        "alerts_by_severity": {s: sum(a["severity"] == s for a in alerts) for s in ("red", "amber")},
                        "card_issues": issues,
                        "card_errors": sum(m.get("card_issue_counts", {}).get("error", 0) for m in models)}}
    # schema v3: model/tool split. `meta.counts` is the contracted home; `summary` mirrors it so
    # every v2 reader keeps working.
    n_models = sum(m["classification"]["class"] == "model" for m in models)
    feed["summary"].update({"models": n_models, "tools": len(models) - n_models,
                            "by_class_label": pd.Series([m["summary"].get("class_label") for m in models]).value_counts().to_dict(),
                            "by_status_kind": pd.Series([m.get("status_kind") for m in models]).value_counts().to_dict(),
                            "outputs_empty": sum(m.get("outputs_status") == "empty" for m in models),
                            "open_decisions": sum(1 for x in decisions if x.get("status") == "open")})
    feed["meta"] = {"schema_version": SCHEMA_VERSION, "counts": dict(feed["summary"]),
                    "registry": {"explicit": sum(not e.get("discovered") for e in entries),
                                 "discovered": sum(bool(e.get("discovered")) for e in entries)}}
    # models.json belongs to the Model Lab tab — this feed is only ever mrm_models.json
    dest = OUT_PATH or os.path.join(WEB, "mrm_models.json")
    os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
    os.makedirs(WEB, exist_ok=True)
    # tracking first: it is popped off the same model dicts the feed holds. A scratch run keeps its
    # tracking beside its own output and never touches data/model_tracking/.
    if SCRATCH: track_dir, rel_root = os.path.splitext(dest)[0] + "_tracking", os.path.dirname(os.path.abspath(dest))
    else: track_dir, rel_root = os.path.join(DATA, "model_tracking"), DASH
    n_tf, n_tr, n_tt, b_tr = split_tracking(models, as_of, track_dir, rel_root)
    size = write_json_atomic(dest, feed)
    print(f"{os.path.basename(dest)}: {size / 1048576:.2f} MiB compact; tracking -> {os.path.relpath(track_dir, rel_root)}/ "
          f"({n_tf} files, {n_tr:,} of {n_tt:,} tracked rows persisted, {b_tr / 1048576:.1f} MiB, not published)")
    if size > PAGES_WARN_BYTES:
        print(f"WARN: {os.path.basename(dest)} is {size / 1048576:.1f} MiB — Cloudflare Pages rejects files over "
              f"25 MiB and the whole public deploy fails; shrink the feed at this writer")
    print(f"{os.path.basename(dest)}: {len(models)} entries ({n_models} models, {len(models) - n_models} tools); "
          f"alerts {feed['summary']['alerts_by_severity']}; card issues {issues}; " + "; ".join(
        f"{m['id']} {m['name']} [{m['summary'].get('class_label')}] tier {m['tier']} v{m['version']} "
        f"outputs={m['outputs_status']} hist={len(m['outputs_history'])}" for m in models))

if __name__ == "__main__":
    sys.exit(main() or 0)
