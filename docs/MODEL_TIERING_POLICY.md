# Model Tiering & Lifecycle Policy — personal trading-model platform (v1.0, 2026-09-01)

Aligned to SR 26-2 (Federal Reserve, Apr 2026, successor to SR 11-7): validation and review
intensity scale with **materiality** and **complexity**; cadence is risk-driven rather than a
fixed annual clock; complex/ML models get explicit monitoring triggers. Scaled to a personal
book: "materiality" means capital and decision criticality for the owner, not regulatory capital.

## 1. Materiality rating
| Rating | Criteria (any one qualifies) |
|---|---|
| High | Drives ≥25% of deployed capital, or sizes/exits positions automatically, or errors are hard to reverse (options, leverage), or feeds other models |
| Medium | Drives 5-25% of capital or a dedicated sleeve; human review before every trade; errors reversible within a month |
| Low | Research/screening only, <5% of capital, or informational overlay to a human process |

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
or > 0.10 sustained 3 months; realized top-decile hit rate below the validated floor for 3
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
Model ID `M-###` (registry sequence, never reused); asset-class/category are attributes, not
part of the ID. Versions `v1, v2, …` = any change to data, features, label, protocol, or
retrain cutoff; each version records its metrics, cutoff and validation status. Model card =
`MODEL_CARD.json` in the model's repo (single source of truth for the platform).

## 7. Report ratings (validation)
FIT FOR PURPOSE · FIT FOR LIMITED USE / RELIABLE WITH CONDITIONS · NOT RELIABLE.
Observation severity: High = changes how outputs are used; Medium = materially qualifies,
bounded impact; Low = documentation/robustness.
