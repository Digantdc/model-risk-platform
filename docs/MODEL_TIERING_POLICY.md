# Model Tiering & Lifecycle Policy — personal trading-model platform (v1.5, 2026-10-26)

Aligned to SR 26-2 (Federal Reserve, Apr 2026, successor to SR 11-7): validation and review
intensity scale with **materiality** and **complexity**; cadence is risk-driven rather than a
fixed annual clock; complex/ML models get explicit monitoring triggers. Scaled to a personal
book: "materiality" means capital and decision criticality for the owner, not regulatory capital.
Citation status: SR 26-2 (Fed/OCC/FDIC, 17 Apr 2026) is recorded with sources in
`docs/MODEL_VS_TOOL_AND_REGULATIONS.md`; final verification before deploy is open (see
`policy.json → regulation_verification_note`). The jurisdiction table lives in `policy.json → regulations[]`.

## 0. Model vs tool — what belongs in this inventory (v1.1, 2026-09-03)
Everything model-like on the dashboard is registered here, models **and** tools: the inventory
exists to be complete. The class decides the treatment, not the membership. Machine-readable
form: `pipeline/policy.json → classification_test`; the card records it in `classification`.

**Decision test — in order; the first "no" makes the entry a tool.**
| | Test | Question |
|---|---|---|
| T0 | `complex` | complex — not simple arithmetic, a spreadsheet lookup or a fixed deterministic rule (SR 26-2 definition, Fed/OCC/FDIC 17 Apr 2026, supersedes SR 11-7) |
| T1 | `estimates_unknown` | output is an estimate/prediction of an unknown or uncertain quantity (future return, probability, unobservable fair value / implied parameter), not a restatement of inputs |
| T2 | `theory_assumptions` | applies statistical/economic/financial/mathematical theory with assumptions or fitted parameters that could be wrong (simplifies reality). Any data-fitted component (ML, regression, calibration, thresholds tuned on a backtest) ⇒ T2 = yes and `fitted_to_data` = yes |
| T3 | `decision_use` | output changes a decision (screen membership, rank, size, entry/exit, hedge) |

Rules: **(a)** classify the *estimation step*, not the arithmetic wrapper — BSM and WACC are tools
when the vol / beta they consume is an input; a fitted vol forecast feeding them is the model.
**(b)** data-tuned thresholds are fitted parameters, so a backtested screen is a **rule model**.
**(c)** materiality override (DQM, PRA SS1/23): a tool that feeds a model's inputs, sizes
positions or moves capital carries `review_as_model: true` and is tiered, validated and monitored
like a model while keeping its `T-` id. The owner may overrule the test (`classification.override`
= who / when / why); the engine applies it and keeps the test outcome visible beside it.

Subtypes — model: `ml` (ML/Stat: RF, GBM, OLS/logistic, empirical-Bayes fits) · `structural`
(theory maths with embedded assumptions: DCF fade path, DDM, BSM, EVA) · `rule` (threshold signal
validated/tuned on data). Tool: `calculator` (deterministic formula on known inputs; assumptions
are explicit inputs — WACC, ratios, PSI) · `data` (pipeline/dedupe/ETL) · `report` (aggregation,
leaderboard, dashboard face).

**Treatment.** Models: tiered (§3), validated, monitored and retrained on the tier clock (§4).
Tools: registered, reviewed (inputs, formula, reconciliation to a reference) on the tier's
re-validation clock, not validated — the card says `validation: {"status": "n/a", "note": …}` —
and never retrained unless a parameter is fitted. IDs: models `M-###`, tools `T-###`, one
inventory, models listed first. Reasoning and worked examples: `docs/MODEL_VS_TOOL_AND_REGULATIONS.md`.


## 1. Materiality rating
| Rating | Criteria (any one qualifies) |
|---|---|
| High | Drives ≥25% of deployed capital, or sizes/exits positions automatically, or errors are hard to reverse (options, leverage), or feeds other models |
| Medium | Drives 5-25% of capital or a dedicated sleeve; human review before every trade; errors reversible within a month |
| Low | Research/screening only, <5% of capital, or informational overlay to a human process |

