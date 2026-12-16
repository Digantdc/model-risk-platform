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

Schema v4 (2026-10-07) — the metric standard: perf_class, horizon_sessions, benchmark, target_return,
summary.features, development.period and development.performance.standard are OPTIONAL (absent = not
declared, no issue). When present they are checked against policy.json `metric_standard` (class
vocabulary, the key vocabulary of the declared class, units, a whole-number horizon, YYYY-MM→YYYY-MM
periods — "not stated" on any class, "n/a" for train/test on a tool) and every finding is a WARNING
in this wave. The engine drops a row whose key is not in its class vocabulary.

Policy 1.5 (2026-10-26, decision D-001) — the structural materiality discount. materiality_discount()
below is the ONE implementation (engine_models.py tiers on its rating): a structural model, or a tool
reviewed as a model, that declares classification.fitted_parameters = "none" and
materiality.human_reviewed = true drops High → Medium (policy.json `materiality_discount`). The new card
fields are checked as warnings (materiality.base_rating outside the levels is an error, like rating), and
a card whose materiality.rating disagrees with the derived rating gets a warning — the tier uses the derived one.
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


# ---------------- policy 1.5 (2026-10-26, D-001): structural materiality discount ----------------
FITTED_PARAMETERS = ("none", "fitted")
_DISCOUNT_FIELDS = (("classification", "fitted_parameters"), ("classification", "frozen_choices"),
                    ("materiality", "base_rating"), ("materiality", "human_reviewed"))


def materiality_discount(card, policy=None):
    """The effective materiality rating under policy.json `materiality_discount` (pure, no I/O).

    Returns {rating, base_rating, declared_rating, agrees, engaged, discount}. `rating` is what the tier
    uses: the discount's `to` when every check passes, else base_rating (= materiality.rating when the
    card declares no base_rating). `engaged` = the card declares at least one of the discount fields;
    `discount` = {id, label, policy, applied, from, to, checks} (None when the policy has no discount)."""
    policy = policy or {}
    mat = card.get("materiality") if isinstance(card.get("materiality"), dict) else {}
    c = card.get("classification") if isinstance(card.get("classification"), dict) else {}
    declared = mat.get("rating")
    base = mat.get("base_rating") or declared
    engaged = any(k in (card.get(sec) if isinstance(card.get(sec), dict) else {}) for sec, k in _DISCOUNT_FIELDS)
    d = policy.get("materiality_discount") if isinstance(policy.get("materiality_discount"), dict) else None
    if not d:
        return {"rating": base, "base_rating": base, "declared_rating": declared, "agrees": declared == base,
                "engaged": engaged, "discount": None}
    el = d.get("eligible") or {}
    eff = _effective_class(card)
    checks = {
        "method": bool((eff == "model" and c.get("subtype") in (el.get("model_subtypes") or [])) or
                       (eff == "tool" and el.get("tool_review_as_model") and c.get("review_as_model") is True)),
        "fitted_parameters_none": c.get("fitted_parameters") == el.get("fitted_parameters", "none"),
        "human_reviewed": (mat.get("human_reviewed") is True) if el.get("human_reviewed", True) else True,
        "base_is_" + str(d.get("from", "High")).lower(): base == d.get("from", "High"),
    }
    applied = all(checks.values())
    rating = d.get("to", "Medium") if applied else base
    return {"rating": rating, "base_rating": base, "declared_rating": declared, "agrees": declared == rating,
            "engaged": engaged,
            "discount": {"id": d.get("id"), "label": d.get("label"), "policy": policy.get("version"),
                         "applied": applied, "from": base, "to": rating, "checks": checks}}


