# Model performance metrics on the Hub — audit + standardisation proposal (2026-10-07, AWAITING OWNER DECISION)

## What the site measures today (3 layers, all in web/data/mrm_models.json + mrm_cards.json)
A. Declared chips — `summary.perf` ≤3 [metric,value] pairs per card (from development.performance.headline). Bespoke per
   model: AUC (M-001/012/020), prec@k (M-001/021), rank IC (M-006/022/023), Spearman (M-002), hit rate (M-005), vol pts
   (M-004/005/006), QLIKE+DM p (M-019), Brier (M-020), t-stats (M-003/T-011), "none — never tested" (M-002/008/009/010/T-004),
   cell counts (M-015/016/017); tools quote rows/throughput/coverage. Only the RATING vocabulary is standard (engine-derived).
B. Live forward tracking — engine forward_perf()/track_picks(): per vintage, snapshot close → LATEST close: mean, median,
   med MFE/MAE, hit50/100/150, 150-ever, %neg, SPY same window, vs SPY, EW universe, vs EW. Hub `fwd` = mean excess vs SPY
   over vintages ≥5 days + beat count. Covers 7/23 models (M-001, 005, 007, 008, 011, 021, 022), 0/11 tools.
C. Monitoring triggers (pipeline/policy.json): psi_breach >0.25, psi_sustained 3m >0.10, outcome_floor (= hit150 of matured
   cohorts vs card floor), open_high_observation, retrain_overdue, validation_overdue.

## Defects that make B non-comparable
1. Thresholds are Moonshot-shaped (+50/+100/+150%, verdict "MOONSHOT ≥+150%") yet applied to 10–21-session swing models and
   options structures → hit columns are 0% by construction; only mean/median/vs SPY are readable.
2. Window is open-ended, not the card's horizon (M-022 21s, M-011/M-021 10s, M-023 1 night) → vintages mix 3-day and
   35-day reads; v6 card already labels it "an early read, not a validated performance figure".
3. Benchmark is SPY for everything (India/Korea lists unpriced or mis-benchmarked; options structures need vol-regime
   controls). prices() is US-only.
4. outcome_floor reads hit150 → meaningful for M-001 only.
5. Chips are not comparable within a class (3 rank-IC models on 3 horizons; 3 AUC models on 3 fold schemes).
6. M-005 freezes a live scoreboard number (33.3%, n=6) into a declared chip → goes stale.

## Proposal: one spine + a per-class block (card declares `class`, `horizon_sessions`, `benchmark`, `target_return`)
Spine (all 34): rating · horizon · n · as-of · measurable?/since. Classes and their live/declared block:
- Ranker / pick list (M-001, 011, 013, 014, 021, 022, 023; T-008/009): excess vs DECLARED benchmark at h ± s.e., beat-benchmark
  hit rate at h, rank IC/ICIR per vintage when the full score is published, n picks / n matured vintages; MFE/MAE secondary.
- Classifier / probability (M-001 gate, M-012, M-020): purged AUC, prec@k vs base, Brier vs base-rate Brier, reliability.
- Forecaster (M-019, M-006 V): loss ratio vs naive (QLIKE/MASE), DM p, bias.
- Pricing / arithmetic (M-002, 007, 009, T-002): replication error median/p90, round-trip error, "no forward claim".
- Descriptive / context (M-003, 010, 015–018): coverage %, PSI stability, cells surviving BH, verdict "context only".
- Tools (T-001, 003–007, 010, 011): freshness, coverage, run rc, QA state — no performance metric.
Engine: horizon-locked read per vintage (plus the open-ended "now" read kept), outcome_floor on the class hit rate, Moonshot
+150% as card `target_return`. UI: MRM_RES_COLS per class; v6 Right-now lane shows the class block. Schema v4 note.
Scope: engine ~150 lines, 23 cards gain 4 fields, 2 UI files, localhost-first then publish. Nothing live changes until re-run.

## Iteration 3 (2026-10-08) — owner: "do Metric 2 / Metric 3 make sense? should performance use standard metrics
## (AUC-ROC, KS, Gini, accuracy ratio, precision, recall, F1, PSI)? can new metrics be added and standardised across all models?"

Verdict: keep the per-class blocks — they are the standard. A vol forecaster, an option pricer and a pick list cannot be scored
by AUC; forcing one list on all 34 entries would print "—" in most cells. What was wrong is cosmetic and real: the header
called the slots "Metric 2 / Metric 3" (the class rows name them, the header did not), and the vocabulary lacked the standard
discrimination/calibration/stability measures a model-risk reviewer expects. Three facts drive what can be added NOW:
- The classifier metrics the owner lists are mostly the SAME number: Gini = 2·AUC − 1 = accuracy ratio (CAP curve), and KS is
  the other reading of the same ROC. Gini is therefore derivable today from every declared AUC; KS, precision/recall/F1 at the
  operating point need the out-of-fold scores or the k and N behind each precision@k — none of the three classifiers keeps
  per-row OOF scores in its record today (M-001 keeps scores_today only; M-020 keeps gate/final summaries; M-012 a holdout summary).