### 1a. Structural discount (v1.5, 2026-10-26 — owner decision D-001)
Machine form: `pipeline/policy.json → materiality_discount`. Materiality drops **one level, High → Medium**,
when all three hold:
1. the entry is a **structural model** (`classification.subtype = structural`) or a **tool reviewed as a
   model** (`classification.review_as_model = true`, the DQM case of §0 rule (c));
2. the card declares **`classification.fitted_parameters = "none"`**: no number is estimated from data by
   fitting or optimisation (regression/ML coefficients, weights, a calibration map, a threshold tuned on a
   backtest, rule (b)). Data-selected design choices that are frozen and re-examined only at re-validation
   (a base period, a horizon) go in `classification.frozen_choices`, so the data contact stays visible;
3. the card declares **`materiality.human_reviewed = true`**: a person reviews every decision the output
   informs, nothing is sized, entered or exited automatically, and the positions are reversible within a
   month (no options, no leverage).

Only High is discounted, and never to Low (Low is defined by use). `ml` and `rule` subtypes never qualify.
Scope confirmed 2026-12-10 (owner decision D-013): condition 1 deliberately includes tools reviewed as models
(T-001 therefore stays Tier 3). A tool that fails condition 3 (options or leverage downstream) is never
discounted; owner decision D-012 rates such a data tool at the level of the models it feeds (T-005: Medium,
recorded as a card override).
Why: the High triggers "feeds other models" and "≥25% of capital" price how far an error travels. A
deterministic engine has no estimation error, overfit or parameter drift for monthly PSI, an outcome loop or a
challenger to catch; its errors are implementation or assumption errors, caught by reconciliation (round-trip
asserts, nightly QA identities) and the dated review. Automatic sizing and hard-to-reverse exposure stay High.
The card keeps the literal reading as `materiality.base_rating` and the effective one as `materiality.rating`;
the engine recomputes the rating (`validate_card.materiality_discount`) and flags a card that disagrees.
First applied 2026-10-26: M-002 (High → Medium, Tier 1 → 2) and T-001 (flagged `review_as_model` by D-002;
High → Medium, Tier 3).

## 2. Complexity rating
| Rating | Criteria (any one qualifies) |
|---|---|
| High | ML ensemble or deep model; point-in-time data engineering; probability calibration; ≥30 features; regime-dependent behaviour; dependency on ≥2 external data pipelines |
| Medium | Statistical/ML with <30 features, single data source, no calibration layer; or rule engines with tuned thresholds on backtests |
| Low | Deterministic screens, arithmetic ratios, documented heuristics |

## 3. Tier matrix (materiality × complexity)
| | Complexity High | Medium | Low |
|---|---|---|---|
| **Materiality High** | Tier 1 | Tier 1 | Tier 2 |
| **Medium** | Tier 2 | Tier 2 | Tier 3 |
| **Low** | Tier 3 | Tier 3 | Tier 4 |

## 4. Cadence by tier
| Tier | Retrain | Independent re-validation | Monitoring | Validation scope |
|---|---|---|---|---|
| 1 | monthly (≤1m) | 6 months | monthly PSI + outcome loop + challenger | full (replication, backtest, stress, sensitivity, calibration) |
| 2 | quarterly (≤3m) | 12 months | monthly PSI + outcome loop | full |
| 3 | semi-annual (≤6m) | 24 months | quarterly outcome check | targeted (backtest + stability) |
| 4 | annual (≤12m) | 36 months or on trigger | annual / on trigger | light (documentation + benchmark) |

