# LANE D — platform enhancement plan (2026-09-02)

DONE. Read brief, README, MRM_GUIDANCE, MODEL_TIERING_POLICY, MODELS_SCHEMA, engine_models.py
(301 lines), the MRM block in sp500-dashboard/web/app.js (12399-13719), growth-model/MODEL_CARD.json
and its validation/ + results/ artifact inventory. No UI/engine files touched (lane E owns those).

OUTPUT. docs/PLATFORM_ENHANCEMENT_PLAN.md (389 lines): verdict, current-state table by lifecycle
stage, 25-item ranked backlog (E/I/deps + what-why-contract-UI each), IA proposal, MODEL_CARD v2
key list with engine derive-vs-pass-through rule, 3-phase roadmap, top-5 acceptance criteria.

KEY FINDING. Strong publishing surface, weak evidence surface. ~42 result/validation JSON artifacts
exist on disk; the card wires 6. Policy triggers (PSI bands, cadence, hit-rate floor) are documented
but nothing evaluates them. Engine hardcodes model-specific artifact keys → blocks model #2.

OPEN. Nothing blocking. Plan assumes lane E's `summary` block lands; §3 refines, does not restate.