def _check_materiality_discount(out, card, policy):
    c = card.get("classification") if isinstance(card.get("classification"), dict) else {}
    mat = card.get("materiality") if isinstance(card.get("materiality"), dict) else {}
    fp = c.get("fitted_parameters")
    tests = c.get("tests") if isinstance(c.get("tests"), dict) else {}
    if "fitted_parameters" in c:
        if fp not in FITTED_PARAMETERS:
            _iss(out, "warn", "/classification/fitted_parameters", f"{fp!r} is not one of {list(FITTED_PARAMETERS)}")
        elif fp == "none" and c.get("subtype") == "ml":
            _iss(out, "warn", "/classification/fitted_parameters", "'none' on an 'ml' subtype — an ML/Stat model fits coefficients")
        elif fp == "none" and c.get("subtype") == "rule" and tests.get("fitted_to_data") is True:
            _iss(out, "warn", "/classification/fitted_parameters",
                 "'none' on a rule fitted to data — a data-tuned threshold is a fitted parameter, never a frozen choice (rule b)")
        elif fp == "none" and tests.get("fitted_to_data") is True and not c.get("frozen_choices"):
            _iss(out, "warn", "/classification/frozen_choices",
                 "fitted_to_data = true beside fitted_parameters = 'none' — list the frozen data-selected choices")
        elif fp == "fitted" and tests.get("fitted_to_data") is False:
            _iss(out, "warn", "/classification/tests/fitted_to_data", "fitted_parameters = 'fitted' but fitted_to_data = false")
    fc = c.get("frozen_choices")
    if fc is not None and not (isinstance(fc, list) and all(isinstance(x, str) and x.strip() for x in fc)):
        _iss(out, "warn", "/classification/frozen_choices", "must be a list of non-empty strings")
    if "human_reviewed" in mat and not isinstance(mat["human_reviewed"], bool):
        _iss(out, "warn", "/materiality/human_reviewed", f"expected bool, got {type(mat['human_reviewed']).__name__}")
    r = materiality_discount(card, policy)
    if mat.get("rating") is not None and not r["agrees"]:
        why = "structural discount applies" if (r["discount"] or {}).get("applied") else "no discount applies"
        _iss(out, "warn", "/materiality/rating",
             f"{mat.get('rating')!r} disagrees with the policy-derived {r['rating']!r} ({why}) — the tier uses {r['rating']!r}")


# ---------------- schema v4 (2026-10-07): the metric standard ----------------
# The vocabulary lives in policy.json `metric_standard` (one source; engine_models.py reads the same
# object). Every check below is a WARNING in this wave: a malformed new field never blocks a card.
PERIOD_RX = re.compile(r"^\d{4}(?:-\d{2})?\s*(?:\u2192|->)\s*\d{4}(?:-\d{2})?$")   # YYYY-MM→YYYY-MM (a year alone is accepted)
_MS = {}


