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

Metric standard (2026-10-07, MODELS_SCHEMA.md "schema v4"; `schema_version` stays 3 because every key is additive).
A card may declare perf_class, horizon_sessions, benchmark, target_return, summary.features, development.period and
development.performance.standard (vocabulary: policy.json `metric_standard`). Each entry then gains:
  * `perf_std`: the declared rows (validated, unknown keys dropped) and a LIVE read locked to the card's horizon:
    per vintage, the close at session h against the snapshot entry, and SPY over the same two dates;
  * `outputs_history[].forward_h` (+ `forward_basket_h`) beside `forward`, and `scorecard`, the compact UI row;
  * outcome_floor reads target_hit_h (target declared) or hit_h of matured cohorts once the card declares a
    horizon; a card without one keeps the legacy point-to-latest hit150.
A card that declares none of it gets perf_std.state "not_measurable" ("perf_class not declared"); nothing else moves.
v2 (2026-10-08): classifier keys gini, ks, bss, recall_k, f1_k and ranker key icir join the vocabulary, and
derived_rows() appends gini (2·AUC − 1) and bss (1 − Brier / base-rate Brier) after a classifier's declared rows,
worked out from the card's own auc / brier / base_rate numbers (no new data; declared[0] stays the primary).
v3 (2026-10-08, MODELS_SCHEMA.md "schema v4.3"): lift_k (classifier, ranker) and spread_h (ranker) join the vocabulary;
derived_rows() also appends lift_k = precision@k ÷ base rate when a precision_k row names its base rate; perf_std.live
gains an overlap-corrected (Newey–West) excess_h_se beside the naive one, and list turnover (a neutral metric).