- PSI is already wired end to end (policy psi_breach 0.25 / psi_sustained 0.10×3m; engine reads panels.monitoring_v2; scorecard
  carries monitoring.psi_max) but NO card declares a monitoring panel, so PSI is "not measurable" on 34/34. Standardising PSI is
  a data lane (monthly score deciles vs the development distribution, from each model's daily outputs), not a vocabulary change.
- ICIR (rank IC ÷ its spread across periods) is the standard steadiness measure for rankers and already sits in M-022's
  walk-forward results (0.178; IC positive in 9 of 10 years) — the card simply never declared it.

Done in this iteration:
1. Vocabulary v2 (policy.json): classifier += gini, ks, bss (Brier skill score), recall_k, f1_k; ranker += icir. Labels added.
2. Engine derives two rows from what cards already declare, after the declared rows and never counted against max_rows:
   gini = 2·AUC − 1 (M-001 0.596 · M-012 0.444 · M-020 0.103) and bss = 1 − Brier / base-rate Brier (M-012 +14.8%, M-020 +1.1%).
   Derived rows say so in `source`; the primary row is still the first DECLARED row.
3. M-022 declares icir 0.178. Tests: 24 → added cases for the derivations and the vocabulary.
4. Hub matrix: the name column is sized to its longest name and the slack goes to the metric columns, whose bars now stretch
   with them (same width within a column, so the within-class comparison is unchanged); the header reads Primary · 2nd · 3rd
   metric with the class rows naming them; the AUC cell captions Gini, the Brier cell captions the skill score, the Rank IC
   cell captions ICIR where declared; the live cell's tip states the t-statistic of the excess (mean ÷ s.e.).

Still to do (each a card/data lane, in order of value):
- PSI panels for the models that publish a score daily (M-001, 011, 012, 013, 014, 021, 022, 023): one monthly decile table per
  model → the existing triggers and psi_max light up; then a "Stability" column in the matrix (today it would be all "—").
- KS and recall/F1@k for the three classifiers: persist per-row OOF probabilities in each model's results and declare the rows.
- ICIR for M-006, M-023 (and any ranker whose walk-forward keeps per-period IC); hit_h for M-022 (per-pick beats not recorded).
- A cross-class "skill vs naive" column (Gini · 1 − loss ratio · excess@h) was considered and rejected: the units differ, and a
  single column would invite ranking a forecaster against a pick list.

## Iteration 3b (2026-10-08) — owner: "assess if other metrics are worth adding or not" (assessment only; nothing changed)
Worth adding now (existing data, derived or computed by the engine):
- lift@k = precision@k ÷ base rate (classifiers): makes precision comparable across base rates — M-001 7.4×, M-020 2.2×, M-012 1.4×.
- list turnover (rankers): share of a list not carried from the previous one, from the persisted vintages — M-021 30%, M-022 60%,
  M-023 85%, M-001 77% (M-011 100%: lists of ~2 names). A cost-and-stability number PSI cannot give until panels exist.
- top-minus-bottom decile spread at h (rankers): M-022's walk-forward keeps deciles_pct; the other rankers need it in their record.
Fix BEFORE adding more live metrics: excess_h_se is naive — vintages overlap (weekly lists, 21-session horizon), so the s.e. is
  too small and the t-statistic now shown overstates significance. Block-bootstrap or Newey–West (lag ≈ h ÷ list step) per model.
Add only with the lanes already listed: PR-AUC (average precision — more telling than ROC-AUC at a 2.4% base rate) and ECE
  (calibration error; M-020's isotonic step deserves its own proof) with the OOF-score lane; per-feature CSI with the PSI lane;
  live information ratio of excess (mean ÷ sd across vintages) once vintages mature (most rankers are "early").
Not worth it: accuracy / balanced accuracy / MCC (threshold metrics at 2–17% base rates; precision@k covers the operating point),
  log loss (duplicates Brier for this audience), RMSE / Mincer–Zarnowitz for a single forecaster, max drawdown and Sharpe of pick
  lists (lists, not books), IC-decay curves (research, not a scorecard), governance counts (already in triggers).

## Iteration 4 (2026-10-08) — owner: "identify gaps in your recommendation, then build it"
Gaps found in 3b before building:
1. Lift's base rate must share the precision figure's window. M-020's base_rate row (17.47%, all cohorts) is not the base of its
   precision (gate window; its own vs says "base 13.46%"). Rule built: base = the precision row's numeric vs, else "base N%" in
   its vs text, else no lift. Never the base_rate row.
2. Turnover in 3b was computed from the persisted tracking subset (capped rows) — the engine computes it from the full outputs
   history. Irregular cadence (M-001: lists 3 days apart, then a month) makes pairs incomparable — only pairs within ½–1½× the
   model's modal step count. Lists under 5 names (M-011, ~2 names) read 100% trivially — null with a reason. Turnover has no
   better direction — shown as a plain number, no bar, no colour, tip says "not performance".
3. The decile spread exists only in M-022's record and its unit had to be confirmed before declaring it.
4. The live s.e. was naive (the engine's own docstring said so) and the t-statistic shown since iteration 3 overstated
   significance. Built first: Newey–West on the vintage series (lag = ⌈h ÷ step⌉ − 1, Bartlett weights), naive fallback when
   n < lag + 3, both values kept, method and lag stated in the live tip.
Built: engine lane E (NW s.e. + turnover in perf_std.live; derived lift_k; spread_h declared on M-022; vocabulary v3; schema
v4.3; tests) and UI (Churn column in the Compare and All sets, lift caption under precision@k, s.e. method in the live tip).
Deferred unchanged: PR-AUC/ECE (OOF-score lane), CSI (PSI lane), live information ratio (until vintages mature).