def metric_standard(policy=None):
    """policy["metric_standard"] when the caller's policy carries it, else the block in the policy.json
    beside this script, else {} (the new fields are then only type-checked)."""
    ms = policy.get("metric_standard") if isinstance(policy, dict) else None
    if isinstance(ms, dict) and isinstance(ms.get("classes"), dict):
        return ms
    if "file" not in _MS:
        try:
            _MS["file"] = json.load(open(os.path.join(HERE, "policy.json"))).get("metric_standard") or {}
        except Exception:
            _MS["file"] = {}
    return _MS["file"]


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def _check_metric_standard(out, card, policy):
    """schema v4 fields, checked only when present; every issue is a warning."""
    ms = metric_standard(policy)
    classes = ms.get("classes") or {}
    units = ms.get("units") or []
    W = "warn"
    pc = None
    if "perf_class" in card:
        raw = card["perf_class"]
        pc = raw.strip().lower() if isinstance(raw, str) else None
        if pc not in classes:
            _iss(out, W, "/perf_class", f"{raw!r} is not one of {list(classes)} — the declared metrics cannot be checked")
            pc = None
    if "horizon_sessions" in card:
        h = card["horizon_sessions"]
        if h is not None and not (isinstance(h, int) and not isinstance(h, bool) and h >= 1):
            _iss(out, W, "/horizon_sessions", f"{h!r} is not a whole number of trading sessions >= 1 (null = no forward claim)")
    if "benchmark" in card:
        b = card["benchmark"]
        if b is not None and not (isinstance(b, str) and b.strip()):
            _iss(out, W, "/benchmark", "must be a non-empty label or null")
    if "target_return" in card:
        t = card["target_return"]
        if t is not None and not (_is_num(t) and t > 0):
            _iss(out, W, "/target_return", f"{t!r} must be a positive fraction (1.5 = +150%) or null")
        elif _is_num(t) and t > 10:
            _iss(out, W, "/target_return", f"{t} reads as a percent — write a fraction (1.5 = +150%)")
    feats, ok = _get(card, "summary.features")
    if ok:
        cap_n, cap_c = int(ms.get("max_features") or 5), int(ms.get("feature_chars") or 40)
        if not isinstance(feats, list):
            _iss(out, W, "/summary/features", "must be a list of short strings")
        else:
            if len(feats) > cap_n:
                _iss(out, W, "/summary/features", f"{len(feats)} items exceeds the cap of {cap_n} (the engine keeps the first {cap_n})")
            for i, f in enumerate(feats):
                if not isinstance(f, str) or not f.strip():
                    _iss(out, W, f"/summary/features/{i}", "must be a non-empty string")
                elif len(f) > cap_c:
                    _iss(out, W, f"/summary/features/{i}", f"{len(f)} chars exceeds the {cap_c}-char chip cap")
    per, ok = _get(card, "development.period")
    if ok:
        if not isinstance(per, dict):
            _iss(out, W, "/development/period", "must be an object {train, test, oos, as_of}")
        else:
            for k in ("train", "test"):
                v = per.get(k)
                fine = isinstance(v, str) and (PERIOD_RX.match(v.strip()) or v.strip().lower() == "not stated"
                                               or (pc == "tool" and v.strip().lower() == "n/a"))
                if k not in per:
                    _iss(out, W, f"/development/period/{k}", "missing — write YYYY-MM→YYYY-MM or \"not stated\"")
                elif not fine:
                    _iss(out, W, f"/development/period/{k}", f"{v!r} is not YYYY-MM→YYYY-MM or \"not stated\""
                         + (" (or \"n/a\" on a tool)" if pc == "tool" else ""))
            if "oos" in per and not (isinstance(per["oos"], str) and per["oos"].strip()):
                _iss(out, W, "/development/period/oos", "must be a short label (walk-forward yearly | holdout | none)")
            if per.get("as_of"):
                _check_date(out, "/development/period/as_of", per["as_of"], sev=W)
    rows, ok = _get(card, "development.performance.standard")
    if not ok:
        return
    ptr = "/development/performance/standard"
    if not isinstance(rows, list):
        return _iss(out, W, ptr, "must be a list of metric rows (the first row is the primary metric)")
    if rows and "perf_class" not in card:
        _iss(out, W, ptr, "rows declared without perf_class — their keys cannot be checked and the engine shows none")
    elif rows and pc == "tool":
        _iss(out, W, ptr, "a tool declares no metrics (standard = [])")
    cap = int(ms.get("max_rows") or 5)
    if len(rows) > cap:
        _iss(out, W, ptr, f"{len(rows)} rows exceeds the cap of {cap} (the engine keeps the first {cap})")
    keys = (classes.get(pc) or {}).get("keys") if pc and pc != "tool" else None
    seen = set()
    for i, r in enumerate(rows):
        p = f"{ptr}/{i}"
        if not isinstance(r, dict):
            _iss(out, W, p, "row must be an object")
            continue
        k = r.get("key")
        if keys is not None and k not in keys:
            _iss(out, W, f"{p}/key", f"{k!r} is not a {pc} key {keys} — dropped by the engine")
        elif k in seen:
            _iss(out, W, f"{p}/key", f"{k!r} repeats an earlier row — dropped by the engine")
        seen.add(k)
        v, meas = r.get("value"), r.get("measurable")
        if v is not None and not _is_num(v):
            _iss(out, W, f"{p}/value", f"{v!r} must be a number or null")
        if "measurable" not in r:
            _iss(out, W, f"{p}/measurable", "not stated — the engine takes it from whether a value is given")
        elif not isinstance(meas, bool):
            _iss(out, W, f"{p}/measurable", "must be true or false")
        if meas is False or (meas is None and v is None):
            if not (isinstance(r.get("reason"), str) and r["reason"].strip()):
                _iss(out, W, f"{p}/reason", "a row that is not measurable needs its reason")
            if meas is False and v is not None:
                _iss(out, W, f"{p}/value", "measurable is false but a value is given — the engine shows null")
        else:
            if meas is True and v is None:
                _iss(out, W, f"{p}/value", "measurable is true but the value is null")
            if not (isinstance(r.get("source"), str) and r["source"].strip()):
                _iss(out, W, f"{p}/source", "no source — name the development/validation document the number comes from")
        if r.get("unit") is not None and r["unit"] not in units:
            _iss(out, W, f"{p}/unit", f"{r['unit']!r} is not one of {units}")
        ci = r.get("ci")
        if ci is not None and not (isinstance(ci, list) and len(ci) == 2 and all(_is_num(x) for x in ci) and ci[0] <= ci[1]):
            _iss(out, W, f"{p}/ci", "must be [lo, hi] with lo <= hi, or null")
        vs = r.get("vs")
        if vs is not None and not (_is_num(vs) or (isinstance(vs, str) and vs.strip())):
            _iss(out, W, f"{p}/vs", "must be a number, a short label or null")
        for k2 in ("window", "source", "reason"):
            if r.get(k2) is not None and not isinstance(r.get(k2), str):
                _iss(out, W, f"{p}/{k2}", "must be a string")


MATERIALITY_RULINGS = ("material", "not material")
OUTCOME_SOURCES = ("forward_h", "file", "none")
FLOOR_KINDS = ("validated", "benchmark", "card_rule")


