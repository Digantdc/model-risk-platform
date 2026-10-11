# METRIC STANDARD + SCORECARD — state (resume here; fresh agents, never transcript replays)
Started 2026-10-07. Owner: "go ahead and build it … one segment … cards, great UI, easily readable". Audit: state/METRIC_STANDARD_PROPOSAL.md.
Brief (contract + lanes): TV/sp500-dashboard/state/briefs/metric-standard.md. Lane reports: TV/sp500-dashboard/state/LANE_metric-standard-<lane>.md
Decision: Scorecard = new SEGMENT inside the Model Hub (#mrm/scorecard), not a new dashboard tab; cards default, table toggle.
Lanes: A engine+builders · B1/B2 model cards · B3 tool cards · C UI. Status 2026-10-07: A DONE (engine v4 block, forward_h, scorecard, validator, policy 1.2, schema v4 §, 24 tests; also fixed the
engine crash on M-023's tz-stamped export that stalled the 06:15 feed) · B1/B2/B3 DONE (all 34 cards, validator clean) · C DONE (Scorecard segment, entry-page Performance card).
Live feeds REBUILT by the main session (shim, 11 s; cards self-checks 7/7; std+score on 34 entries). docs/MODEL_TIERING_POLICY.md → v1.2 §8.
index.html snapshot: sp500-dashboard/state/snapshots/index.html.20261007_metric_standard (md5 e92570009a9ce86d158c4a7c5975e51b before bump).
Note: cockpit status shows wrangler access token EXPIRED — wrangler refreshes it on deploy; if deploy --strict reports auth, owner runs `wrangler login`.
After lanes: main session runs the live shim (pipeline/engine_models.py), checks build_mrm_cards self-checks, bumps ?v= on mrm6.css (9→10),
mrm6_pages.js (10→11), mrm6_model.js (11→12), mrm6_core.js (12→13) in web/index.html (shared file: md5 + anchored), verifies at
http://127.0.0.1:8799/#mrm/scorecard, then PUBLISHES (owner 2026-10-07: "publish it once verified on localhost") via deploy_public.sh --strict and `bin/cockpit deploy verify`.
PUBLISHED 2026-10-07 09:19 SGT: deploy_public.sh --strict rc=0 (8 files), `bin/cockpit deploy verify` OK, live index.html mrm6 v=10/11/12/13,
live mrm_cards.json std on 34/34 (headline declared 17 · live 4 · none 13). Engine headline rule aligned to the UI (any measurable
declared row except n_obs/base_rate/cells_tested leads; else live; else none). Nothing committed in any repo (owner commits).
FOLLOW-UPS (not blocking): (1) edge-lab/results/final_verdicts.json OOS re-tests are not cited on M-015/016/017 cards — a validation
addendum would give them periods and rows; (2) cockpit cards' links.dev_doc_md point to data/mrm_docs/<id>/ which is missing on disk;
(3) excess_h_se is a naive s.e. (overlapping vintages → too small, e.g. M-021 ±0.11); (4) India/Korea picks unpriced in the US panel;
(5) M-005/007/008 live read is the underlying vs SPY, not the structure P&L; (6) mrm_hub.json 72.8 KB vs 40 KB budget (pre-existing);
(7) phone width: the filter bar fills the first screen before the first card — a collapsed filter row would help; (8) at ~1200 px the
Scorecard pill wraps the hub's "as of" line; (9) M-011 has no declared primary (record holds ranges only) — live tile leads by design.
ITERATION 2 (2026-10-07, after publish): owner — space wasted, hard to compare → comparison matrix default (brief §7); lane C2 DONE;
then main session bumps ?v= (pages 11→12, core 13→14, css 10→11 as reported), verifies localhost, publishes (standing + owner's publish-once-verified).
PUBLISHED iteration 2 at 2026-10-07 ~09:55 SGT: deploy_public.sh --strict rc=0, `cockpit deploy verify` OK, live mrm6 v=11/12/12/14; live page
renders the matrix (122 px chrome, 18 rows above the fold at 1440×900, 28-px rows). Hash: #mrm/scorecard[/table|/cards][/compare|profile|all+filters].
Lane C2 open items (confirm or leave): bar minimum scales per metric; a lone lower-is-better error draws no bar (M-009, M-002); precision bars
use the last number in a "vs" phrase (M-020 → base rate 13.46%, not vol-only 29.49%); Profile/All scroll sideways at 1440; phone reaches the
table after ~650 px of header+controls; "Measured" state chip is blue. The deploy carried other sessions' uncommitted web edits (app.js,
company*.js, home.js) as every deploy of this tree does. Nothing committed anywhere (owner commits).
ITERATION 3 (2026-10-08, owner: "a lot of space is wasted in name — rectify; do Metric 2/3 make sense, or should performance use
standard metrics (AUC-ROC, KS, Gini, AR, precision, recall, F1, PSI)? assess if new metrics can be added and standardised across
all models"). Assessment written to state/METRIC_STANDARD_PROPOSAL.md "Iteration 3" (verdict: per-class blocks stay; vocabulary v2
adds gini/ks/bss/recall_k/f1_k to classifiers and icir to rankers; the engine derives gini and bss from declared AUC/Brier; PSI is
wired but no card declares a monitoring panel — a data lane; KS/recall/F1 need per-row OOF scores — a card lane).
UI (main session, mrm6.css v12 · mrm6_pages.js v13): name column 280 px, metric columns share the slack (227 px at 1900 wide),
bars 40–120 px uniform within a column, compare set min-width 1500; headers "Primary / 2nd / 3rd metric"; AUC/Brier/rank-IC cells
caption Gini / skill / ICIR when the row exists; live tip states the t-statistic. Verified at 127.0.0.1:8799/#mrm/scorecard/table.
Engine lane D (agent): policy.json vocabulary v2, engine derived_rows, MODELS_SCHEMA v4.1, M-022 icir row, tests — report in
TV/sp500-dashboard/state/LANE_metric-standard-D.md. After it: main session reruns the live shim + build_mrm_cards, verifies the
captions on localhost, publishes (deploy_public.sh --strict + cockpit deploy verify).
PUBLISHED iteration 3 at 2026-10-08 ~01:25 SGT: lane D done (policy 1.3 / metric_standard v2, engine derived_rows, schema v4.2,
M-022 icir, tests 24→31); live shim + build_mrm_cards rerun (self-checks 7/7; derived gini on M-001/012/020, bss on M-012/020);
localhost verified (captions Gini/skill/ICIR, t-stat tip, no console errors; compare/profile/all sets measured); deploy_public.sh
--strict rc=0, `cockpit deploy verify` OK, live mrm6.css v12 · mrm6_pages.js v13. Nothing committed (owner commits): platform
repo (policy.json, engine_models.py, MODELS_SCHEMA.md, docs/MODEL_TIERING_POLICY.md), swing-excess-ranker (MODEL_CARD.json),
cockpit (web/mrm6.css, web/mrm6_pages.js, web/index.html, tests/test_metric_standard.py, state/LANE_metric-standard-D.md).
ITERATION 4 (2026-10-08, owner: "identify gaps in your recommendation, then build it"): gaps + build recorded in
state/METRIC_STANDARD_PROPOSAL.md "Iteration 4". Engine lane E (agent, report TV/sp500-dashboard/state/LANE_metric-standard-E.md):
policy 1.4 / metric_standard v3 (lift_k, spread_h; max_rows 7), Newey–West s.e. with naive fallback (n < lag+3, or NW below
naive — the lane's addition, accepted: overlap can only widen the error, a smaller NW is small-sample noise), list turnover in
perf_std.live (neutral), derived lift_k, M-022 spread_h 1.0 pp (deciles are excess vs the equal-weight universe; benchmark cancels
in top − bottom), schema v4.3, tests 31→41. Main session added the whole-universe rule (lists > 100 names → top 20 by rank,
turnover_k; M-021 0% → 25%), test (48 pass incl. test_scorecard_matrix with the churn column), schema line, and the UI
(mrm6.css v13 · mrm6_pages.js v14: Churn column in Compare/All, lift caption under precision@k, s.e. method in the live tip).
Live today: every measured model still reads the NAIVE s.e. (M-011 NW 1.38 < naive 2.31; M-021 11 lists < 12 needed for 9 lags;
M-007/008 2 lists) — the correction will bite as vintages accumulate. Turnover: M-022 60%, M-021 25% (top 20), others null with
a reason. Lift: M-001 7.4×, M-020 2.2×, M-012 1.4×.
PUBLISHED iteration 4 at 2026-10-08 ~09:55 SGT: deploy_public.sh --strict rc=0, `cockpit deploy verify` OK, live mrm6.css v13 ·
mrm6_pages.js v14, live mrm_cards.json carries lift_k / turnover / se_note. Nothing committed (owner commits): platform repo
(policy.json, engine_models.py, MODELS_SCHEMA.md, docs/MODEL_TIERING_POLICY.md), swing-excess-ranker (MODEL_CARD.json), cockpit
(web/mrm6.css, web/mrm6_pages.js, web/index.html, tests/test_metric_standard.py, tests/test_scorecard_matrix.py,
state/LANE_metric-standard-E.md).
