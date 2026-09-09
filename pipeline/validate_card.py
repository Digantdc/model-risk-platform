#!/usr/bin/env python3
"""validate_card.py — check a MODEL_CARD.json before the engine trusts it.

    python3 pipeline/validate_card.py /path/to/MODEL_CARD.json

Prints one line per issue as `severity  json-pointer  message` and exits 1 if any issue is
an error, 0 otherwise. engine_models.py imports validate_card() and puts the same list on
the model as `card_issues`, so a typo'd artifact path shows up as an amber chip in the UI
instead of a blank panel nobody can explain.

What counts as an error: a missing required key, a materiality/complexity rating outside the
policy's levels, a dead artifact / panel / monitoring-series / outputs path, a date that is
malformed or outside 2015-01-01 .. today+3y, and a breach of the summary size caps the
Development and Validation summary panels are laid out against.

Schema v3 (2026-09-03): `classification` and `frequency` are RECOMMENDED (warn when absent).
classification.class must be model|tool and subtype one of ml|structural|rule|calculator|data|
report (errors); the declared class is checked against the T1-T3 tests (warn); an override
must carry class/by/date/why. A tool (unless review_as_model) may declare
validation = {"status": "n/a", "note": "..."}; a production model with n/a validation is an error.
"""
import json, os, re, sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
DATE_MIN = "2015-01-01"


def _max_date():
    t = date.today()
    return t.replace(year=t.year + 3).isoformat()


# key path -> expected python type. A tuple path walks nested dicts.
REQUIRED = [
    ("id", str), ("name", str), ("category", str), ("status", str), ("owner", str),
    ("version", str), ("materiality", dict), ("complexity", dict),
    ("materiality.rating", str), ("complexity.rating", str),
    ("development", dict), ("validation", dict),
]
RECOMMENDED = [("slug", str), ("created", str), ("cadence", dict), ("links", dict),
               ("data_sources", list), ("versions", list), ("summary", dict),
               ("classification", dict), ("frequency", dict)]          # schema v3
# schema v3 vocabularies (policy.json `classification_test`)
CLASS_SUBTYPES = {"model": ["ml", "structural", "rule"], "tool": ["calculator", "data", "report"]}
CLASS_TESTS = ("estimates_unknown", "theory_assumptions", "decision_use")
SCORING_VALUES = ["intraday", "daily", "nightly", "weekly", "monthly", "quarterly", "on-demand", "n/a"]
RETRAIN_VALUES = ["monthly", "quarterly", "semi-annual", "annual"]
STATUS_KINDS = ("production", "research", "context-only", "retired", "other")
DATE_FIELDS = ["created", "cadence.last_retrain", "cadence.last_validation", "validation.date"]
# summary size caps — the panels are laid out against these, so a breach is an error
CAPS = {"development.summary.verdict": ("len", 240),
        "development.summary.evidence": ("range", 3, 6),
        "development.summary.caveats": ("max", 2),
        "validation.summary.top_findings": ("max", 3),
        "validation.summary.verdict": ("len", 240),
        "summary.problem": ("len", 240), "summary.method": ("len", 200),
        # schema v3.1: compact inventory-row fields (optional; capped only when present)
        "summary.method_name": ("len", 32),
        "summary.inputs_short": ("len", 48),
        "summary.output_short": ("len", 48)}


def _get(card, path):
    o = card
    for k in path.split("."):
        if not isinstance(o, dict) or k not in o: return None, False
        o = o[k]
    return o, True


def _ptr(path, *extra):
    return "/" + "/".join(list(path.split(".")) + [str(e) for e in extra])


def _iss(out, sev, ptr, msg):
    out.append({"path": ptr, "severity": sev, "msg": msg})


def _check_date(out, ptr, val, sev="error"):
    s = str(val)
    if len(s) < 10 or s[4] != "-" or s[7] != "-":
        return _iss(out, sev, ptr, f"date is not ISO YYYY-MM-DD: {val!r}")
    try:
        date.fromisoformat(s[:10])
    except ValueError:
        return _iss(out, sev, ptr, f"date is not a real calendar date: {val!r}")
    if not (DATE_MIN <= s[:10] <= _max_date()):
        _iss(out, sev, ptr, f"date {s[:10]} is outside {DATE_MIN}..{_max_date()}")


