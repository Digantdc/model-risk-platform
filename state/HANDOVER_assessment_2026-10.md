# Hand-over from the 2026-10 site assessment (sp500-dashboard) — Model Hub wiring left for the Hub builders' owner session

Two new nightly feeds exist on the dashboard side and are NOT yet read by the Hub builders (another session is editing
build_mrm_cards.py / build_mrm_hub.py / engine_models.py, so the assessment session did not touch them). Both files are
written every close run; schemas are in each builder's header.

## 1. web/data/forward_record.json — one forward-record scorer for every dated list (sp500-dashboard/pipeline/forward_record.py)
- Reproduces today's `std.live` numbers under the Hub's own rules and adds naive AND Newey-West s.e. (lag = horizon−1),
  beat rate, coverage, by-vintage rows, and for M-011 the per-market benchmark (NIFTY for India) and the cooldown-deduped log.
- Called from sp500-dashboard/pipeline/engine_models.py (the shim) after the engine, before build_mrm_boot — so it scores
  the lists the engine just saved.
- Wiring recommended by the lane (report: sp500-dashboard/state/LANE_D1_forward_record.md):
  - pipeline/build_mrm_cards.py: load the file once in build() (≈L637); have std_of (≈L534) add a `std.record` block
    (mean, se_naive, se_nw, lag, counts, beat rate, coverage, benchmark, caveat); add "record" to STD_KEYS (≈L526).
    Leave `std.live` untouched so the tie-out checks (≈L762, ≈L785) keep passing.
  - Do NOT read it inside live_read (engine_models.py ≈L1242): that step writes the list file in the same run.
  - pipeline/build_mrm_hub.py ≈L788–791: count the outcome loop as met where the record shows "measured".
  - UI (mrm6): show the NW figure beside the naive one on the card — a later mrm6 lane.

## 2. web/data/model_monitor.json — PSI drift monitor + explain blocks (sp500-dashboard/pipeline/monitor_psi.py)
- PSI per Tier 1–3 production model (M-001's PSI, policy bands 0.10 watch / 0.25 breach), 4-month panel in the engine's
  monitoring_v2 format; cards carry `monitoring` (10 cards) and `explain` (M-001, M-012, M-021, M-022 global, M-023).
  Readings 2026-10-16: M-004 0.645 and M-005 0.997 BREACH (VRP: realized vol 41→31, IV flat); M-001 0.064 / M-021 0.171 /
  M-012 0.184 watch.
- Wiring recommended by the lane (report: sp500-dashboard/state/LANE_D3_psi_shap.md):
  - engine_models.py ≈L1843–1846: when a card has no panels.monitoring_v2, pass model_monitor.json models[id].panel to
    eval_triggers (same format). That alone fills the scorecard's monitoring.psi_max (engine ≈L1350/≈L1369 →
    mrm6_pages.js ≈L1148–1155) and build_mrm_hub.py ≈L390 mon() + the ≈L816 "Monitored as policy requires" count.
  - explain: add "explain" to build_model's card-key list (engine ≈L1615); the card's `monitoring` key collides with the
    engine-built m["monitoring"] at ≈L1749 — read it under another name; then build_mrm_cards.py ≈L527/≈L555; render in
    mrm6_model.js ≈L314 (h6MHow) / ≈L370 (h6MMonitoring) and the chips at mrm6_pages.js ≈L1074 (h6ScFeats).
  - Repo asks: save M-022's US booster (score_m022.py saves metadata only) and M-012's decile edges, so both become measurable.

## 3. Decisions added to pipeline/decisions.json by the assessment: D-007 (retire M-021?), D-008 (promote M-019 from shadow
columns?), D-009 (consensus Upside/Rating columns), D-010 (M-011 SI decile-10 veto, variant first). All open.

Line numbers are the lanes' readings on 2026-10-16; re-grep the quoted identifiers before editing.
