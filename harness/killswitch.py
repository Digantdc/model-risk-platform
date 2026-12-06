"""Kill-switch convention (one rule for every model).
A model is halted when ANY of these files exists:
  <model repo>/state/KILL                 (per-model, created by the owner or the monitor)
  $MRM_KILL_DIR/<MODEL_ID>.kill           (platform-wide directory; default <model-risk-platform>/state/kill/)
  $MRM_KILL_DIR/ALL.kill                  (halts every model)
The file's first line is the reason. Scorers call `assert_live()` before writing any output; a halted model
writes nothing to the platform feed. The card declares {"kill_switch": "state/KILL"} so the gate (G9) can check."""
from __future__ import annotations
import os

DEFAULT_DIR = os.environ.get("MRM_KILL_DIR", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "state", "kill"))


def paths(model_id: str, repo: str | None = None, kill_dir: str = DEFAULT_DIR):
    p = [os.path.join(kill_dir, f"{model_id}.kill"), os.path.join(kill_dir, "ALL.kill")]
    if repo:
        p.insert(0, os.path.join(repo, "state", "KILL"))
    return p


def status(model_id: str, repo: str | None = None, kill_dir: str = DEFAULT_DIR) -> dict:
    for p in paths(model_id, repo, kill_dir):
        if os.path.exists(p):
            return {"killed": True, "file": p, "reason": (open(p).readline().strip() or "no reason given")}
    return {"killed": False}


def assert_live(model_id: str, repo: str | None = None, kill_dir: str = DEFAULT_DIR):
    s = status(model_id, repo, kill_dir)
    if s["killed"]:
        raise SystemExit(f"{model_id} halted by kill switch {s['file']}: {s['reason']}")


def card_declares(card: dict) -> bool:
    return isinstance(card.get("kill_switch"), str) and card["kill_switch"].strip() != ""
