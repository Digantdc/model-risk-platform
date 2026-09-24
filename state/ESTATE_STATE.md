# ESTATE_STATE — assess, update and publish the markets.digantdc.com model/tool estate (2026-09-24)
Resume rule: read this file and docs/ESTATE_ASSESSMENT_2026-09-24.md; never replay a transcript.

## What was done (all on 2026-09-24, SGT evening)
- Assessment of all 33 Model Hub entries + the Bonds and Nation sections: docs/ESTATE_ASSESSMENT_2026-09-24.md.
- Accuracy/governance fixes in the cockpit (trading-cockpit a3e64ad): M-006 HAR deploy rule with persisted, versioned
  coefficients (re-fit RMSE 18.11 vs validated set 19.66 vol pts on an 85,186-row holdout → re-fit deployed); QA C5 duplicate
  rows fixed at the producer (shared expiry scored once); M-012 logistic fits persisted per run with holdout AUC/Brier;
  T-006 audit refreshed to as_of 2026-08-24 (161,932 symbol-days; all M-004 thresholds hold, nothing re-tuned).
- M-022 global monitor: the "Japan lags by 6 days" RED was calendar-day counting across the Tokyo 09-21..09-23 closure;
  rule now counts trading sessions (RED at ≥ 2 behind) and flags half-volume bars AMBER (Australia 09-23 at 0.13× volume).
- Every project now on GitHub (private): trading-cockpit, swing-target-odds-model (M-021), swing-excess-return-ranker (M-022),
  bonds-credit-dashboard, nation-tracker, moonshot-odds-model (M-001), model-risk-platform. Each has README (replicate steps),
  pinned requirements.txt, DATA_MANIFEST.md; local absolute paths scrubbed from tracked files (and from the never-pushed
  histories of the two swing repos). Release trading-cockpit/data-2026-09-24 holds the served JSON, cards, feed, outputs, audit, QA.
- Model Hub feed rebuilt (33 entries, 0 card issues, 33 GitHub links) and the site deployed; verified live.

## Open / blocked
- Options family (M-004 US, M-005..M-010, T-005 US) frozen at 2026-09-15: IB Gateway not running; only the owner can start it;
  the optionswatch daemon then runs the chain. 12 of the 13 remaining QA reds clear with that refresh.
- M-001 monthly scoring has no scheduler (October run must be started by hand). M-022 Monday booster refit skipped on 09-21.
- Cockpit price panel lost whole Asian sessions in September (09-10, 09-21, 09-23 + four Australian dates): fix belongs in the cockpit.
- Commit history of moonshot-odds-model (226 lines) and model-risk-platform (pre-existing) still carries local paths; owner decides on a rewrite.
- app.js items owned by peer sessions: Forecast RV tooltip wording; evidence-list rendering; dead code/evidence buttons on dashboard cards.
- H-1 (M-006) is mitigated, not closed: re-run option_lenses_validate.py against the deployed re-fit and alert when the source switches.