def _check_path(out, root, ptr, rel, sev="error", kind="artifact"):
    if not isinstance(rel, str) or not rel.strip():
        return _iss(out, sev, ptr, f"{kind} path is empty")
    p = rel if os.path.isabs(rel) else os.path.join(root, rel)
    if not os.path.exists(p):
        _iss(out, sev, ptr, f"{kind} path does not exist: {rel}")
    elif os.path.getsize(p) == 0:
        _iss(out, "warn", ptr, f"{kind} file is empty: {rel}")


def status_kind(status):
    """Free-text `status` -> production | research | context-only | retired | other (schema v3), so
    the inventory can colour it. Retired and context-only are matched before production."""
    s = str(status or "").lower()
    if any(k in s for k in ("retire", "decommission", "archiv", "deprecat", "sunset")): return "retired"
    if any(k in s for k in ("context", "informational", "reference-only")): return "context-only"
    if any(k in s for k in ("prod", "live", "monitoring", "deployed", "steady")): return "production"
    if any(k in s for k in ("research", "develop", "dev", "validated", "candidate", "experiment",
                             "prototype", "backtest", "challenger", "draft", "pilot", "paper")): return "research"
    return "other"


def _effective_class(card):
    """override > declared class > id prefix — the same precedence the engine applies."""
    c = card.get("classification") if isinstance(card.get("classification"), dict) else {}
    ov = c.get("override") if isinstance(c.get("override"), dict) else {}
    if ov.get("class") in CLASS_SUBTYPES: return ov["class"]
    if c.get("class") in CLASS_SUBTYPES: return c["class"]
    return "tool" if str(card.get("id") or "").startswith("T-") else "model"


def _check_classification(out, card):
    c = card.get("classification")
    if c is None: return                                   # RECOMMENDED already warned
    if not isinstance(c, dict): return _iss(out, "error", "/classification", "must be an object")
    allowed = [s for v in CLASS_SUBTYPES.values() for s in v]
    if "class" in c and c["class"] not in CLASS_SUBTYPES:
        _iss(out, "error", "/classification/class", f"{c['class']!r} is not one of {list(CLASS_SUBTYPES)}")
    if "subtype" in c and c["subtype"] not in allowed:
        _iss(out, "error", "/classification/subtype", f"{c['subtype']!r} is not one of {allowed}")
    tests = c.get("tests")
    if tests is not None and not isinstance(tests, dict):
        _iss(out, "error", "/classification/tests", "must be an object of test -> bool")
    tests = tests if isinstance(tests, dict) else {}
    for k in CLASS_TESTS + ("fitted_to_data",):
        if k not in tests:
            _iss(out, "warn", f"/classification/tests/{k}", "test not recorded — the class cannot be derived or checked")
        elif not isinstance(tests[k], bool):
            _iss(out, "error", f"/classification/tests/{k}", f"expected bool, got {type(tests[k]).__name__}")
    if "complex" in tests and not isinstance(tests["complex"], bool):
        _iss(out, "error", "/classification/tests/complex", "T0 must be a bool when recorded")
    core = [tests.get(k) for k in CLASS_TESTS]
    ov = c.get("override")
    if all(isinstance(v, bool) for v in core):
        test_class = "tool" if tests.get("complex") is False else ("model" if all(core) else "tool")
        if c.get("class") in CLASS_SUBTYPES and c["class"] != test_class and not (isinstance(ov, dict) and ov.get("class")):
            _iss(out, "warn", "/classification/class",
                 f"declared {c['class']!r} but the T0-T3 tests imply {test_class!r} — record an override or fix the tests")
        if tests.get("fitted_to_data") is True and tests.get("theory_assumptions") is False:
            _iss(out, "warn", "/classification/tests/theory_assumptions", "fitted_to_data = true forces T2 (theory_assumptions) = true")
    if ov is not None:
        if not isinstance(ov, dict) or ov.get("class") not in CLASS_SUBTYPES:
            _iss(out, "error", "/classification/override", "override needs {class: model|tool, by, date, why}")
        else:
            for k in ("by", "why"):
                if not ov.get(k): _iss(out, "warn", f"/classification/override/{k}", f"override without a recorded {k}")
            if ov.get("date"): _check_date(out, "/classification/override/date", ov["date"])
            else: _iss(out, "warn", "/classification/override/date", "override without a date")
    eff = _effective_class(card)
    if c.get("subtype") in allowed and c["subtype"] not in CLASS_SUBTYPES[eff]:
        _iss(out, "warn", "/classification/subtype", f"{c['subtype']!r} is a {'tool' if eff == 'model' else 'model'} subtype on a {eff}")
    if not c.get("rationale"):
        _iss(out, "warn", "/classification/rationale", "no rationale — say which test passes or fails")
    elif len(str(c["rationale"])) > 240:
        _iss(out, "error", "/classification/rationale", f"{len(str(c['rationale']))} chars exceeds the 240-char cap")
    if "feeds" in c and not isinstance(c["feeds"], list):
        _iss(out, "error", "/classification/feeds", "feeds must be a list of model ids")
    cid = str(card.get("id") or "")
    want = "T-" if eff == "tool" else "M-"
    if cid and not cid.startswith(want):
        _iss(out, "warn", "/id", f"class {eff!r} but id {cid!r} does not start with {want!r} (policy: models M-###, tools T-###)")