**Triggers that pull cadence forward regardless of tier:** score/feature PSI > 0.25 in any month
or > 0.10 sustained 3 months; realized hit rate at the card's declared horizon (`target_hit_h` when a
`target_return` is declared, else `hit_h`, the share of picks beating the benchmark; v1.2) below the validated floor for 3
consecutive matured cohorts; a High observation opened; material change to data source,
universe, label, or feature set; regime gate closed > 6 months (re-validate before re-opening).

**Champion/challenger discipline:** every challenger gets a forced promote/retire decision
within 60-90 days of parallel scoring; unresolved challengers are retired. **Composite models:**
any signal that combines two or more registered models (ensembles, overlays, gated baskets)
is registered as its own inventory entity with explicit dependencies, so lineage never breaks
when models start feeding each other. Background and sources: `docs/MRM_GUIDANCE.md`.

## 5. Lifecycle states
`development → validated → production → monitoring (steady state) → retired`. A model may not
enter production without a validation rating of at least RELIABLE WITH CONDITIONS and all
High conditions assigned an owner and due date.

## 6. Identifiers and versioning
Model ID `M-###`, tool ID `T-###` (one registry sequence each, never reused; class per §0);
asset-class/category are attributes, not part of the ID. Versions `v1, v2, …` = any change to data, features, label, protocol, or
retrain cutoff; each version records its metrics, cutoff and validation status. Model card =
`MODEL_CARD.json` in the model's repo (single source of truth for the platform).

## 7. Report ratings (validation)
FIT FOR PURPOSE · FIT FOR LIMITED USE / RELIABLE WITH CONDITIONS · NOT RELIABLE.
Observation severity: High = changes how outputs are used; Medium = materially qualifies,
bounded impact; Low = documentation/robustness.

## 8. Performance metric standard (v1.4, 2026-10-08; machine form: `pipeline/policy.json` → `metric_standard`)

One number cannot compare a forecaster with a ranker, so every entry carries one **spine** (rating, horizon, sample, as-of,
measurable-since) and one **class block**. The card declares `perf_class`, `horizon_sessions`, `benchmark`, `target_return`,
`summary.features`, `development.period` and `development.performance.standard` (≤7 rows, first row = primary metric):

| Class | Declared keys (primary first) | Live read (engine, pick-publishing entries only) |
|---|---|---|
| ranker | rank_ic · icir · excess_h · spread_h · hit_h · precision_k · lift_k · n_obs | excess vs SPY at h ± s.e. (Newey–West when lists overlap), beat share, hit_h, target_hit_h, IC when the full score is persisted, list turnover (neutral) |
| classifier | auc · precision_k · lift_k · brier · gini · ks · bss · recall_k · f1_k · base_rate · n_obs | same live block when the model publishes picks |
| forecaster | loss_ratio (vs naive) · dm_p · bias · n_obs | none |
| pricing | repl_err_median · repl_err_p90 · roundtrip_err · n_obs | none |
| descriptive | coverage_pct · cells_tested · cells_surviving · edge_pp · n_obs | none |
| tool | none | freshness, coverage, run state |

Rules: numbers come only from the model's own development/validation record, with a `source`; a metric the record lacks is
`measurable: false` with a reason, never a blank or a guess; the live read is close→close at `horizon_sessions` sessions after the
snapshot close (the open-ended "now" read is kept beside it); a vintage counts as matured only after h sessions of closes.
Since v1.3 the engine also derives two classifier rows from the card's own numbers, shown after the declared rows: Gini
(2·AUC − 1) from the auc row and Brier skill (1 − Brier / base-rate Brier) from the brier row and its base rate. The Model
Hub's Scorecard segment (`#mrm/scorecard`) renders the spine and the class block for all entries.
Since v1.4 Lift@k (precision@k ÷ base rate, in ×) is derived the same way from a precision row that names its base rate.
A ranker may declare the decile spread (top-decile minus bottom-decile mean return at h, in pp).
The live excess s.e. is Newey–West when lists closer than h sessions apart overlap; the naive s.e. is kept beside it.
List turnover (the median share of each list that is new against the previous one) is shown as a neutral figure: neither high nor low is better.
