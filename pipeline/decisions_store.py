#!/usr/bin/env python3
"""decisions_store.py — the one writer of pipeline/decisions.json (the owner decision log).

WHY (2026-10-26). The Model Hub showed open decisions as read-only cards; the owner had to
answer in chat and someone hand-edited the JSON. Now the hub's Approve / Reject buttons, the
`bin/cockpit decide` command and the build lanes that carry decisions out all write through
this module, so the log has one format and one history.

A decision moves through two separate questions:

  1. the CALL      status open → decided
                   verdict  approved  the recommended option was taken
                            other     a different listed option was taken
                            rejected  the recommendation was declined; nothing changes
  2. the ACTION    what approving it commits someone to do
                   state    todo → doing → waiting (on a dated condition) → done
                            none  (nothing to do: a rejection)

`decision` stays a one-line string, because older readers (build_mrm_hub.changes, the v5
views) print it. Every write appends to `history`, so an undo leaves a trace.

Writes take an exclusive lock (decisions.json.lock) and replace the file atomically, so the
local server and several lanes can write at once without losing an update.

CLI
  python3 decisions_store.py list [--open]
  python3 decisions_store.py show D-001
  python3 decisions_store.py decide D-001 approve|reject|option N [--note "..."] [--via chat|hub|cli]
  python3 decisions_store.py reopen D-001 [--force]
  python3 decisions_store.py add new_decisions.json          (one object or a list; next free D-ids)
  python3 decisions_store.py action D-001 todo|doing|waiting|done|none [--summary ...] [--evidence ...] [--until ...]

Each write then refreshes the dashboard's copy (sp500-dashboard/pipeline/decisions_sync.py)
when that checkout sits next to this repo; --no-sync skips it.
"""
import argparse
import fcntl
import json
import os
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.environ.get("MRM_DECISIONS", os.path.join(HERE, "decisions.json"))
SGT = timezone(timedelta(hours=8))
VERDICTS = ("approved", "other", "rejected")
ACTION_STATES = ("todo", "doing", "waiting", "done", "none")
VIAS = ("hub", "chat", "cli", "lane")


class DecisionError(ValueError):
    """A request the log cannot honour (unknown id, bad option, already decided)."""


def _now():
    return datetime.now(SGT)


@contextmanager
def _locked():
    with open(PATH + ".lock", "a+") as lk:
        fcntl.flock(lk.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk.fileno(), fcntl.LOCK_UN)


def load(path=None):
    with open(path or PATH) as f:
        return json.load(f)


def _save(doc):
    text = json.dumps(doc, indent=1, ensure_ascii=False) + "\n"
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, PATH)


def _find(doc, did):
    did = str(did or "").strip().upper()
    for x in doc.get("items") or []:
        if str(x.get("id", "")).upper() == did:
            return x
    raise DecisionError(f"no decision {did!r} in the log")


def _opt_text(x, n):
    opts = x.get("options") or []
    if not isinstance(n, int) or not 1 <= n <= len(opts):
        raise DecisionError(f"{x.get('id')}: option {n!r} is not one of 1..{len(opts)}")
    o = opts[n - 1]
    return o if isinstance(o, str) else str((o or {}).get("label") or (o or {}).get("text") or "")


def _event(x, **kw):
    x.setdefault("history", []).append({"at": _now().isoformat(timespec="seconds"), **kw})


def _mutate(did, fn):
    """Load, apply fn(item) under the lock, save; returns a copy of the item."""
    with _locked():
        doc = load()
        x = _find(doc, did)
        fn(x)
        doc["version"] = "1.1"
        _save(doc)
        return json.loads(json.dumps(x))


