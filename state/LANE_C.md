# LANE C — Moonshot (M-001) v4 improvement plan · 2026-09-02 · COMPLETE
DONE: assessed deployed v3 vs professional model-dev standards from SPEC, PROJECT_STATE, MODEL_CARD, FORENSICS,
validation_checklist, best_practice, synthesis V-01..V-25, validation JSONs (stress/knockout/liq_noise/backtest/hyper_capacity/calibration_topend/data_qa/problem_statement/SHAP), train_v3+score_v3. No code/data modified.
OUTPUT: growth-model/IMPROVEMENT_PLAN_v4.md (400 lines) — §1 12-dim scorecard (H-severity: survivorship,
regime-locality, top-tail calibration, liquidity-adjusted economics, monitoring); §2 23 ranked items with
pass criteria; §3 nine detached experiments E0-E9 (~24-30h, checkpoints + kill criteria); §4 rejections;
§5 monitoring plan v1 (9 tiles, 9 thresholded series, retrain/kill triggers) closing condition C4.
CALLS: #1 survivorship repair — SEC EDGAR Form 25/25-NSE register + TradingView ws history (seed_history route)
+ IBKR inactive contracts, probe first (E0); TV/IBKR-only + no-usage-billing respected. Highest-upside model
change = 2-stage meta-labeling. REJECTED: per-regime models, SMOTE, deeper trees, 21td horizons, top-3
concentration, 13F. NEW: nightly TV patcher guard-skips >25% US one-day moves — this cohort's signature days
(audit = item 22); labels are price (split-adj), not total returns. No experiment launched; plan is advisory.
