# LANE O1 — Options tab core cards (wave 2, 2026-09-03)
Spec: MODEL_HUB_STATE.md + scratchpad CARD_LANE_BRIEF.md. Localhost only; nothing deployed.

DONE — 6 ids, all under sp500-dashboard/models/<ID>/, each with MODEL_CARD.json + DEVELOPMENT.md + VALIDATION.md,
both .md copied to sp500-dashboard/web/data/mrm_docs/<ID>/. Validator: **0 errors / 0 warnings on all six.**
- M-004 tags (US+NSE) · model·rule · region [US,IN] · outputs null. Card KEPT; fixed its warning (retrain ->
  "semi-annual" + retrain_note). FIT FOR LIMITED USE (US vol branches) / NOT VALIDATED on NSE — H-1: the India
  engine is a fork of the retired pre-audit rule (TH_SP_RVPCT 60.0, spread gate 8 vs 12) on a market with no OI.
- M-005 Picks structure selector · model·rule · outputs.csv = 12 live picks (exporter re-run, rc=0). NOT VALIDATED
  (structure/direction/strikes) + FIT FOR LIMITED USE (vol legs); card + doc both say the platform tracks the
  UNDERLYING's forward price, not structure P&L.
- M-006 Option Lens Suite V/E/S/T/F/X · model·ml · components[] = the 6 lenses with per-lens tier + evidence.
  Rating FIT FOR LIMITED USE (V,T as rankers) / NOT VALIDATED (E,S,F). retrain "annual" + retrain_note.
- T-005 chain/IV/OI pipeline (IBKR+NSE) · tool·data · feeds M-004,005,006,007,009,010 · validation status n/a.
- T-006 tag audit harness · tool·report · feeds M-004,005,006 · validation status n/a.
- T-007 IV history fetch · tool·data · feeds M-004,006,T-006 · validation status n/a.

NUMBER RECONCILIATION (fixed): M-005 had quoted OPTIONS_ASSESSMENT.md's earlier audit run (134,604 rows, baseline
+1.09, VRP>8 +1.18, IV%ile<=10 +2.57) while M-004 quoted the LIVE options_audit.json (141,296 / 604, baseline
+1.33, +1.27, +2.76). M-005 moved onto the live numbers with a parenthetical noting the earlier run; all agree.

FOR THE MAIN SESSION TO DECIDE
1. M-006 H-1: the VALIDATED HAR fit is frozen 2021-08..2024-08 (const 10.132 / 0.033 / 0.094 / 0.589) but the
   DEPLOYED engine re-fits pooled OLS every run (latest 7.4764 / 0.1208 / 0.1248 / 0.5432). Carded as a High
   finding + condition C1, not fixed — fixing it means editing engine_option_lenses.py (out of lane scope).
2. T-005 review_as_model left FALSE per the decided ID table, but sampled OI (present on 127 of 4,021 rows) is a
   HARD gate in M-005 (>=5,000) and M-004 (<5,000). Flagged as a Medium finding + DQM candidate; owner's call.
3. options_audit.json is as_of 2026-07-31 while iv_history.parquet runs to 2026-09-01 — the published audit is a
   month behind its own input. Not fixed (would require re-running T-006).
