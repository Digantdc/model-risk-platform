# LANE S — stub/registration cards for the remaining engines (2026-09-03)

DONE — all 12 ids: MODEL_CARD.json + DEVELOPMENT.md + VALIDATION.md under
sp500-dashboard/models/<ID>/, copied to sp500-dashboard/web/data/mrm_docs/<ID>/.
- M-011 Picks (model·rule, production, tier2) — outputs YES via export_outputs.py (reads
  web/data/picks.json, ranks today's picks by 1/rank); ran once live: 5 rows. Docs 85/63 ln.
- M-012 Highs & Lows (model·ml, production, tier2) — outputs null (per-row/veto); cited
  real numbers from data/eng_highlow.log (holdout AUC 0.722/0.738). Docs 86/61 ln.
- M-013 Gap (Low×Low, outputs null "board... not a ranked list") — 39/24 ln.
- M-014 Swing (retired to heuristic, rating NOT RELIABLE) — 37/26 ln.
- M-015 Chartpat / M-016 Candles (context-only, 0/36 and 0/15 survived, NOT RELIABLE) —
  36/22 and 39/24 ln.
- M-017 MA (retired — stack signal no edge) — 38/25 ln.
- M-018 Volume (production-context, NOT VALIDATED — no backtest of base rates found) — 37/24 ln.
- T-008 IBD / T-009 Paper (tool·report, validation n/a + findings[]) — 39/26, 36/26 ln.
- T-010 Macro (tool·data, feeds M-009 rf; flagged silent US13W→0 fallback) — 37/27 ln.
- T-011 FX (tool·calculator; 2 doc-drift findings + a classification note on the Trend
  chip's disclosed t=-6.9 fade backtest, left as calculator per the ID table) — 39/26 ln.

VALIDATOR: `python3 pipeline/validate_card.py` on all 12 → 0 errors, 0 warnings, first pass.

OPEN FOR MAIN SESSION: none blocking. M-018/M-015/16/17 have no backtest of their own base
rates in evidence (correctly rated NOT VALIDATED/NOT RELIABLE, not a gap in this lane's
work); T-011's Trend-chip note may warrant a rule-model split at a future review.