def decide(did, verdict, option=None, note="", via="hub"):
    """verdict: 'approve' (take the recommended option), 'reject' (decline it, nothing changes)
    or 'option' with option=N (take listed option N)."""
    verdict = str(verdict or "").lower()
    if via not in VIAS:
        raise DecisionError(f"via must be one of {VIAS}")
    note = str(note or "").strip()[:500]

    def fn(x):
        if x.get("status") != "open":
            raise DecisionError(f"{x['id']} is already decided ({x.get('verdict') or x.get('status')}); reopen it first")
        rec = x.get("recommended_option")
        if verdict == "approve":
            if not isinstance(rec, int):
                raise DecisionError(f"{x['id']} names no recommended_option; choose an option instead")
            n, v = rec, "approved"
        elif verdict == "option":
            n = int(option) if option is not None else None
            v = "approved" if n == rec else "other"
        elif verdict == "reject":
            n, v = None, "rejected"
        else:
            raise DecisionError("verdict must be approve, reject or option")
        today = _now().date().isoformat()
        x["status"] = "decided"
        x["verdict"] = v
        x["chosen_option"] = n
        x["decided"] = today
        x["decided_via"] = via
        x["note"] = note or None
        if v == "rejected":
            x["decision"] = "Rejected the recommendation; nothing changes" + (f" — {note}" if note else "")
            x["action"] = {"state": "none", "summary": None, "updated": today}
        else:
            text = _opt_text(x, n)
            x["decision"] = ("Approved: " if v == "approved" else f"Chose option {n}: ") + text
            x["action"] = {"state": "todo", "summary": text, "updated": today}
        _event(x, event=v, option=n, via=via, note=note or None)

    return _mutate(did, fn)


def reopen(did, via="hub", force=False):
    """Undo a call. Without force only while its action has not started (todo / none)."""
    def fn(x):
        if x.get("status") == "open":
            raise DecisionError(f"{x['id']} is already open")
        st = (x.get("action") or {}).get("state")
        if not force and st not in (None, "todo", "none"):
            raise DecisionError(f"{x['id']}: its action is '{st}' — work has started, so reopen needs --force")
        _event(x, event="reopened", via=via, was=x.get("verdict"), option=x.get("chosen_option"))
        x.update(status="open", verdict=None, chosen_option=None, decided=None, decided_via=None,
                 decision=None, note=None, action=None)

    return _mutate(did, fn)


def set_action(did, state, summary=None, evidence=None, until=None, via="lane"):
    state = str(state or "").lower()
    if state not in ACTION_STATES:
        raise DecisionError(f"state must be one of {ACTION_STATES}")

    def fn(x):
        if x.get("status") == "open":
            raise DecisionError(f"{x['id']} is still open — decide it before tracking its action")
        a = dict(x.get("action") or {})
        a["state"] = state
        if summary is not None:
            a["summary"] = str(summary).strip()[:400] or None
        if evidence is not None:
            a["evidence"] = str(evidence).strip()[:600] or None
        if until is not None:
            a["until"] = str(until).strip()[:200] or None
        elif state != "waiting":
            a.pop("until", None)
        a["updated"] = _now().date().isoformat()
        x["action"] = a
        _event(x, event="action", state=state, via=via)

    return _mutate(did, fn)


def add(model_id, title, question, options, recommendation, recommended_option, via="cli", source=None):
    """Log a new open decision with the next free D-id; returns the item."""
    opts = [str(o).strip() for o in (options or []) if str(o).strip()]
    if len(opts) < 2:
        raise DecisionError("a decision needs at least two options")
    if not isinstance(recommended_option, int) or not 1 <= recommended_option <= len(opts):
        raise DecisionError(f"recommended_option must be 1..{len(opts)}")
    for k, v in (("model_id", model_id), ("title", title), ("question", question), ("recommendation", recommendation)):
        if not str(v or "").strip():
            raise DecisionError(f"{k} is required")
    with _locked():
        doc = load()
        n = max([int(str(x.get("id", "D-0")).split("-")[-1] or 0) for x in doc.get("items") or []] + [0]) + 1
        x = {"id": f"D-{n:03d}", "model_id": model_id, "title": title.strip(), "question": question.strip(),
             "options": opts, "recommendation": recommendation.strip(), "recommended_option": recommended_option,
             "status": "open", "opened": _now().date().isoformat(), "decided": None, "decision": None}
        if source:
            x["source"] = source
        _event(x, event="opened", via=via, source=source)
        doc.setdefault("items", []).append(x)
        doc["version"] = "1.1"
        _save(doc)
        return json.loads(json.dumps(x))