Every market priced (2026-10-07, MODELS_SCHEMA.md "schema v4.1"). The price panel held universe.csv region US only, so a
non-US pick (M-001 v5 scores all 22 Cockpit markets, M-022's India/Korea shadow lists, M-011's NSE names) carried no
entry_close and dropped out of every forward number. Now the panel holds every universe.csv symbol from 400 calendar
days before the earliest persisted vintage, and each market is tracked on its own session calendar (the dates on which
any of its names closed): session h for a Tokyo pick is Tokyo's h-th session, and a US holiday on which Asia trades is
not a US session. SPY stays the stated benchmark for every pick. `forward.ew_universe_ret` is each pick's own market's
equal-weight universe return, pick-weighted across markets, the pieces in `forward.markets`. New picks persist `market`
when the source table carries one; older picks take their symbol's universe.csv region. US-only vintages read exactly
as before (the US calendar is the old panel's index).

Structural materiality discount (2026-10-26, policy.json 1.5, owner decision D-001). The tier is looked up on the
EFFECTIVE materiality from validate_card.materiality_discount() (one implementation, shared with the validator): a
structural model, or a tool reviewed as a model, whose card declares classification.fitted_parameters = "none" and
materiality.human_reviewed = true drops High → Medium. The feed's `materiality` keeps the card's text and gains
base_rating, declared_rating and `discount` {id, label, policy, applied, from, to, checks} (null for a card that
declares none of the discount fields), so the literal reading stays visible beside the effective one.

Usage:
    python3 pipeline/engine_models.py                      # write the real feed
    python3 pipeline/engine_models.py --test-breach /tmp/x.json
        inject a synthetic PSI 0.30 cell (in memory only) and write the feed to that scratch
        path — proves the trigger→alert path end to end without touching the live feed.
    python3 pipeline/engine_models.py --registry R.json --out OUT.json
        run against a scratch registry/output, e.g. to dry-run a new or broken card.
    python3 pipeline/engine_models.py --overlay OV.json --out OUT.json
        dry-run card edits without touching a card: OV.json = {id: {card keys}}, deep-merged in memory
        (scratch runs only), e.g. to preview the schema-v4 fields before the cards carry them.

Paths: registry paths are relative to the projects root (the folder the repos are cloned beside).
    MRM_PROJECTS_ROOT   that folder (default: the registry's `root`, ".." = the parent of this repo)
    DASHBOARD_ROOT      the cockpit folder the feed is written into (default: <projects root>/<registry `dashboard`>)
"""
import glob, hashlib, json, math, os, re, shutil, sys
from datetime import date, datetime
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

SCHEMA_VERSION = 3      # v3 (2026-09-03): classification / frequency / outputs_status / registry include
                        # (v4 2026-10-07, the metric standard, is additive: the number stays 3 — MODELS_SCHEMA.md)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from validate_card import validate_card, status_kind, metric_standard, materiality_discount  # noqa: E402  (needs HERE on the path first)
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
OVERLAY_PATH = _arg("--overlay")    # scratch-only card overlay (see card_overlay)
# REVAL-2 L6 (2026-12-16): two monitor files the cockpit already writes, read for every entry whose card carries no
# PSI panel / no outcome panel of its own. --monitor / --outcomes point a scratch run at other copies.
MONITOR_PATH = _arg("--monitor") or os.environ.get("MRM_MODEL_MONITOR") or os.path.join(WEB, "model_monitor.json")
OUTCOMES_PATH = _arg("--outcomes") or os.environ.get("MRM_MODEL_OUTCOMES") or os.path.join(DATA, "model_outcomes.json")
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

"""REVAL-2 L6 (2026-12-16) — monitoring that reads what is already measured.
  * PSI: pipeline/monitor_psi.py (cockpit) writes web/data/model_monitor.json with a `panel` per model in exactly the
    monitoring_v2 shape (months, features[].psi, score_psi). A card without its own PSI panel now reads that one, so
    the Hub shows the measured drift (and its breaches) instead of "no monitoring panel declared". A card panel that
    carries PSI cells (M-001) still wins.
  * Outcome: a card may declare `monitoring_outcome` (validate_card checks the shape): the claim, the metric matched to
    it, a floor fixed beforehand with floor_kind validated | benchmark | card_rule and its source, and where the reading
    comes from — "forward_h" (the engine's own horizon read of the persisted vintages, optionally pooled by calendar
    month), "file" (data/model_outcomes.json, written by the cockpit's pipeline/monitor_outcomes.py) or "none"
    (not measurable until a stated date, with the reason). A card panel's own outcome block still wins.
  * Cadence: a card may declare cadence.retrain_evidence {file, format jsonl|json, date_key, require}: the dated record
    a refit-every-run model writes. The retrain clock then runs from the later of cadence.last_retrain and that date."""
_mon_cache = {}

def _load_cached(key, path):
    if key not in _mon_cache:
        try:
            with open(path) as f: _mon_cache[key] = json.load(f)
        except Exception:
            _mon_cache[key] = None
    return _mon_cache[key]

def monitor_panel(mid):
    """(panel, source label) from model_monitor.json for `mid`, or (None, None)."""
    d = _load_cached("monitor", MONITOR_PATH)
    e = ((d or {}).get("models") or {}).get(mid)
    pn = (e or {}).get("panel")
    if not isinstance(pn, dict) or not _psi_cells(pn, None): return None, None
    return pn, f"model_monitor.json (monitor_psi.py, as_of {(d or {}).get('as_of')})"

def _pool_month(rows):
    """Daily vintages → calendar-month cohorts (n-weighted). A month is matured once every vintage in it is."""
    out = {}
    for c in rows:
        k = str(c.get("vintage") or "")[:7]
        if not k: continue
        o = out.setdefault(k, {"vintage": k, "matured": True, "matures": None, "hits": 0.0, "n": 0, "n_vintages": 0})
        o["n_vintages"] += 1
        if c.get("matures"): o["matures"] = max(o["matures"] or "", str(c["matures"]))
        if not c.get("matured"): o["matured"] = False; continue
        if c.get("hit_rate") is not None and c.get("n"):
            o["hits"] += c["hit_rate"] * c["n"]; o["n"] += c["n"]
    res = []
    for k in sorted(out):
        o = out.pop(k)
        o["hit_rate"] = round(o["hits"] / o["n"], 4) if (o["matured"] and o["n"]) else None
        del o["hits"]; res.append(o)
    return res

def outcome_reading(m, sc, spec):
    """The outcome_floor reading for a card's `monitoring_outcome` (None when the card declares none)."""
    if not isinstance(spec, dict) or not spec.get("source"): return None
    src = spec["source"]; tag = f"{spec.get('floor_kind') or 'floor'}: {spec.get('floor_source') or 'source not stated'}"
    base = {"state": "not_measurable", "value": None, "threshold": None, "since": None, "note": None,
            "measurable_from": None, "metric": spec.get("metric"), "floor_kind": spec.get("floor_kind"),
            "floor_source": spec.get("floor_source"), "source": src}
    if src == "none":
        u = spec.get("not_measurable_until")
        base.update(measurable_from=u, note=f"not measurable until {u}: {spec.get('reason') or 'reason not stated'}")
        return base
    if src == "file":
        d = _load_cached("outcomes", OUTCOMES_PATH)
        r = ((d or {}).get("models") or {}).get(m["id"])
        if not isinstance(r, dict):
            base["note"] = (f"outcome reader declared but no reading in {os.path.basename(OUTCOMES_PATH)} "
                            f"({'file missing' if d is None else 'model absent'}) — run pipeline/monitor_outcomes.py")
            return base
        for k in ("state", "value", "threshold", "since", "note", "measurable_from"):
            base[k] = r.get(k)
        base["as_of"] = (d or {}).get("as_of")
        if base["state"] not in ("ok", "watch", "breach"): base["state"] = "not_measurable"
        base["note"] = f"{base['note']} · {tag}"
        return base
    if src == "forward_h":
        floor = spec.get("floor")
        if not sc.get("h"):
            base["note"] = "monitoring_outcome.source = forward_h but the card declares no horizon_sessions"; return base
        oc = {"hit_rate_floor": floor}
        _fill_outcome_h(oc, m, sc)
        rows = oc.get("matured_cohorts") or []
        if spec.get("cohort") == "month": rows = _pool_month(rows)
        need = int(next((t.get("consecutive", 3) for t in TRIGGERS if t["id"] == "outcome_floor"), 3))
        mat = [c for c in rows if c.get("matured") and c.get("hit_rate") is not None]
        unit = "monthly cohorts" if spec.get("cohort") == "month" else "cohorts"
        base["threshold"] = floor
        if len(mat) < need:
            nxt = min((c["matures"] for c in rows if not c.get("matured") and c.get("matures")), default=None)
            base["measurable_from"] = nxt
            base["note"] = (f"{len(mat)} of {need} matured {unit}" + (f"; first open cohort matures {nxt}" if nxt else
                            "; no pick vintages persisted yet") + f" · {tag}")
            return base
        last = mat[-need:]; below = [c for c in last if c["hit_rate"] < floor]
        base["value"] = round(float(np.mean([c["hit_rate"] for c in last])), 4); base["since"] = last[0]["vintage"]
        base["state"] = "breach" if len(below) == need else "watch" if below else "ok"
        base["note"] = (f"{len(below)} of the last {need} matured {unit} below the {floor:.1%} floor ("
                        + ", ".join(f"{c['vintage']} {c['hit_rate']:.1%} n={c.get('n')}" for c in last) + f") · {tag}")
        base["cohorts"] = last
        return base
    base["note"] = f"monitoring_outcome.source '{src}' is not one of forward_h | file | none"
    return base

def retrain_evidence_date(card):
    """Latest refit date in the card's cadence.retrain_evidence record (DASH-relative path), or None."""
    ev = (card.get("cadence") or {}).get("retrain_evidence")
    if not isinstance(ev, dict) or not ev.get("file"): return None
    path = ev["file"] if os.path.isabs(ev["file"]) else os.path.join(DASH, ev["file"])
    key, need = ev.get("date_key", "as_of"), ev.get("require")
    try:
        if ev.get("format", "jsonl") == "jsonl":
            dates = []
            with open(path) as f:
                for line in f:
                    line = line.strip()
                    if not line: continue
                    try: x = json.loads(line)
                    except ValueError: continue
                    if need and walk(x, need) in (None, {}, []): continue
                    if x.get(key): dates.append(str(x[key])[:10])
            return max(dates) if dates else None
        with open(path) as f: x = json.load(f)
        if need and walk(x, need) in (None, {}, []): return None
        v = walk(x, key)
        return str(v)[:10] if v else None
    except Exception:
        return None

_RETRAIN_WORDS = (("monthly", 1), ("quarterly", 3), ("semi-annual", 6), ("annual", 12))

def declared_retrain_months(freq):
    """Months implied by the card's frequency.retrain word (None for n/a, each-run or unknown)."""
    w = str((freq or {}).get("retrain") or "").lower()
    for word, n in _RETRAIN_WORDS:
        if w.startswith(word): return n
    return None

def eval_triggers(m, panel, panel_status=None, psi=None, outcome=None):
    """`panel_status` is the card's panels.monitoring_v2.status, so an undeclared panel and a
    declared-but-broken one give different reasons rather than the same shrug. `psi` = (panel, source) overrides
    the PSI source (model_monitor.json); `outcome` = an outcome_reading() dict overrides outcome_floor."""
    missing = ("no monitoring panel declared on the card (panels.monitoring_v2)" if not panel_status
               else f"monitoring panel declared but not loaded (status: {panel_status}) — see card_issues")
    # 2026-12-17: a drift monitor that has just frozen its reference has no reading YET; that is scheduled, not unwired
    _mrec = (((_load_cached("monitor", MONITOR_PATH) or {}).get("models") or {}).get(m.get("id")) or {})
    if not (psi and psi[0]) and _mrec.get("status") == "baseline":
        missing = f"drift monitor wired: {_mrec.get('status_reason') or 'baseline frozen; first reading on the next run'}"
    psi_panel, psi_src = psi if psi and psi[0] else (panel, None)
    rows = []
    for t in TRIGGERS:
        r = {"id": t["id"], "name": t.get("name"), "metric": t.get("metric"),
             "threshold": t.get("threshold"), "rule": t.get("rule"), "severity": t.get("severity", "amber"),
             "view": t.get("view", "monitoring"), "action": t.get("action"),
             "value": None, "state": "not_measurable", "since": None, "note": None}
        tid = t["id"]
        if tid in ("psi_breach", "psi_sustained"):
            panel_ = panel
            panel = psi_panel
            if psi_src: r["source"] = psi_src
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
                    if panel.get("action"): r["action"] = panel["action"]      # the monitor knows how the model is built (a rule has nothing to retrain)
            else:
                run, name, since = _longest_run(panel, t.get("level", BANDS["watch"]), t.get("scope"))
                r["value"], r["since"] = run, since
                r["state"] = ("breach" if run >= t["threshold"]
                              else "watch" if run >= t.get("watch_at", 2) else "ok")
                r["note"] = (f"longest run: {name}, {run} consecutive month(s) above PSI {t.get('level', BANDS['watch'])}"
                             if name else f"no month above PSI {t.get('level', BANDS['watch'])}")
            if psi_src and r["note"]: r["note"] += f" · source {psi_src}"
            panel = panel_
        elif tid == "outcome_floor" and outcome is not None:
            for k in ("state", "value", "threshold", "since", "note", "measurable_from", "metric",
                      "floor_kind", "floor_source", "source"):
                if outcome.get(k) is not None or k in ("value", "since"): r[k] = outcome.get(k)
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
                if tid == "retrain_overdue":
                    src = cad.get("last_retrain_source")
                    if src and src != "card": r["note"] += f" · clock from {src}"
                    dm, tm = declared_retrain_months(m.get("frequency")), cad.get("retrain_months")
                    if dm and tm and dm > tm and not cad.get("retrain_evidence"):   # refit-every-run: the record is the retrain
                        r["note"] += (f" · the card declares a '{(m.get('frequency') or {}).get('retrain')}' retrain "
                                      f"({dm} months) against the tier's {tm}-month clock: a policy gap, not a field error")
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

def fill_outcome(panel, m, sc=None):
    """The monitoring panel states the floor and lists the vintages; only the engine holds the
    price panel, so it is the engine that says whether a matured cohort cleared the floor.
    Schema v4: once the card declares horizon_sessions (`sc`), _fill_outcome_h reads the cohorts at h."""
    oc = (panel or {}).get("outcome")
    if not isinstance(oc, dict): return
    if sc and sc.get("h"): return _fill_outcome_h(oc, m, sc)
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
"""Closes for every universe.csv symbol (22 markets since 2026-10-07; region US only before), one column per symbol on
the union of the markets' sessions, from PANEL_LOOKBACK_DAYS before the earliest persisted vintage: nothing reads a
close before a snapshot's own pad session, and the floor keeps the panel near 60 MB instead of 1 GB (16.6k names ×
30 years). Each market is tracked on its own calendar, the sessions on which any of its names closed, so a US holiday
on which Asia trades is not a US session and session h for a Tokyo pick is Tokyo's h-th session. US names read
exactly as before: the US calendar IS the old panel's index. SPY (benchmarks.parquet) is the stated benchmark for
every pick, read over the same two dates as the pick's market."""
_px = {}
PANEL_LOOKBACK_DAYS = 400

def _panel_floor():
    """The first calendar day the panel needs: PANEL_LOOKBACK_DAYS before the earliest persisted vintage (before
    today when the history is empty): room for every vintage's pad session and for a newly onboarded card's stamp."""
    first = min((str(r.get("date"))[:10] for rows in history().values() if isinstance(rows, list)
                 for r in rows if isinstance(r, dict) and r.get("date")), default=date.today().isoformat())
    return pd.Timestamp(first) - pd.Timedelta(days=PANEL_LOOKBACK_DAYS)

def prices():
    """(wide, spy): wide = sessions × universe symbols of closes, spy = SPY's closes. markets() holds the per-market
    calendars; _px["market"] maps each symbol to its universe.csv region."""
    if "wide" not in _px:
        uni = pd.read_csv(os.path.join(DATA, "universe.csv"), usecols=["symbol", "region"], dtype=str)
        uni = uni.dropna(subset=["symbol"]).drop_duplicates("symbol")
        t = pq.read_table(os.path.join(DATA, "ohlcv.parquet"), columns=["symbol", "date", "close"],
                          filters=[("date", ">=", _panel_floor())])
        sym = t.column("symbol").dictionary_encode().unify_dictionaries().combine_chunks()
        syms = np.asarray(sym.dictionary.to_pylist(), dtype=object)
        days = t.column("date").to_numpy().astype("datetime64[D]")           # session dates (the stamps are midnight)
        udays, di = np.unique(days, return_inverse=True)
        W = np.full((len(udays), len(syms)), np.nan)
        W[di, sym.indices.to_numpy().astype(np.intp)] = t.column("close").to_numpy(zero_copy_only=False)
        keep = uni.symbol.isin(set(syms))
        _px["wide"] = pd.DataFrame(W, index=pd.DatetimeIndex(udays), columns=syms).reindex(columns=uni.symbol[keep].tolist())
        _px["market"] = {s: (r if isinstance(r, str) and r else None) for s, r in zip(uni.symbol[keep], uni.region[keep])}
        b = pd.read_parquet(os.path.join(DATA, "benchmarks.parquet"), columns=["symbol", "date", "close"])
        _px["spy"] = b[b.symbol == "SPY"].set_index("date").close.sort_index()
    return _px["wide"], _px["spy"]

def markets():
    """({market: DatetimeIndex of its sessions}, {market: column positions}) for the loaded panel, cached per panel.
    A market's sessions are the panel dates on which any of its names closed. Symbols without a universe.csv region
    (a synthetic test panel) form the None market, whose calendar is the whole index; _px["A"] is the panel's array."""
    wide, _ = prices()
    if _px.get("cal_for") is not wide:
        mk = _px.get("market") or {}
        reg = [mk.get(s) for s in wide.columns]
        ok = wide.notna().to_numpy()
        cal, cols = {}, {}
        for m in sorted({x for x in reg if x is not None}):
            c = np.flatnonzero([x == m for x in reg])
            cal[m], cols[m] = wide.index[ok[:, c].any(axis=1)], c
        cal[None], cols[None] = wide.index, np.flatnonzero([x is None for x in reg])
        _px.update(cal=cal, cols=cols, cal_for=wide, A=wide.to_numpy())
    return _px["cal"], _px["cols"]

def _pick_market(p, mk):
    """The pick's own `market` (persisted since 2026-10-07 when the source table carries one), else its symbol's
    universe.csv region, else None (the whole-panel calendar)."""
    m = p.get("market") if isinstance(p, dict) else None
    return m if isinstance(m, str) and m else mk.get(p["symbol"] if isinstance(p, dict) else p)

def _groups(picks):
    """(column positions per pick, -1 when unpriced; {market: pick positions}) — the priced picks grouped by the
    market whose calendar tracks them (a market the panel does not know falls back to the symbol's region, then None)."""
    wide, _ = prices(); cal, _ = markets(); mk = _px.get("market") or {}
    col = wide.columns.get_indexer([p["symbol"] if isinstance(p, dict) else p for p in picks])
    g = {}
    for k in np.flatnonzero(col >= 0):
        m = _pick_market(picks[k], mk)
        if m not in cal: m = mk.get(picks[k]["symbol"] if isinstance(picks[k], dict) else picks[k])
        g.setdefault(m if m in cal else None, []).append(int(k))
    return col, {m: np.asarray(ks, dtype=int) for m, ks in g.items()}

def snapshot_closes(picks, as_of):
    """One value per pick: its close at its market's last session at or before `as_of` (the price the model saw) —
    a float, None when the name had no bar that session, False when the panel does not price the symbol or the
    date predates its calendar (the key is then left off the pick, as before)."""
    wide, _ = prices(); cal, _ = markets(); A = _px["A"]
    col, groups = _groups(picks)
    out = [False] * len(picks)
    for m, ks in groups.items():
        i0 = cal[m].get_indexer([pd.Timestamp(as_of)], method="pad")[0]
        if i0 < 0: continue
        r = wide.index.get_loc(cal[m][i0])
        for k in ks:
            v = A[r, col[k]]
            out[k] = None if np.isnan(v) else round(float(v), 4)
    return out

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
    """Point-to-latest performance of a pick list. Each pick runs from the last session of ITS market at or before
    `start` to that market's latest session (a market that has not traded since the snapshot is not priced yet);
    SPY from its last close at or before `start` to its last close at or before the latest of those sessions;
    `ew_universe_ret` = each pick's own market's equal-weight universe return (names with a close on both dates),
    pick-weighted across markets, the per-market pieces in `markets` = {market: {n, ew_universe_ret}}."""
    wide, spy = prices(); cal, cols = markets(); A = _px["A"]
    start = pd.Timestamp(start)
    col, groups = _groups(picks)
    rs, mk, d0s, d1s = [], {}, [], []
    for m, ks in groups.items():
        idx = cal[m]
        if start > idx[-1]: continue
        i0 = idx.get_indexer([start], method="pad")[0]
        if i0 < 0: continue
        d0, d1 = idx[i0], idx[-1]
        r0, r1 = wide.index.get_loc(d0), wide.index.get_loc(d1)
        c = col[ks]
        with np.errstate(invalid="ignore", divide="ignore"):
            r = pd.Series(A[r1, c] / A[r0, c] - 1,
                          index=[picks[k]["symbol"] if isinstance(picks[k], dict) else picks[k] for k in ks]).dropna()
            u = A[[r0, r1]][:, cols[m]]; both = np.isfinite(u).all(axis=0)     # equal-weight eligible universe
            ew = float((u[1, both] / u[0, both] - 1).mean()) if both.any() else None
        rs.append(r); d0s.append(d0); d1s.append(d1)
        mk[m or "unknown"] = {"n": int(len(r)), "ew_universe_ret": None if ew is None else round(ew, 4)}
    if not rs: return {"days": 0}
    r = pd.concat(rs); n = int(len(r))
    f = lambda v: None if not n or not np.isfinite(v) else round(float(v), 4)
    d0, d1 = min(d0s), max(d1s)
    s0 = spy[spy.index <= start]; s1 = spy[spy.index <= d1]
    spy_ret = float(s1.iloc[-1] / s0.iloc[-1] - 1) if len(s0) and len(s1) else None
    ws = [(v["n"], v["ew_universe_ret"]) for v in mk.values() if v["ew_universe_ret"] is not None]
    ew = None if not ws else (sum(w * e for w, e in ws) / sum(w for w, _ in ws) if sum(w for w, _ in ws)
                              else sum(e for _, e in ws) / len(ws))
    return {"days": int((d1 - d0).days), "n": n, "mean_ret": f(r.mean()), "median_ret": f(r.median()),
            "hit50": f((r >= 0.5).mean()), "hit100": f((r >= 1.0).mean()),
            "hit150": f((r >= 1.5).mean()), "pct_negative": f((r < 0).mean()),
            "spy_ret": None if spy_ret is None else round(spy_ret, 4),
            "ew_universe_ret": None if ew is None else round(ew, 4),
            "best": [[s, round(float(v), 3)] for s, v in r.nlargest(3).items()],
            "worst": [[s, round(float(v), 3)] for s, v in r.nsmallest(3).items()],
            "markets": mk}

# ---------------- IBD-style per-pick tracking ----------------
def bucket_now(r):
    return (">=+150%" if r >= 1.5 else "+100..150%" if r >= 1.0 else "+50..100%" if r >= 0.5 else
            "0..+50%" if r >= 0 else "-25..0%" if r >= -0.25 else "<-25%")

TRACK_SCREEN_PICKS = 500   # a vintage with more picks than this is a screen, not a pick list (v3.3)

SPLITS_PATH = os.path.join(DATA, "run_state", "split_events.json")
_splits = {}

def split_scale(sym, d0):
    """Factor a persisted entry_close is divided by (2026-11-11). bar_repair.py re-seeds a line whose stored history
    is k x TradingView's (a split, reverse split or spin-off the nightly 25% guard refused) and logs k with the old
    store's last bar in data/run_state/split_events.json. snapshot_closes persists a number only when the store had
    a bar at the snapshot session d0, and the old store had none after `last_bar_before`, so an entry is on the old
    scale exactly when d0 <= last_bar_before: it is divided by k, as the panel was. Without this, APH's 158.55
    entry against the re-seeded ~80 close read as a -50% pick."""
    if "ev" not in _splits:
        try:
            _splits["ev"] = json.load(open(SPLITS_PATH))
        except (OSError, ValueError):
            _splits["ev"] = {}
    f = 1.0
    for e in (_splits["ev"].get(sym) or []) if sym else []:
        lb, k = e.get("last_bar_before"), e.get("factor")
        if lb and k and pd.Timestamp(d0) <= pd.Timestamp(lb):
            f *= float(k)
    return f

def track_picks(picks, start, h=None):
    """Tracking arrays for one snapshot: one slot per pick the panel prices, in pick order; None when the snapshot
    predates every calendar. A market that has not traded since the snapshot date (China over Golden Week) is left out
    until it reopens, as forward_perf leaves it out: a 0% return over no sessions is not a measurement. Each market's picks are one slice of the panel on that market's own sessions (row 0 =
    the market's last session at or before the snapshot date) and the slices' results are concatenated in slot
    order, so every value is the same float operation as before: the first date of the high/low (idxmax/idxmin),
    entry = the persisted entry_close or, failing that, the first close at or after the snapshot session."""
    wide, spy = prices(); cal, _ = markets(); A_all = _px["A"]
    start = pd.Timestamp(start)
    col, groups = _groups(picks)
    if not groups: groups = {None: np.zeros(0, dtype=int)}          # nothing priced: maturity is judged on the whole panel
    s0 = spy[spy.index <= start]
    spy_ret = float(spy.iloc[-1] / s0.iloc[-1] - 1) if len(s0) else None
    parts, fhs = [], []
    for m, ks in groups.items():
        idx = cal[m]
        if start > idx[-1]: continue                                 # not traded since the snapshot: nothing to track yet
        i0 = idx.get_indexer([start], method="pad")[0]
        if i0 < 0: continue                                          # the snapshot predates this market's panel
        rows = wide.index.get_indexer(idx[i0:])
        A = A_all[np.ix_(rows, col[ks])] if len(ks) else np.empty((len(rows), 0))   # sessions since d0 × those picks
        ok = ~np.isnan(A)
        has = ok.any(axis=0)                                         # at least one close since d0
        ks, A, ok = ks[has], A[:, has], ok[:, has]
        j = np.arange(A.shape[1])
        last = A.shape[0] - 1 - ok[::-1].argmax(axis=0)              # last close since d0
        hi = np.nanargmax(A, axis=0); lo = np.nanargmin(A, axis=0)
        first_px = A[ok.argmax(axis=0), j].tolist()                  # the first close, when no entry_close was persisted
        ec = [picks[k].get("entry_close") if isinstance(picks[k], dict) else None for k in ks]
        ec = [e / split_scale(picks[k].get("symbol"), idx[i0]) if isinstance(e, (int, float)) and e else e
              for k, e in zip(ks, ec)]                               # a persisted price follows a later re-seed
        entry = np.array([float(e or f) for e, f in zip(ec, first_px)], dtype=float)
        dts = idx[i0:].values.astype("datetime64[D]")                # this market's sessions since the snapshot
        last_px = A[last, j]
        parts.append({"slot": ks, "entry": entry, "last_px": last_px, "n_obs": ok.sum(axis=0),
                      "ret": last_px / entry - 1, "mfe": A[hi, j] / entry - 1, "mae": A[lo, j] / entry - 1,
                      "d0": np.full(len(ks), dts[0]), "last_date": dts[last], "hi_date": dts[hi], "lo_date": dts[lo],
                      "market": np.array([m] * len(ks), dtype=object)})
        if h:      # schema v4: the horizon-h read, from the same slice, on this market's sessions and holidays
            scores = np.array([_num(picks[k].get("score")) if isinstance(picks[k], dict) else None for k in ks], dtype=float)
            hol = _us_holidays() if m in ("US", None) else np.array([], dtype="datetime64[D]")
            fhs.append((len(ks), _h_window(A, ok, entry, idx[i0:], spy, int(h), scores, hol)))
    if not parts: return None
    order = np.argsort(np.concatenate([p["slot"] for p in parts]), kind="stable")
    t = {k: np.concatenate([p[k] for p in parts])[order] for k in parts[0]}
    t["picks"], t["spy_ret"] = picks, spy_ret
    t["basket"] = np.array([bool(picks[k].get("basket", False)) if isinstance(picks[k], dict) else False
                            for k in t["slot"]], dtype=bool)
    if h:      # a vintage has matured when every market in it has; `matures` is the latest market's date
        fh = {"matured": all(f["matured"] for _, f in fhs), "matures": max(f["matures"] for _, f in fhs)}
        if fh["matured"]:
            for k in ("ret", "mfe", "score"): fh[k] = np.concatenate([f[k] for _, f in fhs])[order]
            fh["spy"] = np.concatenate([np.full(n, np.nan if f["spy"] is None else f["spy"]) for n, f in fhs])[order]
        t["fh"] = fh
    return t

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
    slots where `keep` is True, or for every slot when keep is None. Dates are each slot's own market's."""
    if t is None: return []
    spy_ret = t["spy_ret"]
    rows = []
    for s in (range(len(t["slot"])) if keep is None else np.flatnonzero(keep)):
        p = t["picks"][t["slot"][s]]
        sym = p["symbol"] if isinstance(p, dict) else p
        entry, last, ret = float(t["entry"][s]), float(t["last_px"][s]), float(t["ret"][s])
        mfe, mae = float(t["mfe"][s]), float(t["mae"][s])
        d0, ld = t["d0"][s], t["last_date"][s]
        rows.append({"symbol": sym, "entry_date": str(d0), "entry_close": round(entry, 4),
                     "last_date": str(ld), "close": round(last, 4),
                     "ret_now": round(ret, 4), "mfe_pct": round(mfe, 4), "mae_pct": round(mae, 4),
                     "hi_since_date": str(t["hi_date"][s]),
                     "lo_since_date": str(t["lo_date"][s]),
                     "days_since": int((ld - d0) / np.timedelta64(1, "D")), "sessions_since": int(t["n_obs"][s] - 1),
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
                     "rank": p.get("rank") if isinstance(p, dict) else None,
                     "market": t["market"][s]})
    return rows

# ---------------- metric standard (schema v4, 2026-10-07) ----------------
"""One spine for every entry's performance (MODELS_SCHEMA.md "schema v4"). The card DECLARES its class
(policy.json `metric_standard`), its validated horizon in trading sessions, a benchmark label, an optional
target return and up to five rows of its own development numbers in the class's key vocabulary. The engine
invents no number: declared rows are copied (keys outside the vocabulary dropped; validate_card warns), and
the LIVE block is measured here from the persisted vintages, locked to the declared horizon h:
  * matured: the panel holds the close at session h (h sessions after the snapshot session);
  * ret_h: that close (the name's last close at or before it) / entry - 1, entry as in track_picks;
  * spy_h: SPY over the same two dates; excess = mean ret_h - spy_h, in percentage points;
  * hit: share of picks with ret_h > spy_h; target_hit: share whose best close within h reached the target;
  * ic: Spearman(score, ret_h) when at least ic_min_picks picks carry a score.
`forward` (open-ended, to the latest close) is untouched, and live.now repeats it exactly as
build_mrm_hub.fwd() reads it, so the two files tie."""
IC_MIN_PICKS = int((metric_standard(POLICY).get("live") or {}).get("ic_min_picks") or 50)
STD_ROW_KEYS = ("key", "value", "unit", "ci", "vs", "window", "source", "measurable", "reason")
SCORE_ROW_KEYS = ("key", "value", "unit", "ci", "vs", "window", "measurable", "reason")    # scorecard rows: no source
FREQ_BUCKETS = ("intraday", "daily", "weekly", "monthly", "quarterly", "on-demand", "n/a")   # = build_mrm_cards.FREQ_ORDER

def _num(v):
    """A finite int/float (bool excluded), else None."""
    if isinstance(v, bool) or not isinstance(v, (int, float)): return None
    return v if math.isfinite(v) else None

def _str(v):
    """Whitespace-collapsed non-empty string, else None."""
    s = " ".join(v.split()) if isinstance(v, str) else ""
    return s or None

def _chip(v, cap):
    """A chip label of at most `cap` characters: cut at the last space or '/' in the second half of the cap
    (else a hard cut) and marked with one '…'. None when empty."""
    s = _str(v)
    if not s or len(s) <= cap: return s
    cut = s[:cap - 1]
    k = max(cut.rfind(" "), cut.rfind("/"))
    return (cut[:k] if k >= cap // 2 else cut).rstrip(" ,;:/\u2014\u2013-") + "\u2026"

def _deep_merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = _deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out

_OVERLAY = {}
def card_overlay(card):
    """--overlay OV.json (scratch runs only): {id: {card keys}} deep-merged into the card in memory before anything
    reads it, so card edits (e.g. the schema-v4 fields) can be dry-run without touching a MODEL_CARD.json."""
    if not (OVERLAY_PATH and SCRATCH) or not isinstance(card, dict): return card
    if "ov" not in _OVERLAY: _OVERLAY["ov"] = json.load(open(OVERLAY_PATH))
    ov = _OVERLAY["ov"].get(card.get("id"))
    if not isinstance(ov, dict): return card
    print(f"  [--overlay] {card.get('id')}: {', '.join(ov)} (in memory only)")
    return _deep_merge(card, ov)

def std_card(card):
    """The card's schema-v4 declaration. An unknown class or a horizon that is not a whole number of sessions
    reads as not declared (validate_card says why); the raw values are kept for perf_std.reason."""
    classes = metric_standard(POLICY).get("classes") or {}
    raw = card.get("perf_class")
    pc = raw.strip().lower() if isinstance(raw, str) else None
    h_raw = card.get("horizon_sessions")
    h = h_raw if isinstance(h_raw, int) and not isinstance(h_raw, bool) and h_raw >= 1 else None
    tr = _num(card.get("target_return"))
    return {"class": pc if pc in classes else None, "class_raw": raw, "h": h, "h_raw": h_raw,
            "h_declared": "horizon_sessions" in card, "benchmark": _str(card.get("benchmark")),
            "target_return": tr if tr is not None and tr > 0 else None}

def std_rows(card, pc):
    """development.performance.standard as contract rows: keys outside the class vocabulary and repeats dropped,
    at most max_rows, exactly STD_ROW_KEYS each; a row that is not measurable carries value null."""
    ms = metric_standard(POLICY)
    keys = ((ms.get("classes") or {}).get(pc) or {}).get("keys") or []
    dev = card.get("development") if isinstance(card.get("development"), dict) else {}
    rows = (dev.get("performance") or {}).get("standard") if isinstance(dev.get("performance"), dict) else None
    if not pc or not keys or not isinstance(rows, list): return []
    out, seen = [], set()
    for r in rows:
        if not isinstance(r, dict) or r.get("key") not in keys or r.get("key") in seen: continue
        seen.add(r["key"])
        v = _num(r.get("value"))
        meas = r["measurable"] if isinstance(r.get("measurable"), bool) else v is not None
        ci = r.get("ci")
        ci = [ci[0], ci[1]] if isinstance(ci, list) and len(ci) == 2 and all(_num(x) is not None for x in ci) else None
        vs = _str(r.get("vs")) if isinstance(r.get("vs"), str) else _num(r.get("vs"))
        out.append({"key": r["key"], "value": v if meas else None,
                    "unit": " ".join(r["unit"].split()) if isinstance(r.get("unit"), str) else "",
                    "ci": ci, "vs": vs, "window": _str(r.get("window")), "source": _str(r.get("source")),
                    "measurable": bool(meas), "reason": _str(r.get("reason"))})
        if len(out) == int(ms.get("max_rows") or 5): break
    return out

# v3: the base rate a precision_k row names in a text vs, e.g. "vol-only 29.49%, base 13.46%" -> 13.46
_LIFT_BASE_RX = re.compile(r"base(?:\s*rate)?\s*:?\s*([\d.]+)\s*%", re.I)

def derived_rows(rows, pc):
    """Metric standard v2 (2026-10-08): two classifier rows worked out from the card's own declared numbers, so
    every classifier shows the same two comparable figures without anyone re-running a model. Appended after the
    declared rows (declared[0] stays the card's primary), not counted against max_rows, and a key the card
    already declares is never repeated. v3 (2026-10-08) adds lift_k = precision@k ÷ base rate for any class whose
    vocabulary has both precision_k and lift_k (classifier, ranker); gini and bss stay classifier-only."""
    vocab = set(((metric_standard(POLICY).get("classes") or {}).get(pc) or {}).get("keys") or [])
    lift_ok = {"precision_k", "lift_k"} <= vocab        # v3: the class may carry a lift row
    if pc != "classifier" and not lift_ok: return []
    have = {r.get("key") for r in rows}
    ok = {r["key"]: r for r in rows if r.get("measurable") and _num(r.get("value")) is not None}
    def mk(key, value, unit, ci, window, source):
        return {"key": key, "value": value, "unit": unit, "ci": ci, "vs": 0, "window": window, "source": source,
                "measurable": True, "reason": None}
    out = []
    a = ok.get("auc") if pc == "classifier" else None      # gini is a classifier row only
    if a and "gini" not in have:
        # Gini (the accuracy ratio) is AUC rescaled so that 0 = a coin flip and 1 = perfect ordering
        ci = [round(2 * a["ci"][0] - 1, 4), round(2 * a["ci"][1] - 1, 4)] if a.get("ci") else None
        out.append(mk("gini", round(2 * a["value"] - 1, 4), "", ci, a.get("window"),
                      "derived: 2\u00b7AUC \u2212 1 (the accuracy ratio) from the auc row"))
    b = ok.get("brier") if pc == "classifier" else None    # bss is a classifier row only
    if b and "bss" not in have:
        # Brier skill: how much of the base-rate forecast's error the model removes (0% = no better than the base rate)
        b0, how = _num(b.get("vs")), "from vs"
        if b0 is None and ok.get("base_rate"):
            br = ok["base_rate"]
            p = br["value"] / 100 if br.get("unit") == "%" else br["value"]     # base_rate is declared in percent
            b0, how = (p * (1 - p), "from the base-rate row") if 0 < p < 1 else (None, None)
        if b0 is not None and b0 > 0:
            out.append(mk("bss", round(100 * (1 - b["value"] / b0), 1), "%", None, b.get("window"),
                          f"derived: 1 \u2212 Brier / base-rate Brier (b0 = {b0:.4f}, {how})"))
    p = ok.get("precision_k")
    if p and lift_ok and "lift_k" not in have:
        # lift: how many times the base rate the top-k list hits (1x = no better than picking names at random);
        # the base is the precision row's numeric vs, else a "base N%" figure in its text vs, else no row
        base = _num(p.get("vs"))
        if base is None and isinstance(p.get("vs"), str):
            mt = _LIFT_BASE_RX.search(p["vs"])
            try: base = float(mt.group(1)) if mt else None
            except ValueError: base = None
        if base is not None and base > 0:
            out.append(dict(mk("lift_k", round(p["value"] / base, 1), "\u00d7", None, p.get("window"),
                               f"derived: precision@k \u00f7 base rate (base {base:g}% from the precision row)"), vs=1))
    return out

_HOL = {}
def _us_holidays():
    """NYSE full-day holidays 2015-2040 from pandas rules (special one-off closures are not in it): only used to
    estimate when a young vintage reaches session h."""
    if "h" not in _HOL:
        from pandas.tseries.holiday import (AbstractHolidayCalendar, Holiday, nearest_workday, sunday_to_monday,
                                            USMartinLutherKingJr, USPresidentsDay, GoodFriday, USMemorialDay,
                                            USLaborDay, USThanksgivingDay)
        class _NYSE(AbstractHolidayCalendar):
            rules = [Holiday("NewYear", month=1, day=1, observance=sunday_to_monday), USMartinLutherKingJr,
                     USPresidentsDay, GoodFriday, USMemorialDay,
                     Holiday("Juneteenth", month=6, day=19, start_date="2022-01-01", observance=nearest_workday),
                     Holiday("July4", month=7, day=4, observance=nearest_workday), USLaborDay, USThanksgivingDay,
                     Holiday("Christmas", month=12, day=25, observance=nearest_workday)]
        _HOL["h"] = _NYSE().holidays("2015-01-01", "2040-12-31").values.astype("datetime64[D]")
    return _HOL["h"]

def _h_window(A, ok, entry, dates, spy, h, scores, holidays=None):
    """The horizon-h read of one market's slice of a tracked vintage (row 0 = the snapshot session on that market's
    calendar). Young: only `matures`, estimated from the market's last session on `holidays` (the NYSE calendar for
    US names and the synthetic test panel, weekdays for other markets)."""
    if A.shape[0] <= h:
        est = np.busday_offset(np.datetime64(dates[-1].date(), "D"), h - (A.shape[0] - 1), roll="forward",
                               holidays=_us_holidays() if holidays is None else holidays)
        return {"matured": False, "matures": str(est)}
    W, okW = A[:h + 1], ok[:h + 1]
    j = np.arange(W.shape[1])
    has = okW.any(axis=0)
    px = W[h - okW[::-1].argmax(axis=0), j]                 # the last close at or before session h
    best = np.where(okW, W, -np.inf).max(axis=0)            # the best close within h
    with np.errstate(invalid="ignore", divide="ignore"):
        ret = np.where(has, px / entry - 1, np.nan)
        mfe = np.where(has, best / entry - 1, np.nan)
    dh = dates[h]
    s0 = spy[spy.index <= dates[0]]; s1 = spy[spy.index <= dh]
    spy_h = float(s1.iloc[-1] / s0.iloc[-1] - 1) if len(s0) and len(s1) else None
    return {"matured": True, "matures": dh.date().isoformat(), "ret": ret, "mfe": mfe, "spy": spy_h, "score": scores}

def _spearman(x, y):
    """Spearman rank correlation (average ranks for ties), 4 dp; None when either side is constant."""
    rx, ry = pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0: return None
    return round(float(np.corrcoef(rx, ry)[0, 1]), 4)

def forward_h(t, h, target, sel=None):
    """(block, counts) — the horizon-h read of one vintage over the tracked slots in `sel` (all when None). The block
    is the `forward_h` contract plus `matures`; counts are the pooled numerators perf_std.live needs (never written)."""
    b = {"h": h, "matured": False, "n": None, "mean_ret": None, "median_ret": None, "spy_ret": None,
         "excess": None, "hit": None, "target_hit": None, "ic": None, "matures": None}
    c = {"n": 0, "hit": 0, "hit_n": 0, "target": 0}
    fh = (t or {}).get("fh")
    if not fh: return b, c
    b["matures"] = fh["matures"]
    if not fh["matured"]: return b, c
    sel = slice(None) if sel is None else sel
    r, mfe, sc, sp = fh["ret"][sel], fh["mfe"][sel], fh["score"][sel], fh["spy"][sel]
    ok = np.isfinite(r)
    b["matured"], b["n"] = True, int(ok.sum()); c["n"] = b["n"]
    # SPY over each pick's own market's two dates (one value per market; the mean is that value for a one-market list)
    sp_ok = sp[ok][np.isfinite(sp[ok])] if b["n"] else sp[np.isfinite(sp)]
    spy_h = float(sp_ok.mean()) if len(sp_ok) else None
    if spy_h is not None: b["spy_ret"] = round(spy_h, 4)
    if not b["n"]: return b, c
    rr = r[ok]
    b["mean_ret"], b["median_ret"] = round(float(rr.mean()), 4), round(float(np.median(rr)), 4)
    if spy_h is not None:
        beat = int((rr > sp[ok]).sum())
        b["excess"] = round(100 * (b["mean_ret"] - b["spy_ret"]), 2) + 0.0
        b["hit"] = round(beat / b["n"], 4); c["hit"], c["hit_n"] = beat, b["n"]
    if target is not None:      # a close exactly at the target counts: 1e-9 absorbs float noise (120/100 - 1 < 0.2)
        c["target"] = int((mfe[ok] >= target - 1e-9).sum()); b["target_hit"] = round(c["target"] / b["n"], 4)
    s = sc[ok]; k = np.isfinite(s)
    if int(k.sum()) >= IC_MIN_PICKS: b["ic"] = _spearman(s[k], rr[k])
    return b, c

def fwd_now(m):
    """Today's open-ended read — the same arithmetic as build_mrm_hub.fwd(), so live.now ties to mrm_hub.json `fwd`."""
    if not m.get("outputs_status") or m.get("outputs_status") == "empty": return None
    xs = []
    for h in m.get("outputs_history") or []:
        f = (h or {}).get("forward") or {}
        if (f.get("days") or 0) >= 5 and isinstance(f.get("mean_ret"), (int, float)) and isinstance(f.get("spy_ret"), (int, float)):
            xs.append(f["mean_ret"] - f["spy_ret"])
    if not xs: return None
    return {"mean_excess": round(100 * sum(xs) / len(xs), 2), "n": len(xs), "beat": sum(1 for x in xs if x > 0)}

def _vdate(v):
    """A vintage stamp as a date (a stamp with a time reads as its day); None when it is not a date."""
    try: return date.fromisoformat(str(v)[:10])
    except ValueError: return None

def _modal_gap(stamps):
    """The most common positive gap, in calendar days, between consecutive (date-ordered) vintage stamps; a tie
    goes to the smallest gap. None when no two stamps are on different days."""
    ds = [d for d in (_vdate(s) for s in stamps) if d is not None]
    gaps = [(b - a).days for a, b in zip(ds, ds[1:]) if (b - a).days > 0]
    if not gaps: return None
    top = max(gaps.count(g) for g in set(gaps))
    return min(g for g in set(gaps) if gaps.count(g) == top)

def _sessions(days):
    """Calendar days as trading sessions: days x 5/7 (weekends only; holidays are ignored), rounded, at least 1."""
    return max(1, int(round(days * 5 / 7)))

def _nw_se(xs, lag):
    """Newey-West (Bartlett-weighted) standard error of the mean of xs, a series in date order, with `lag` lags:
    gamma_j = (1/n) sum_{t>j} (x_t - m)(x_{t-j} - m), lrv = gamma_0 + 2 sum_{j<=lag} (1 - j/(lag+1)) gamma_j,
    se = sqrt(lrv / n). None when lrv <= 0."""
    n = len(xs); m = sum(xs) / n
    d = [x - m for x in xs]
    gam = lambda j: sum(d[t] * d[t - j] for t in range(j, n)) / n
    lrv = gam(0) + 2 * sum((1 - j / (lag + 1)) * gam(j) for j in range(1, lag + 1))
    return math.sqrt(lrv / n) if lrv > 0 else None

def _se_read(pairs, h):
    """The excess_h s.e. over matured vintages [(date, excess)]. Naive sd/sqrt(n) always; when lists closer than h
    sessions apart overlap, Newey-West on the series in date order with L = ceil(h / step) - 1 lags (step = the
    modal vintage gap in sessions, _sessions()), falling back to the naive one when n < L + 3 or lrv <= 0, or when
    the corrected s.e. comes out below the naive one: overlapping lists can only widen the error on average, so a
    smaller Newey-West figure is small-sample noise (it happens in about 1 draw in 4 at n = 14, L = 9)."""
    pairs = sorted(pairs, key=lambda p: str(p[0]))
    xs, n = [x for _, x in pairs], len(pairs)
    naive = float(np.std(xs, ddof=1)) / math.sqrt(n) if n >= 2 else None
    out = {"se": naive, "naive": naive, "method": "naive" if naive is not None else None, "lag": None, "note": None}
    pl = lambda k, w: f"{k} {w}" + ("" if k == 1 else "s")
    if naive is None:
        out["note"] = f"no s.e.: {pl(n, 'matured list')}, at least 2 are needed"
        return out
    gap = _modal_gap([d for d, _ in pairs])
    step = _sessions(gap) if gap else 1
    L = max(0, math.ceil(h / step) - 1)
    if L == 0:          # lists at least h sessions apart do not overlap: the naive s.e. is the right one
        out["note"] = f"naive: lists {pl(step, 'session')} apart do not overlap at a {h}-session horizon"
    elif n < L + 3:     # too few vintages to estimate L autocovariances
        out["note"] = (f"naive: only {pl(n, 'matured list')}, too few for an overlap correction "
                       f"({L + 3} needed for {pl(L, 'lag')})")
    else:
        nw = _nw_se(xs, L)
        if nw is None:
            out["note"] = "naive: the overlap-corrected variance came out non-positive"
        elif nw < naive:    # overlap cannot shrink the error on average: keep the larger, naive, figure
            out["note"] = (f"naive: the overlap-corrected s.e. ({nw:.2f}, {pl(L, 'lag')}) came out below the naive "
                           f"one, so the larger is kept")
        else:
            out.update(se=nw, method="newey-west", lag=L,
                       note=f"Newey\u2013West, {pl(L, 'lag')}: lists {pl(step, 'session')} apart overlap "
                            f"at a {h}-session horizon")
    return out

TURNOVER_MIN_NAMES, TURNOVER_MIN_PAIRS = 5, 3
TURNOVER_TOP_K = 20        # a list over 5x this size scores the whole universe, so only its top names are compared

def _turnover(rows, pc):
    """List turnover (v3), a NEUTRAL metric: neither a high nor a low value is better. Over the vintages that
    carry picks, in date order, a consecutive pair counts when its gap is within 0.5-1.5x the modal gap and both
    lists hold at least 5 names; turnover = 1 - |prev & cur| / |cur| on picks[].symbol (all picks, the basket flag
    ignored), reported as the median in whole percent once at least 3 pairs count. Rankers and classifiers only."""
    out = {"turnover": None, "turnover_n": 0, "turnover_step": None, "turnover_reason": None, "turnover_k": None}
    if pc not in ("ranker", "classifier"):
        out["turnover_reason"] = f"not computed for a {pc}"
        return out
    # the entry's in-memory history holds picks as bare symbols; a persisted vintage holds {symbol, rank, ...}
    sym = lambda p: p.get("symbol") if isinstance(p, dict) else p
    topk = []

    def names(r):
        ps = [p for p in r["picks"] if isinstance(sym(p), str) and sym(p)]
        if len(ps) > TURNOVER_TOP_K * 5:              # a whole-universe score (M-021 scores ~2,200 names a day): its
            if all(isinstance(p, dict) and isinstance(p.get("rank"), (int, float)) for p in ps):   # top names are the list
                ps = sorted(ps, key=lambda p: p["rank"])
            ps = ps[:TURNOVER_TOP_K]
            topk.append(True)
        return {sym(p) for p in ps}
    vs = sorted(((r.get("date"), names(r)) for r in rows
                 if isinstance(r.get("picks"), list) and r["picks"] and _vdate(r.get("date"))), key=lambda v: str(v[0]))
    if topk:
        out["turnover_k"] = TURNOVER_TOP_K
    if len(vs) < 2:
        out["turnover_reason"] = "one vintage" if vs else "no vintage"
        return out
    gap = _modal_gap([d for d, _ in vs])
    if gap is None:
        out["turnover_reason"] = "fewer than 3 comparable pairs"
        return out
    out["turnover_step"] = _sessions(gap)
    kept = [(a, b) for (da, a), (db, b) in zip(vs, vs[1:]) if 0.5 * gap <= (_vdate(db) - _vdate(da)).days <= 1.5 * gap]
    tv = [1 - len(a & b) / len(b) for a, b in kept if len(a) >= TURNOVER_MIN_NAMES and len(b) >= TURNOVER_MIN_NAMES]
    out["turnover_n"] = len(tv)
    if len(tv) >= TURNOVER_MIN_PAIRS:
        out["turnover"] = int(math.floor(100 * float(np.median(tv)) + 0.5))     # whole percent, half rounds up
    else:
        out["turnover_reason"] = ("lists under 5 names" if len(kept) >= TURNOVER_MIN_PAIRS
                                  else "fewer than 3 comparable pairs")
    return out

def live_read(m, sc, counts):
    """perf_std.live from the matured forward_h rows, in outputs_history order (build_mrm_hub.fwd_h ties to the
    cent), plus the pooled pick rates from `counts` ({vintage date: forward_h counts}). v3: excess_h_se is the
    Newey-West s.e. on the vintage series in date order when lists closer than h sessions apart overlap (else the
    naive one; excess_h_se_naive always carries the naive one), and turnover is read from the persisted lists."""
    rows = [r for r in (m.get("outputs_history") or []) if isinstance(r, dict)]
    xs, xd, ics, young, mat, unpriced = [], [], [], [], 0, 0
    tot = {"n": 0, "hit": 0, "hit_n": 0, "target": 0}
    for r in rows:
        f = r.get("forward_h") or {}
        if not f.get("matured"):
            if f.get("matures"): young.append(f["matures"])
            continue
        if not f.get("n"):
            unpriced += 1; continue
        mat += 1
        if isinstance(f.get("excess"), (int, float)):
            xs.append(f["excess"]); xd.append((r.get("date"), f["excess"]))     # v3: dated, for the overlap s.e.
        if isinstance(f.get("ic"), (int, float)): ics.append(f["ic"])
        for k, v in (counts.get(r.get("date")) or {}).items(): tot[k] += v
    se = _se_read(xd, sc["h"])          # v3: Newey-West when the lists overlap, else naive
    return {"h": sc["h"], "vintages_total": len(rows), "vintages_matured": mat,
            "excess_h_mean": round(sum(xs) / len(xs), 2) + 0.0 if xs else None,
            "excess_h_se": round(se["se"], 2) if se["se"] is not None else None,
            "excess_h_se_naive": round(se["naive"], 2) if se["naive"] is not None else None,
            "se_method": se["method"], "se_lag": se["lag"], "se_note": se["note"],
            "beat_h": round(sum(1 for x in xs if x > 0) / len(xs), 4) if xs else None,
            "hit_h": round(tot["hit"] / tot["hit_n"], 4) if tot["hit_n"] else None,
            "target_hit_h": round(tot["target"] / tot["n"], 4) if sc["target_return"] is not None and tot["n"] else None,
            "ic_h": round(sum(ics) / len(ics), 4) if ics else None, "n_picks": tot["n"], "now": fwd_now(m),
            "vs": "SPY", "basis": "close\u2192close", "declared_basis": None,
            "vintages_unpriced": unpriced, "next_matures": min(young) if young else None, "ic_n": len(ics),
            **_turnover(rows, sc["class"])}     # v3: list turnover, a neutral metric

_BASIS_RX = re.compile(r"\b(close|open)\s*(?:\u2192|->)\s*(close|open)\b", re.I)

def _declared_basis(rows):
    """The return basis the card's own declared rows name in their window ("WF 2017-25 · close→open"), else None.
    live.basis is always close→close (the panel holds closes only); a declared basis that differs means the live
    read is a different quantity from the development number, and the Scorecard caption has to say so."""
    for r in rows or []:
        mt = _BASIS_RX.search(str(r.get("window") or ""))
        if mt: return f"{mt.group(1).lower()}\u2192{mt.group(2).lower()}"
    return None

def build_perf_std(card, m, sc, counts):
    """perf_std (schema v4). state: measured (a vintage matured) | early (picks, none matured) | not_measurable
    (class or horizon not declared, or the matured picks are not priced) | n/a (a tool, or no pick list)."""
    rows = std_rows(card, sc["class"])
    # v2: derived rows (gini, bss) go after the declared ones, so declared[0] is still the card's own primary metric
    ps = {"class": sc["class"], "h": sc["h"], "benchmark": sc["benchmark"], "target_return": sc["target_return"],
          "declared": rows + derived_rows(rows, sc["class"]), "live": None, "state": "not_measurable", "reason": None}
    publishes = bool(m.get("outputs_history")) or m.get("outputs_status") == "ok"
    if sc["class"] is None:
        ps["reason"] = ("perf_class not declared" if sc["class_raw"] is None
                        else f"perf_class {sc['class_raw']!r} is not in the vocabulary")
    elif sc["class"] == "tool":
        ps["state"], ps["reason"] = "n/a", "tool: no performance metric"
    elif not publishes:
        ps["state"], ps["reason"] = "n/a", "publishes no pick list"
    elif sc["h"] is None:
        ps["reason"] = ("horizon_sessions not declared" if not sc["h_declared"] else
                        "no forward claim (horizon_sessions null)" if sc["h_raw"] is None else
                        f"horizon_sessions {sc['h_raw']!r} is not a whole number of sessions")
    else:
        live = ps["live"] = live_read(m, sc, counts)
        live["declared_basis"] = _declared_basis(ps["declared"])
        if live["vintages_matured"]:
            ps["state"] = "measured"
        elif live["next_matures"] or not live["vintages_total"]:
            ps["state"] = "early"
            ps["reason"] = (f"no vintage has reached {sc['h']} sessions yet (first ≈{live['next_matures']})"
                            if live["vintages_total"] else "no vintage persisted yet")
        else:
            ps["reason"] = "the matured picks are not in the price panel"
    return ps

def _freq_bucket(v):
    """frequency.scoring as one of FREQ_BUCKETS — the same rule as build_mrm_cards.freq_bucket."""
    s = re.sub(r"[\s_]+", "-", (v.strip() if isinstance(v, str) else "").lower())
    if s in FREQ_BUCKETS: return s
    for b in FREQ_BUCKETS:
        if re.match(re.escape(b) + r"\b", s): return b
    return "n/a"

def build_scorecard(card, m):
    """scorecard (schema v4): the Scorecard page's compact row. Copies and trims what the entry already carries;
    the only numbers are perf_std's."""
    ps, s = m["perf_std"], m.get("summary") or {}
    dev = card.get("development") if isinstance(card.get("development"), dict) else {}
    per = dev.get("period") if isinstance(dev.get("period"), dict) else {}
    row = lambda r: {k: r.get(k) for k in SCORE_ROW_KEYS}
    if ps["declared"]:
        primary = row(ps["declared"][0])
    else:
        primary = dict.fromkeys(SCORE_ROW_KEYS)
        primary.update(measurable=False, reason=(ps["reason"] if ps["class"] is None else
                                                 "tool: no metric" if ps["class"] == "tool" else "no metric declared"))
    feats = s.get("features") if isinstance(s.get("features"), list) else []
    inputs = []
    for d in m.get("data_sources") or []:
        nm = d.get("name") if isinstance(d, dict) else d
        nm = _chip(re.split(r" \(| — | – ", " ".join(nm.split()), maxsplit=1)[0], 32) if isinstance(nm, str) else None
        if nm: inputs.append(nm)
        if len(inputs) == 4: break
    h = ps["h"]
    htxt = (f"{h} session" + ("" if h == 1 else "s")) if h else _chip(
        re.split(r" — | – |;| \(", " ".join(str(s.get("horizon") or "").split()), maxsplit=1)[0], 32)
    psi = next((t for t in m.get("triggers") or [] if t.get("id") == "psi_breach"), {})
    alerts = m.get("alerts") or []
    val = m.get("validation") or {}
    as_of = (_str(per.get("as_of")) or (str(val.get("date"))[:10] if val.get("date") else None)
             or (str(m.get("created"))[:10] if m.get("created") else None))
    return {"id": m["id"], "cls": (m.get("classification") or {}).get("class"), "class": ps["class"],
            "method": _str(s.get("method_name")),
            "features": [f for f in (_chip(x, 40) for x in feats) if f][:5], "inputs": inputs,
            "period": {k: _str(per.get(k)) for k in ("train", "test", "oos")},
            "horizon_sessions": h, "horizon_text": htxt, "universe": _chip(s.get("universe"), 60),
            "tier": m.get("tier"), "rating": s.get("rating_class"), "rating_full": val.get("rating"),
            "stage": m.get("status_kind"), "freq": _freq_bucket((m.get("frequency") or {}).get("scoring")),
            "primary": primary, "secondary": [row(r) for r in ps["declared"][1:3]],
            "live": ps["live"], "state": ps["state"],
            # which tile leads: a declared row with a number (the primary first, else the first measurable row —
            # the UI's rule), else the live read when there is one
            "headline": ("declared" if any(r.get("measurable") and r.get("value") is not None
                                            and r.get("key") not in ("n_obs", "base_rate", "cells_tested") for r in ps["declared"]) else
                         "live" if ps["state"] in ("measured", "early") else "none"),
            "monitoring": {"psi_max": psi.get("value") if psi.get("state") not in (None, "not_measurable") else None,
                           "alerts_n": len(alerts),
                           "sev": ("red" if any(a.get("severity") == "red" for a in alerts) else "amber" if alerts else
                                   "watch" if m.get("trigger_state") == "watch" else "ok")},
            "as_of": as_of, "publishes_list": bool(m.get("outputs_history")) or m.get("outputs_status") == "ok"}

def _fill_outcome_h(oc, m, sc):
    """outcome_floor under the metric standard (policy.json triggers.outcome_floor.measure): every persisted vintage
    is a cohort; once forward_h has matured its hit rate is target_hit_h (target declared) or hit_h, on the core
    basket when the vintage has one (the floor is a top-k precision). The panel still supplies the floor."""
    floor, h, tr = oc.get("hit_rate_floor"), sc["h"], sc["target_return"]
    key = "target_hit" if tr is not None else "hit"
    what = f"best close within {h} sessions reached +{tr:.0%}" if tr is not None else f"beat SPY at {h} sessions"
    rows = []
    for r in sorted((r for r in (m.get("outputs_history") or []) if isinstance(r, dict)), key=lambda r: str(r.get("date"))):
        f = r.get("forward_basket_h") or r.get("forward_h") or {}
        c = {"vintage": r.get("date"), "matures": f.get("matures"), "matured": bool(f.get("matured")),
             "hit_rate": None, "n": None, "pass": None,
             "basis": f"{key}_h: share of the {'core basket' if r.get('forward_basket_h') else 'list'} whose {what}"}
        if c["matured"] and f.get("n") and f.get(key) is not None:
            c["hit_rate"], c["n"] = f[key], f["n"]
            c["pass"] = None if floor is None else bool(f[key] >= floor)
        rows.append(c)
    oc["matured_cohorts"], oc["n_vintages"] = rows, len(rows)
    oc["next_measurable"] = min((c["matures"] for c in rows if not c["matured"] and c["matures"]), default=None)
    oc["measure"] = {"metric": f"{key}_h", "h": h, "target_return": tr, "since": "schema v4 (2026-10-07)",
                     "matures": "date of session h on the pick's market calendar; estimated on the NYSE holiday calendar "
                                "(US names) or weekdays (other markets) while the vintage is young"}

# ---------------- outputs ----------------
def _read_table(src):
    """outputs.source is a CSV, or (schema v3) an exporter-written outputs.json: either a list of
    row objects or {"as_of": "YYYY-MM-DD", "rows": [...]} — the dict form's other keys are meta."""
    if src.lower().endswith(".json"):
        d = json.load(open(src))
        rows = d.get("rows") if isinstance(d, dict) else d
        return pd.DataFrame(rows or []), (d if isinstance(d, dict) else {})
    return pd.read_csv(src), {}

def _outputs_extras(root, cfg, df, recs):
    """Optional card keys passed through to the outputs block (D-024, 2026-12-17); both additive, both optional:
      outputs.tag     - a short label the Hub and the today line show with the list (M-022: research list — do not trade alone).
      outputs.banner  - one line the Hub prints above the list (M-022: why it is research, with the numbers).
      outputs.compare - {file, key, label, short, note[, as_of_key]}: a plain baseline list for the SAME universe and
        date that the model keeps itself, in a JSON file under its root (M-022: results/scores_meta.json
        bench_mom121_picks, the 12-1 momentum top-10 under the same floor, sector and ATR rules). The Hub draws it
        beside the model's own basket. Names and sectors are looked up in the model's scored table, never invented;
        a missing file or key drops the block rather than faking a list."""
    out = {}
    for k in ("tag", "banner"):          # tag = the short label ("research list — do not trade alone"); banner = the line
        if isinstance(cfg.get(k), str) and cfg[k].strip():
            out[k] = cfg[k].strip()
    sp = cfg.get("compare")
    if not (isinstance(sp, dict) and sp.get("file") and sp.get("key")):
        return out
    d = load_json(os.path.join(root, sp["file"]))
    syms = d.get(sp["key"]) if isinstance(d, dict) else None
    if not isinstance(syms, list) or not syms:
        return out
    cols = [c for c in ("symbol", "name", "sector") if c in df.columns]
    look = {str(r["symbol"]): r for r in df[cols].to_dict("records")} if "symbol" in cols else {}
    mine = {str(s) for s in recs.loc[recs["basket"].astype(bool), "symbol"]} if "basket" in recs.columns else set()
    rows = []
    for i, s in enumerate(syms, 1):
        s = str(s); r = look.get(s, {})
        nm, sec = r.get("name"), r.get("sector")
        rows.append({"rank": i, "symbol": s, "name": nm if isinstance(nm, str) and nm else None,
                     "sector": sec if isinstance(sec, str) and sec else None, "in_model": s in mine})
    out["compare"] = {"label": sp.get("label") or "Baseline list", "short": sp.get("short") or "Baseline",
                      "note": sp.get("note"), "as_of": d.get(sp.get("as_of_key") or "as_of"),
                      "source": f"{sp['file']} · {sp['key']}", "rows": rows,
                      "overlap": sum(1 for r in rows if r["in_model"]), "n": len(rows)}
    return out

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
    # a card that declares `pick_column` decides its own basket: the first K rows it flags (an overlay or a
    # kill rule may flag none, and then there is no basket to track as picks — M-001 v6, 2026-12-11).
    # Without the declaration the basket is the first K screened by score, as before.
    pcol = cfg.get("pick_column")
    if pcol and pcol in recs.columns:
        flagged = recs[pcol].map(lambda v: str(v).strip().lower() in ("true", "1", "yes", "y", "t")).to_numpy()
        hit = np.flatnonzero(flagged)[:K]
        if len(hit): recs.iloc[hit, recs.columns.get_loc("basket")] = True
    else:
        recs.iloc[:K, recs.columns.get_loc("basket")] = True
    # snapshot date: card-declared stamp files, first one that carries the key
    stamp = None
    st = cfg.get("stamp") or {}
    for f in (st.get("files") or []):
        d = load_json(os.path.join(root, f))
        if d and d.get(st.get("key", "score_date")):
            stamp = d[st.get("key", "score_date")]; break
    if not stamp: stamp = meta.get("as_of") or (str(df["as_of"].dropna().max())[:10] if "as_of" in df.columns and df["as_of"].notna().any() else None)
    # a stamp with a time ("2026-10-06T20:35:05+00:00", M-023's exporter) is a vintage DATE: history keys on it and
    # the price panel is tz-naive (pd.Timestamp of it raised TypeError and stopped the 2026-10-07 close run's engine).
    # The date is the stamp's own (the exporter's clock); the full stamp is kept as as_of_ts.
    stamp_ts = None
    if isinstance(stamp, str) and len(stamp) > 10 and re.match(r"\d{4}-\d{2}-\d{2}[T ]", stamp):
        stamp_ts, stamp = stamp, stamp[:10]
    picks = [{"symbol": r.symbol, "rank": int(r["rank"]), "score": clean(r.score), "thesis": r.thesis,
              "basket": bool(r.basket), "name": r.get("name"), "sector": r.get("sector"),
              "dvol_m": clean(r.get("dvol_m")), "mcap_b": clean(r.get("mcap_b")),
              # the pick's market (M-001 v5 scores 22 markets): its tracking calendar and EW universe (2026-10-07)
              **({"market": r["market"]} if isinstance(r.get("market"), str) and r["market"] else {})}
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
            "n_screened": int(df.screen.sum()), **({"as_of_ts": stamp_ts} if stamp_ts else {}),
            **_outputs_extras(root, cfg, df, recs)}, picks, None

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
    card = card_overlay(card)                     # --overlay (scratch runs only); a no-op otherwise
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
    # policy 1.5 (D-001): tier on the EFFECTIVE materiality — the structural discount lives in validate_card
    md = materiality_discount(card, POLICY)
    if isinstance(m.get("materiality"), dict):
        m["materiality"] = dict(m["materiality"], rating=md["rating"], base_rating=md["base_rating"],
                                declared_rating=md["declared_rating"],
                                discount=md["discount"] if md["engaged"] else None)
    key = f"{md['rating']}|{(card.get('complexity') or {}).get('rating')}"
    tier = POLICY["tier_matrix"].get(key, 3); cad = POLICY["cadence"][str(tier)]
    lr = card.get("cadence", {}).get("last_retrain"); lv_card = card.get("cadence", {}).get("last_validation")
    lr_card, lr_src = lr, "card"
    ev_date = retrain_evidence_date(card)           # REVAL-2 L6: refit-every-run models carry their own dated record
    if ev_date and (not lr or ev_date > str(lr)[:10]):
        lr, lr_src = ev_date, f"refit record {(card['cadence']['retrain_evidence'] or {}).get('file')}"
    # Phase B E4: on some cards the validation report is newer than cadence.last_validation (a
    # re-validation that never reached the cadence block). The clock runs from the later date, and
    # the card's own date is kept beside it so readers can still show both.
    lv, lv_src = _last_validation(lv_card, (card.get("validation") or {}).get("date"))
    nr = add_months(lr, cad["retrain_months"]) if lr else None
    nv = add_months(lv, cad["revalidate_months"]) if lv else None
    m["tier"] = tier
    m["cadence"] = {"retrain_months": cad["retrain_months"], "revalidate_months": cad["revalidate_months"],
                    "monitor": cad["monitor"], "last_retrain": lr, "next_retrain": nr,
                    "last_retrain_card": lr_card, "last_retrain_source": lr_src,
                    "retrain_evidence": ((card.get("cadence") or {}).get("retrain_evidence") or {}).get("file"),
                    "last_validation": lv, "last_validation_source": lv_src, "last_validation_card": lv_card,
                    "next_validation": nv,
                    "overdue_retrain": bool(nr and pd.Timestamp(nr) < TODAY),
                    "overdue_validation": bool(nv and pd.Timestamp(nv) < TODAY)}
    # schema v3: model vs tool, and how often it scores / retrains / is re-validated
    cls = build_classification(card); m["classification"] = cls
    m["frequency"] = build_frequency(card, cls, cad)
    is_tool = cls["class"] == "tool"
    sc = std_card(card)                           # schema v4: perf_class / horizon_sessions / benchmark / target_return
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
        for p, ec in zip(picks, snapshot_closes(picks, out["as_of"])):   # persist the entry price at the snapshot
            if ec is not False: p["entry_close"] = ec                     # so tracking never drifts with panel edits
        hm.append({"date": out["as_of"], "version": m["version"], "n": len(picks), "picks": picks})
        appended = True
    # every pick of every vintage is tracked (the excursion stats need them all); a screen-wide
    # vintage persists only its core-basket rows unless it is the latest one (v3.3)
    tracking, n_tracked, capped, counts_h = [], 0, [], {}
    latest = max((h["date"] for h in hm), default=None)
    for h in hm:
        syms = [p["symbol"] if isinstance(p, dict) else p for p in h["picks"]]
        h["forward"] = forward_perf(syms, h["date"])
        # the validated K-name core basket scored separately from the wider screen
        bsyms = [p["symbol"] for p in h["picks"] if isinstance(p, dict) and p.get("basket")]
        h["forward_basket"] = forward_perf(bsyms, h["date"]) if bsyms else None
        h["n_basket"] = len(bsyms)
        t = track_picks(h["picks"], h["date"], sc["h"])
        if t is not None:
            n_tracked += len(t["slot"])
            excursions(t, slice(None), h["forward"])
            excursions(t, t["basket"], h.get("forward_basket"))
        # schema v4: the same vintage read at the card's horizon (null when the card declares none)
        if sc["h"]:
            h["forward_h"], counts_h[h["date"]] = forward_h(t, sc["h"], sc["target_return"])
            h["forward_basket_h"] = (forward_h(t, sc["h"], sc["target_return"], t["basket"])[0]
                                     if bsyms and t is not None else None)
        else:
            h["forward_h"] = h["forward_basket_h"] = None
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
    fill_outcome(panel, m, sc)
    if TEST_BREACH: inject_breach(panel, m)
    # REVAL-2 L6: measured drift and claim-matched outcomes for cards without their own panel blocks
    psi = monitor_panel(m["id"]) if not (panel and _psi_cells(panel, None)) else (None, None)
    spec = card.get("monitoring_outcome")
    m["monitoring_outcome"] = spec if isinstance(spec, dict) else None
    has_oc = isinstance((panel or {}).get("outcome"), dict)
    outcome = None if has_oc else outcome_reading(m, sc, spec)
    trig = eval_triggers(m, panel, (m.get("panels") or {}).get("monitoring_v2", {}).get("status"), psi, outcome)
    if m["policy_scope"] == "tool":
        for t in trig:                            # graceful: policy triggers are for models (and DQM tools)
            if t["state"] == "not_measurable":
                t["note"] = "not applicable — tool (classification.class = tool, review_as_model = false)"
    if isinstance(panel, dict): panel["triggers"] = trig    # contracted home: monitoring_v2.triggers
    m["triggers"] = trig                                    # mirror, so a panel-less model still reports
    # D-007 (2026-10-26): a retired entry keeps its trigger read as the record but raises no alert
    m["alerts"] = [] if m.get("status_kind") == "retired" else alerts_for(m, trig)
    m["trigger_state"] = ("breach" if any(t["state"] == "breach" for t in trig)
                          else "watch" if any(t["state"] == "watch" for t in trig) else "ok")
    m["card_issue_counts"] = {"error": sum(i["severity"] == "error" for i in issues),
                              "warn": sum(i["severity"] == "warn" for i in issues)}
    m["perf_std"] = build_perf_std(card, m, sc, counts_h)     # schema v4 (additive)
    m["scorecard"] = build_scorecard(card, m)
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
    if OVERLAY_PATH and not OUT_PATH:
        print("--overlay needs a scratch output path: engine_models.py --overlay OV.json --out /tmp/feed.json",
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
