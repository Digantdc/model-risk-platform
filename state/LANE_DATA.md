# LANE DATA — Models platform top-5, data side · done 2026-09-02

LANDED
- growth-model c346e53: code/calibration_v1.py + code/monitor_v1.py -> results/calibration_v1.json,
  results/monitoring_v1.json; MODEL_CARD.json gains panels / derived / outputs.full_columns+stamp /
  monitoring_regime / development.summary / validation.summary (all strings from the card's own text).
- model-risk-platform: pipeline/policy.json (POLICY moved out of the engine + 6 triggers),
  pipeline/validate_card.py, engine v2 (schema_version 2, card_issues, card-declared panels embedded
  verbatim, verdict-first summaries + verdict_strip, trigger engine, feed-level alerts, --test-breach),
  MODELS_SCHEMA.md v2 section + fallback table.
- Feed byte-compatible: 0 regressions vs the previous mrm_models.json; only additive keys.
  models.json (Model Lab) and data/model_outputs.json untouched; .deploy-hold in place.

COMMANDS
  python3 pipeline/validate_card.py <MODEL_CARD.json>            # exit 1 on any error
  python3 pipeline/engine_models.py                              # real feed
  python3 pipeline/engine_models.py --test-breach /tmp/f.json    # synthetic PSI 0.30 -> red alert
  python3 pipeline/engine_models.py --registry R.json --out O.json  # dry-run a card, no state written
  cd growth-model && python3 code/calibration_v1.py   # ~26 min first run (9 RF folds), then cached
  cd growth-model && python3 code/monitor_v1.py       # ~1 min

REAL FINDINGS (not test data)
- psi_breach is genuinely RED: atr_pct PSI 0.537 @ 2026-02, >0.25 in 5 of 13 months. psi_sustained
  amber (8-month run). open_high_observation amber (8 High open). Retrain/validation both in date.
- ECE 0.0 is an artefact of fitting isotonic on the scored data, and is labelled as such in the panel.

NOT MEASURABLE
- outcome_floor: no pick cohort has matured (only vintage 2026-09-01); measurable from 2027-09-01.
  Floor 13.7% (condition C3, liquidity-adjusted precision@20). Engine fills hit rates when they mature.

OPEN
- docs/MODEL_TIERING_POLICY.md still restates the policy in prose and is now a second source
  against pipeline/policy.json — out of this lane's scope; policy.json's `note` flags the pairing.
