"""Pre-registration and the trial ledger.

Rule: a configuration is registered (spec hash + config + intended test window) BEFORE any OOS score
exists. The scorer refuses to grade an unregistered configuration, and counts every registered trial
(including M-022's existing results/trial_ledger.jsonl rows) into M for the deflated Sharpe.
"""
from __future__ import annotations
import hashlib, json, os, time

LEDGER = os.environ.get("HARNESS_LEDGER", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "harness_trial_ledger.jsonl"))


def _h(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def spec_hash(spec_path: str) -> str:
    return hashlib.sha256(open(spec_path, "rb").read()).hexdigest()[:16]


def register(model_id: str, config_name: str, config: dict, spec_path: str | None, test_window: str, ledger=LEDGER) -> dict:
    os.makedirs(os.path.dirname(ledger), exist_ok=True)
    row = {"model_id": model_id, "config": config_name, "cfg": config, "cfg_hash": _h(config),
           "spec_hash": spec_hash(spec_path) if spec_path else None, "test_window": test_window,
           "registered": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "status": "registered"}
    for r in read(ledger):
        if r["model_id"] == model_id and r["config"] == config_name and r["cfg_hash"] == row["cfg_hash"]:
            return r                                     # idempotent
    with open(ledger, "a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def read(ledger=LEDGER):
    if not os.path.exists(ledger):
        return []
    return [json.loads(l) for l in open(ledger) if l.strip()]


def is_registered(model_id: str, config_name: str, ledger=LEDGER) -> bool:
    return any(r["model_id"] == model_id and r["config"] == config_name for r in read(ledger))


def trial_count(model_id: str, ledger=LEDGER, extra_ledgers=()) -> int:
    """M for DSR = this model's registered trials + every row of legacy ledgers (e.g. M-022's 30 + 22)."""
    n = sum(1 for r in read(ledger) if r["model_id"] == model_id)
    for p in extra_ledgers:
        if os.path.exists(p):
            n += sum(1 for l in open(p) if l.strip())
    return max(n, 1)
