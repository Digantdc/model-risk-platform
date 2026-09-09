# LANE C — Companies tab cards (wave 2, 2026-09-03)
Spec: MODEL_HUB_STATE.md + scratchpad/CARD_LANE_BRIEF.md. Localhost only; `.deploy-hold` untouched.

## DONE — 6 ids, all `validate_card.py` 0 errors / 0 warnings
| ID | Class · subtype | Mat × Cpx | Outputs | Notes |
|---|---|---|---|---|
| M-002 | model · structural | **High** × Medium | empty (verdict chips) | pre-existing card kept; patched `frequency.retrain` to the enum + added `retrain_note`. NEW VALIDATION.md. |
| M-003 | model · structural (fitted routing) | Medium × Medium | empty | new card + both docs; `components[]` = 8 lenses w/ split tiers + 6 FV model groups |
| T-001 | tool · data | Low × Low | n/a | feeds M-002, M-003, M-011 |
| T-002 | tool · calculator, **review_as_model=true** | Medium × Low | n/a | feeds M-002, M-003 |
| T-003 | tool · report | Low × Low | n/a | weighted-family bias open |
| T-004 | tool · report | Low × Low | n/a | feeds T-003 |

- Both .md files per id copied to `sp500-dashboard/web/data/mrm_docs/<ID>/`.
- No exporters in this lane — every id is `outputs: null` + `outputs_note` (chips / per-row reads /
  boards, never a ranked list). Nothing added to `data/model_outputs.json`.
- No engine, app.js, policy.json, registry or other-lane file touched.

## DECISIONS THE MAIN SESSION MAY WANT TO REVIEW
1. **T-002 could not use `validation: {"status":"n/a"}`** — the validator errors on `n/a` when
   `review_as_model=true` and status is production. It now carries a full rated validation
   (FIT FOR PURPOSE — WITH CONDITIONS, 5 conditions) plus the tool `findings[]`. Brief said "n/a";
   the validator wins. Same will apply to any other DQM-flagged tool.
2. **M-002 materiality = High** applied literally (feeds M-003 + the 70% sleeve); the Medium
   counter-reading (human-reviewed, reversible, nothing auto-sized) is stated in the card and the
   dev doc. Owner still has `classification.override` for the model-vs-tool call.
3. **M-003 `retrain` = "annual"** (not `n/a`): the route→lens map and the evidence tiers ARE fitted,
   re-derived only when a new fiscal year lands and the split is re-registered.
4. **T-001 `review_as_model` left false** although it feeds 3 models (PRA SS1/23 condition) — flagged
   as an open owner question in the card's findings, not decided by this lane.
5. **T-003 `feeds: []`** deliberately: the cap-weighted-mean ROIC bias reaches ◆ Capital through the
   CLIENT-SIDE sector aggregate, not through these three engines. Tracked as M-002 condition C4.
6. **Doc lengths run over the brief's ranges** (M-003 dev 222 lines, tool devs 93-128). Inflated by
   markdown tables; no padding. Trim if the docs view needs it.

## OPEN
- Engine run is the main session's (`python3 pipeline/engine_models.py`, once, after all card lanes).
- `qa_checks.py` still not wired into `run_all.sh` — cited as an open condition on M-002 and T-001.
- `CAPITAL_METRICS_AUDIT.md` §4.1 lists the cost-of-debt `debt_scale` fix as open, but the code
  implements it. Doc-vs-code disagreement; recorded as T-002 condition C1.
