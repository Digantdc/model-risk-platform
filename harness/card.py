"""Card / Hub output. Turns a harness report into (a) a sidecar `HARNESS_RESULT.json` for the model repo and
(b) `metric_standard` rows (policy.json ranker vocabulary) the Hub engine can render.
It NEVER edits the card's rating, status or tier: those change only by owner decision (G6)."""
from __future__ import annotations
import json, os, time


def to_card_block(rep: dict, diagnostics: dict | None = None) -> dict:
    rows = []
    for r in rep.get("card_rows", []):
        row = {"key": r["key"], "value": r["value"], "unit": r.get("unit", ""), "ci": r.get("ci"),
               "window": f"harness v0 · H={rep['horizon']} · top-{rep['k']}", "source": "model-risk-platform/harness",
               "measurable": r["value"] is not None, "reason": None if r["value"] is not None else "not computed"}
        rows.append(row)
    return {"harness_version": "0.2.0", "as_of": time.strftime("%Y-%m-%d"), "model_id": rep["model_id"], "config": rep["config"],
            "rows": rows, "dsr": rep.get("dsr"), "pbo": rep.get("pbo"), "ladder_paired": rep.get("ladder", {}).get("paired"),
            "best_benchmark": rep.get("ladder", {}).get("best_benchmark"), "net_2x": rep.get("net_2x"),
            "gate": {"decision": rep["gate"]["decision"], "failed": rep["gate"]["failed"]}, "diagnostics": diagnostics or {},
            "note": "advisory: the rating is changed only by an owner decision recorded in pipeline/decisions.json"}


def write_sidecar(rep: dict, repo_dir: str, diagnostics: dict | None = None, name="HARNESS_RESULT.json") -> str:
    p = os.path.join(repo_dir, name)
    json.dump(to_card_block(rep, diagnostics), open(p, "w"), indent=1, default=str)
    return p
