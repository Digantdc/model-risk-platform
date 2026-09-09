# LANE O2 — Options pricing/diagnostic cards (wave 2, 2026-09-03)
Spec: MODEL_HUB_STATE.md + scratchpad CARD_LANE_BRIEF.md. Localhost only; nothing deployed.

DONE — 4 ids, sp500-dashboard/models/<ID>/ with MODEL_CARD.json + DEVELOPMENT.md + VALIDATION.md,
.md copied to web/data/mrm_docs/<ID>/. Validator: **0 errors / 0 warnings on all four.**
- M-007 Wing pricing SHAPE x VOL · model·ml · outputs.csv 109 rows (28 wing_cheap), exporter rc=0.
  Card pre-existed; fixed classification.rationale (260->238) + retrain enum ("on re-audit
  (semi-annual)" -> "semi-annual"+note). FIT FOR LIMITED USE.
- M-008 Strategy Board (24 templates x 4 rungs) · model·structural · outputs.csv 141 symbols (24
  liquid), exporter rc=0. Card pre-existed; fixed 3 over-cap fields + retrain->n/a+note.
  components[]=24 templates/8 families, counts verified against options_structures.TEMPLATES.
  NOT VALIDATED (2H/4M/3L) — no forward P&L test.
- M-009 Option pricing models (Model Lab) · model·structural · built from scratch, outputs null
  (reference faces). "CRR" in the inventory = Leisen-Reimer, self-test-only, NOT the live pricer
  (BjS ships live) — verified in code. feeds [M-006] (grep-confirmed). FIT FOR PURPOSE, bounded by
  20-23% Smile/Density/Event coverage.
- M-010 Dealer gamma/OI (GEX) · model·structural · built from scratch, outputs null.
  fitted_to_data=false (only O2 card with false — sign convention is fixed, not data-calibrated).
  feeds [M-005]: gamma_peak_strike snaps the strike (real decision use), gex_regime is advisory
  only (grep-confirmed). NOT VALIDATED (1H/3M/3L) — sign convention unverifiable, no forward test.

FOR MAIN SESSION
1. data/model_outputs.json still holds stale M-005/M-007/M-008 snapshots (checked: all 3 keys
   present) from the 11:19 half-built exporters — relaunch-note TODO (delete, then run
   engine_models.py once) is still open; not actioned here (shared state, Main's step).
2. M-010's fitted_to_data=false is the odd one out among O2's four cards — quick glance if the
   tier UI assumed uniform fitted_to_data on structural cards.