def _check_frequency(out, card):
    f = card.get("frequency")
    if f is None: return
    if not isinstance(f, dict): return _iss(out, "error", "/frequency", "must be an object")
    sc = f.get("scoring")
    if not sc:
        _iss(out, "warn", "/frequency/scoring", "not stated — the engine never invents it; the inventory shows the retrain part only")
    elif str(sc).lower() not in SCORING_VALUES:
        _iss(out, "warn", "/frequency/scoring", f"{sc!r} is not one of {SCORING_VALUES}")
    rt = f.get("retrain")
    if rt and str(rt).lower() not in RETRAIN_VALUES and not str(rt).lower().startswith("n/a"):
        _iss(out, "warn", "/frequency/retrain", f"{rt!r} is not one of {RETRAIN_VALUES} or 'n/a (…)'")
    rv = f.get("revalidation")
    if rv and not re.fullmatch(r"\d+m", str(rv)):
        _iss(out, "warn", "/frequency/revalidation", f"{rv!r} should look like '12m'")


def _check_validation_scope(out, card):
    """Tools are reviewed, not validated: validation = {"status": "n/a", "note": ...} is accepted
    for class=tool without review_as_model. A model with n/a validation: error when its status
    is production (policy §5), warn otherwise."""
    val = card.get("validation") if isinstance(card.get("validation"), dict) else {}
    na = str(val.get("status") or "").lower() == "n/a"
    eff = _effective_class(card)
    c = card.get("classification") if isinstance(card.get("classification"), dict) else {}
    if na:
        if eff == "model" or c.get("review_as_model"):
            sev = "error" if status_kind(card.get("status")) == "production" else "warn"
            _iss(out, sev, "/validation/status", "n/a is only accepted for a tool without review_as_model — "
                 "a model needs a validation (rating, date, reliance) before production use")
        if not val.get("note"):
            _iss(out, "warn", "/validation/note", "say how the tool is reviewed instead (reference set, reconciliation, owner)")
    elif eff == "model" or c.get("review_as_model"):
        for k in ("rating", "date"):
            if not val.get(k): _iss(out, "warn", f"/validation/{k}", "missing — the inventory shows it as unrated / undated")