def _check_version_materiality(out, i, ver):
    """REVAL-2 L6 (2026-12-16): versions[].materiality = {ruling, reason, by, date}. The Hub's "Changed since
    validation" rule reads it: "not material" closes the row; "material" keeps it open until a validation dated on or
    after the version. A half-filled ruling is an error, because the Hub would otherwise read it as no ruling."""
    mt = ver.get("materiality")
    if mt is None:
        return
    p = f"/versions/{i}/materiality"
    if not isinstance(mt, dict):
        return _iss(out, "error", p, "materiality must be an object {ruling, reason, by, date}")
    if mt.get("ruling") not in MATERIALITY_RULINGS:
        _iss(out, "error", p + "/ruling", f"ruling {mt.get('ruling')!r} is not one of {list(MATERIALITY_RULINGS)}")
    for k in ("reason", "by"):
        if not str(mt.get(k) or "").strip():
            _iss(out, "error", f"{p}/{k}", "required for a materiality ruling")
    if not mt.get("date"):
        _iss(out, "error", p + "/date", "required for a materiality ruling")
    else:
        _check_date(out, p + "/date", mt["date"])
        if ver.get("date") and str(mt["date"])[:10] < str(ver["date"])[:10]:
            _iss(out, "error", p + "/date", "ruling is dated before the version it rules on")


def _check_monitoring_outcome(out, card):
    """REVAL-2 L6: monitoring_outcome = the claim-matched outcome check the engine evaluates as outcome_floor."""
    mo = card.get("monitoring_outcome")
    if mo is None:
        return
    if not isinstance(mo, dict):
        return _iss(out, "error", "/monitoring_outcome", "must be an object")
    src = mo.get("source")
    if src not in OUTCOME_SOURCES:
        _iss(out, "error", "/monitoring_outcome/source", f"{src!r} is not one of {list(OUTCOME_SOURCES)}")
    for k in ("claim", "metric"):
        if not str(mo.get(k) or "").strip():
            _iss(out, "error", f"/monitoring_outcome/{k}", "required: an outcome is scored on what the model claims")
    if src == "none":
        if not mo.get("not_measurable_until"):
            _iss(out, "error", "/monitoring_outcome/not_measurable_until", "source none needs the date it becomes measurable")
        else:
            _check_date(out, "/monitoring_outcome/not_measurable_until", mo["not_measurable_until"])
        if not str(mo.get("reason") or "").strip():
            _iss(out, "error", "/monitoring_outcome/reason", "source none needs the reason")
    elif src in ("forward_h", "file"):
        if mo.get("floor") is None:
            _iss(out, "error", "/monitoring_outcome/floor", "a monitored outcome needs a floor fixed beforehand")
        if mo.get("floor_kind") not in FLOOR_KINDS:
            _iss(out, "error", "/monitoring_outcome/floor_kind", f"{mo.get('floor_kind')!r} is not one of {list(FLOOR_KINDS)}")
        if not str(mo.get("floor_source") or "").strip():
            _iss(out, "error", "/monitoring_outcome/floor_source", "write down where the floor comes from")
        if src == "forward_h" and not card.get("horizon_sessions"):
            _iss(out, "error", "/monitoring_outcome/source", "forward_h needs the card's horizon_sessions")
    if mo.get("registered"):
        _check_date(out, "/monitoring_outcome/registered", mo["registered"])


def _check_retrain_evidence(out, card):
    ev = (card.get("cadence") or {}).get("retrain_evidence")
    if ev is not None and (not isinstance(ev, dict) or not ev.get("file")):
        _iss(out, "error", "/cadence/retrain_evidence", "must be an object with at least a file")
    elif isinstance(ev, dict) and ev.get("format", "jsonl") not in ("jsonl", "json"):
        _iss(out, "error", "/cadence/retrain_evidence/format", "format must be jsonl or json")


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
                          ("materiality_levels", "materiality.base_rating"),      # policy 1.5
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
            _check_version_materiality(out, i, ver)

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
    _check_materiality_discount(out, card, policy)      # policy 1.5 (D-001)
    if "components" in card and not isinstance(card["components"], list):
        _iss(out, "error", "/components", "components must be a list")
    if card.get("outputs") is None and not card.get("outputs_note"):
        _iss(out, "warn", "/outputs_note", "no outputs and no outputs_note — the Outputs view will say "
             "'This entry publishes no ranked list.'")
    _check_metric_standard(out, card, policy)          # schema v4: warnings only, and only for fields present
    _check_monitoring_outcome(out, card)               # REVAL-2 L6
    _check_retrain_evidence(out, card)                 # REVAL-2 L6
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
