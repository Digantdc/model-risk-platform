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
"""
import json, os, sys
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
               ("data_sources", list), ("versions", list), ("summary", dict)]
DATE_FIELDS = ["created", "cadence.last_retrain", "cadence.last_validation", "validation.date"]
# summary size caps — the panels are laid out against these, so a breach is an error
CAPS = {"development.summary.verdict": ("len", 240),
        "development.summary.evidence": ("range", 3, 6),
        "development.summary.caveats": ("max", 2),
        "validation.summary.top_findings": ("max", 3),
        "validation.summary.verdict": ("len", 240),
        "summary.problem": ("len", 240), "summary.method": ("len", 200)}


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