def validate_card(card, root, policy=None):
    """Return [{path, severity, msg}]. `root` is the model repo the card's relative paths
    resolve against. Never raises: a card this function cannot read is itself an issue."""
    out = []
    if not isinstance(card, dict):
        _iss(out, "error", "/", "card is not a JSON object")
        return out
    policy = policy or {}

    for path, typ in REQUIRED:
        v, ok = _get(card, path)
        if not ok or v in (None, "", [], {}):
            _iss(out, "error", _ptr(path), "required key is missing or empty")
        elif not isinstance(v, typ):
            _iss(out, "error", _ptr(path), f"expected {typ.__name__}, got {type(v).__name__}")
    for path, typ in RECOMMENDED:
        v, ok = _get(card, path)
        if not ok or v in (None, "", [], {}):
            _iss(out, "warn", _ptr(path), "recommended key is missing — the panel falls back to derived values")

    for lvl_key, path in (("materiality_levels", "materiality.rating"),
                          ("complexity_levels", "complexity.rating")):
        levels = policy.get(lvl_key)
        v, ok = _get(card, path)
        if ok and levels and v not in levels:
            _iss(out, "error", _ptr(path), f"{v!r} is not one of {levels} — the tier would silently default")

    for path in DATE_FIELDS:
        v, ok = _get(card, path)
        if ok and v: _check_date(out, _ptr(path), v)
    for i, ver in enumerate(card.get("versions") or []):
        if isinstance(ver, dict):
            if not ver.get("v"): _iss(out, "error", f"/versions/{i}/v", "version entry has no version id")
            if ver.get("date"): _check_date(out, f"/versions/{i}/date", ver["date"])

    for k, rel in (card.get("artifacts") or {}).items():
        _check_path(out, root, f"/artifacts/{k}", rel, kind="artifact")
    panels = card.get("panels")
    if panels is not None and not isinstance(panels, dict):
        _iss(out, "error", "/panels", f"panels must be an object of id -> path, got {type(panels).__name__}")
    else:
        for k, rel in (panels or {}).items():
            _check_path(out, root, f"/panels/{k}", rel, kind="panel")
    for i, s in enumerate(card.get("monitoring_series") or []):
        if not isinstance(s, dict) or not s.get("file"):
            _iss(out, "error", f"/monitoring_series/{i}/file", "series has no file")
        else:
            _check_path(out, root, f"/monitoring_series/{i}/file", s["file"], kind="monitoring series")
        if isinstance(s, dict) and not s.get("key"):
            _iss(out, "warn", f"/monitoring_series/{i}/key", "series has no key path into the file")
    o = card.get("outputs") or {}
    if o.get("source"):
        sev = "warn" if o.get("fallback") else "error"
        _check_path(out, root, "/outputs/source", o["source"], sev=sev, kind="outputs source")
    for d in (card.get("derived") or {}).values():
        for i, e in enumerate(d if isinstance(d, list) else []):
            if isinstance(e, dict) and e.get("file"):
                _check_path(out, root, f"/derived/{i}/file", e["file"], kind="derived artifact")

    for path, cap in CAPS.items():
        v, ok = _get(card, path)
        if not ok or v is None: continue
        if cap[0] == "len" and isinstance(v, str) and len(v) > cap[1]:
            _iss(out, "error", _ptr(path), f"{len(v)} chars exceeds the {cap[1]}-char panel cap")
        if cap[0] == "max" and isinstance(v, list) and len(v) > cap[1]:
            _iss(out, "error", _ptr(path), f"{len(v)} items exceeds the cap of {cap[1]}")
        if cap[0] == "range" and isinstance(v, list) and not (cap[1] <= len(v) <= cap[2]):
            _iss(out, "error", _ptr(path), f"{len(v)} items is outside the {cap[1]}-{cap[2]} tile range")
    for i, e in enumerate((_get(card, "development.summary.evidence")[0] or []) if
                          isinstance(_get(card, "development.summary.evidence")[0], list) else []):
        if not isinstance(e, dict) or not e.get("label") or e.get("value") in (None, ""):
            _iss(out, "error", f"/development/summary/evidence/{i}", "evidence tile needs a label and a value")
        elif not e.get("vs"):
            _iss(out, "warn", f"/development/summary/evidence/{i}/vs",
                 "no comparison — a metric without its benchmark is not evidence")
    for k in ("may_use", "must_not"):
        v, ok = _get(card, f"validation.summary.{k}")
        if ok and not v:
            _iss(out, "warn", f"/validation/summary/{k}", "empty — the use decision is the point of the summary")
    # schema v3
    _check_classification(out, card)
    _check_frequency(out, card)
    _check_validation_scope(out, card)
    if "components" in card and not isinstance(card["components"], list):
        _iss(out, "error", "/components", "components must be a list")
    if card.get("outputs") is None and not card.get("outputs_note"):
        _iss(out, "warn", "/outputs_note", "no outputs and no outputs_note — the Outputs view will say "
             "'This entry publishes no ranked list.'")
    return out


def load_and_validate(card_path, policy=None):
    root = os.path.dirname(os.path.abspath(card_path))
    if not os.path.exists(card_path):
        return None, [{"path": "/", "severity": "error", "msg": f"card not found: {card_path}"}]
    try:
        card = json.load(open(card_path))
    except Exception as e:
        return None, [{"path": "/", "severity": "error", "msg": f"card is not valid JSON: {e}"}]
    return card, validate_card(card, root, policy)


def main(argv):
    if len(argv) != 2:
        print("usage: validate_card.py <MODEL_CARD.json>", file=sys.stderr); return 2
    pol = {}
    pp = os.path.join(HERE, "policy.json")
    if os.path.exists(pp):
        try: pol = json.load(open(pp))
        except Exception: pass
    card, issues = load_and_validate(argv[1], pol)
    for i in sorted(issues, key=lambda x: (x["severity"] != "error", x["path"])):
        print(f"{i['severity']:<5}  {i['path']:<44}  {i['msg']}")
    n_err = sum(i["severity"] == "error" for i in issues)
    n_warn = len(issues) - n_err
    name = (card or {}).get("id") or os.path.basename(argv[1])
    print(f"{name}: {n_err} error(s), {n_warn} warning(s)")
    return 1 if n_err else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