def sync(quiet=False):
    """Refresh the dashboard's feed + hub summary when the sp500-dashboard checkout sits next door."""
    dash = os.environ.get("MRM_DASHBOARD", os.path.join(os.path.dirname(os.path.dirname(HERE)), "sp500-dashboard"))
    script = os.path.join(dash, "pipeline", "decisions_sync.py")
    if not os.path.exists(script):
        if not quiet:
            print(f"  [sync] skipped: {script} not found")
        return False
    r = subprocess.run([sys.executable, script], cwd=dash, capture_output=True, text=True)
    if not quiet:
        print("  [sync] " + (r.stdout.strip().splitlines() or ["(no output)"])[-1])
    if r.returncode:
        print(r.stderr.strip()[-600:], file=sys.stderr)
    return r.returncode == 0


def _fmt(x):
    a = x.get("action") or {}
    tail = f"  action={a.get('state')}" + (f" until {a['until']}" if a.get("until") else "") if a else ""
    st = x.get("verdict") or x.get("status")
    return f"{x.get('id')}  {x.get('model_id'):<6} {st:<9} {x.get('title', '')[:70]}{tail}"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Read and write the owner decision log (decisions.json).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--open", action="store_true")
    p = sub.add_parser("show"); p.add_argument("id")
    p = sub.add_parser("decide"); p.add_argument("id"); p.add_argument("verdict", choices=["approve", "reject", "option"])
    p.add_argument("option", nargs="?", type=int); p.add_argument("--note", default="")
    p.add_argument("--via", default="cli", choices=VIAS)
    p = sub.add_parser("reopen"); p.add_argument("id"); p.add_argument("--force", action="store_true")
    p.add_argument("--via", default="cli", choices=VIAS)
    p = sub.add_parser("add", help="log new decisions from a JSON file (one object or a list)")
    p.add_argument("json_file"); p.add_argument("--via", default="cli", choices=VIAS)
    p = sub.add_parser("action"); p.add_argument("id"); p.add_argument("state", choices=ACTION_STATES)
    p.add_argument("--summary"); p.add_argument("--evidence"); p.add_argument("--until")
    p.add_argument("--via", default="lane", choices=VIAS)
    for s in sub.choices.values():
        s.add_argument("--no-sync", action="store_true", help="do not refresh the dashboard copy")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "list":
            for x in load().get("items") or []:
                if not a.open or x.get("status") == "open":
                    print(_fmt(x))
            return 0
        if a.cmd == "show":
            print(json.dumps(_find(load(), a.id), indent=1, ensure_ascii=False))
            return 0
        if a.cmd == "decide":
            if a.verdict == "option" and a.option is None:
                raise DecisionError("decide ID option N — N is missing")
            x = decide(a.id, a.verdict, a.option, a.note, a.via)
        elif a.cmd == "add":
            spec = json.load(open(a.json_file))
            for s in (spec if isinstance(spec, list) else [spec]):
                x = add(s.get("model_id"), s.get("title"), s.get("question"), s.get("options"), s.get("recommendation"),
                        s.get("recommended_option"), a.via, s.get("source"))
                print(_fmt(x))
            if not a.no_sync:
                sync()
            return 0
        elif a.cmd == "reopen":
            x = reopen(a.id, a.via, a.force)
        else:
            x = set_action(a.id, a.state, a.summary, a.evidence, a.until, a.via)
    except DecisionError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    print(_fmt(x))
    if not a.no_sync:
        sync()
    return 0


if __name__ == "__main__":
    sys.exit(main())
