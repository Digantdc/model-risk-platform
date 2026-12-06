"""Shadow-to-live promotion gate (notes/model-risk/PLAN.md). Every criterion must pass; the gate
never promotes on its own -- it writes a decision record that Digant signs (G6 in the build skill)."""
from __future__ import annotations
import json, os, time

THRESHOLDS = {"dsr_min": 0.95, "pbo_max": 0.20}
SHADOW_MIN = {"forecaster": {"sessions": 60}, "ranker": {"matured_vintages": 12}, "event": {"events": 150}}


def evaluate(report: dict, model_class: str, shadow: dict | None = None, kill_switch_declared: bool = False, killed: bool = False,
             psi_wired: bool = False, replicated: bool = False) -> dict:
    shadow = shadow or {}
    r = report
    crit = []
    def add(cid, ok, val, need):
        crit.append({"id": cid, "pass": bool(ok), "value": val, "need": need})
    add("G1_registered", r.get("registered", False), r.get("registered"), "pre-registered before OOS")
    add("G2_pit_clean", not any(f["sev"] == "High" for f in r.get("pit", [])), [f["check"] for f in r.get("pit", []) if f["sev"] == "High"], "no High PIT findings")
    dsr = r.get("dsr", {}).get("dsr_prob")
    add("G3_dsr", dsr is not None and dsr >= THRESHOLDS["dsr_min"], dsr, f">= {THRESHOLDS['dsr_min']}")
    pbo = r.get("pbo", {}).get("pbo")
    add("G4_pbo", pbo is not None and pbo == pbo and pbo <= THRESHOLDS["pbo_max"], pbo, f"<= {THRESHOLDS['pbo_max']} (needs >= 2 configs)")
    net = r.get("net_2x", {})
    add("G5_net_ci_2x_cost", net.get("lo", -1) > 0, net, "net-of-2x-cost CI lower bound > 0")
    add("G6_beats_benchmarks", r.get("ladder", {}).get("beats_best", False), r.get("ladder", {}).get("best_benchmark"), "paired CI vs best free benchmark > 0")
    add("G7_replicated", replicated, replicated, "independent re-implementation matches")
    need = SHADOW_MIN.get(model_class, {})
    ok_sh = all(shadow.get(k, 0) >= v for k, v in need.items())
    add("G8_shadow_minimum", ok_sh, shadow, need)
    add("G9_kill_switch", kill_switch_declared and not killed, {"declared": kill_switch_declared, "killed": killed}, "card declares kill_switch (killswitch.py convention) and model is not halted")
    add("G10_psi_wired", psi_wired, psi_wired, "PSI bands 0.10/0.25 wired to the Hub")
    passed = all(c["pass"] for c in crit)
    return {"model_id": r.get("model_id"), "config": r.get("config"), "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "decision": "ELIGIBLE_FOR_OWNER_SIGNOFF" if passed else "STAY_IN_SHADOW", "criteria": crit,
            "failed": [c["id"] for c in crit if not c["pass"]]}
