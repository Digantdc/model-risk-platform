# Model Risk Management (MRM) Guidance — Research Notes

Research pass for a personal MRM platform layered onto the trading dashboard (~100 models: equities,
options, macro/FX). Not a compliance exercise — the goal is borrowing bank MRM structure to catch
silent model decay before it costs money.

## 1. SR 26-2 and peer guidance

**SR 26-2** (Fed/OCC/FDIC, issued April 17, 2026) supersedes **SR 11-7** (2011) and **SR 21-8** (2021
BSA/AML models). Formally binds Fed-regulated banks >$30B assets, but is now the reference standard cited industry-wide.

- **Narrower model definition**: simple calculators, deterministic tools, and many spreadsheets can
  fall outside formal MRM scope — only things with estimation/judgment risk need full treatment.
- **Model inventory**: must be "comprehensive, dynamic," giving enterprise-level visibility into
  *dependencies, concentrations, and performance* — not a static list; metadata should be structured/machine-readable, not descriptive prose.
- **Tiering**: materiality = exposure × purpose/reliance; "purpose, exposure, inherent risk, and
  reliance determine control rigor." Replaces SR 11-7's uniform annual-cycle default.
- **Validation/re-review cadence**: no longer defaults to annual — frequency should track
  materiality, and strong continuous monitoring can justify *less frequent* formal validation even
  for Tier-1 models. A lighter annual check of environment/data/assumptions still applies broadly.
- **Monitoring triggers**: outcomes-based; must "detect drift, degradation, and changed conditions"
  before escalation, via threshold-based automated alerts rather than only periodic point-in-time review.
- **ML/complex models**: classical/statistical ML stays in scope. **Generative and agentic AI are
  explicitly excluded** from SR 26-2 (called "novel and rapidly evolving") — but agencies expect
  existing MRM principles applied to them anyway pending separate guidance.

Peer regimes (one line each):
- **OCC 2011-12** — the original joint guidance still framing model definition, the three validation
  pillars (conceptual soundness, ongoing monitoring, outcomes analysis), and governance roles.
- **PRA SS1/23** (UK, effective 2024) — five principles: model identification/risk classification,
  governance, development/implementation/use, independent validation, and model risk mitigants
  (e.g., management overlays as a formal, tracked mitigant class).
- **MAS** (Singapore) — no dedicated model-risk letter; governed under general Risk Management
  Practices / Technology Risk Management guidelines with a proportionality principle (a separate AI
  risk guideline was in consultation in early 2026). Thinner/less codified than the US/UK regimes.

## 2. Model tiering practice

**Materiality dimensions**: exposure / capital-or-P&L impact; decision criticality (fully automated
vs. advisory input to a human); regulatory or reporting use; usage breadth (how many portfolios/
business lines/users depend on it, i.e. concentration risk if it breaks).

**Complexity dimensions**: methodology opacity (transparent rule/regression vs. black-box ML or
ensemble); data novelty (established structured data vs. novel/unstructured/alt-data); ML vs.
rules-based; dependency chains (standalone vs. feeding, or fed by, other models — cascading risk).

**Typical matrix** (materiality × complexity, each Low/Med/High, collapsed to tiers):
- **Tier 1**: high materiality + high complexity → independent validation, most stringent controls.
- **Tier 2**: one dimension high, one low → proportionate/moderate controls.
- **Tier 3**: low + low → streamlined, self-attestation-heavy.
- **Tier 4** (some frameworks): out-of-scope tools/calculators — logged, not formally validated.

**Typical cadence by tier** (synthesized, varies by shop):
| Tier | Validation | Monitoring | Retrain/recalibrate |
|---|---|---|---|
| 1 | ~1–2 yrs, or continuous-monitoring-justified longer | continuous + quarterly formal review | on drift trigger or annually |
| 2 | ~2–3 yrs | monthly/quarterly | on drift trigger |
| 3 | ~3–5 yrs ("full scope") | annual/ad hoc | rarely, on failure |
| all | — | light annual environment/data/assumptions check regardless of tier | — |

## 3. MRM platform feature inventory

Common categories across SAS Model Risk Management, IBM OpenPages, and ValidMind (Modelscape and
Yields.io feature detail wasn't available in the pages fetched — Yields.io's public material centers
on tiering methodology, not a published feature list):

- **Model inventory**: centralized, versioned, permissioned; structured metadata fields (tier,
  business line, guidance mapping, owner/validator, last-validated date, status).
- **Lifecycle states**: proposed → development → validation → approved/active → conditional use →
  monitoring → retired. IBM OpenPages exposes this as a dashboard of status / change-requests-in-
  process / open challenges / assigned tasks.
- **Workflow/approvals**: configurable routing by tier; sign-off artifacts tied to a specific model
  *version*, not a standalone memo; escalation paths for overdue items.
- **Documentation templates**: pre-built, mapped to specific regimes (ValidMind explicitly targets
  SR 11-7 / SS1/23 / EU AI Act report formats).
- **Validation findings tracker**: issues/concerns/remediation through a structured review process
  with severity and due dates ("effective challenge" tracking).
- **Attestation**: periodic owner/validator sign-off; immutable audit trail of all governance activity.
- **Monitoring dashboards**: red/yellow/green breach status per metric (IBM pattern); automated
  alerts; ValidMind ships 200+ pre-built tests (drift, outlier detection, etc.).
- **Lineage/versioning**: model version history tied end-to-end from dev to production.
- **Dependency maps**: SAS explicitly visualizes "network maps of interconnected models" plus heat
  maps highlighting concentration risk.
- **Data-source catalog / audit trail**: structured capture of what feeds each model, immutable log
  of governance actions.

## 4. UI/UX patterns

- **Inventory dashboard**: tier × lifecycle-state heatmap (rows = tier, columns = state, cell =
  count/color); a due-date calendar for validations/attestations coming due; a findings-aging view
  (open items bucketed by days-open, oldest first, color escalates like overdue AR).
- **Model cards**: the atomic unit linked from every dashboard row — tier, business line, guidance
  version, owner/validator, last-validated date, surfaced as tags (not prose) so they're filterable
  and drive alerting thresholds directly.
- **Comparison views**: champion vs. challenger side-by-side on the same metric set (AUC/precision/
  recall/cost/latency) to support a promote/retire decision.
- **Monitoring charts**: four standard dimensions — discrimination, calibration, stability, overrides.
  **PSI** (Population Stability Index) is the standard drift metric: >0.1 = attention, >0.25 =
  investigate/escalate. Segment-level distributions plus tail-specific monitoring (extremes move
  first) catch decay before headline metrics do.
- **Lineage graph**: one node-link traversal answering "what data trained this, who validated it, how
  has it drifted, what decisions used it" — avoids a cross-team evidence hunt.
- **Review cadence pattern** (from credit-risk MRM): daily = data availability/major shifts; weekly =
  stability checks; monthly = leading-indicator outcomes; quarterly = governance/change-log review.

## 5. Recommendations for this 100-model personal platform

Context: single operator, real capital, no regulator — the value is catching decay a human can't
eyeball across 100 models, not producing audit evidence.

**Priority order** (highest value first):
1. **Monitoring dashboard with drift alerts** — the single highest-leverage feature. Bank MRM exists
   because no one can manually re-check 100 models weekly; a PSI-style or noise-band alert is what
   would have caught staleness issues this project has already hit (Gateway wedge, sector mis-fills,
   stale Yahoo-basis series) *before* a dashboard silently served bad numbers.
2. **Tiered model inventory** — single source of truth so no model quietly drives a decision unnoticed.
3. **Findings/decision log** — a lightweight running log ("why trust/distrust this signal today") beats
   a formal workflow engine at this scale.
4. **Model card (one-pager)** — minimum viable metadata, not a full documentation template.
5. **Light lineage** — just "which data feed + which script version" per model, given known fragility
   (feed bans, TLS fixes, concurrent-edit risk on shared files already logged in this project's memory).

Deliberately **lower priority** at this scale: multi-user approval routing, attestation ceremonies,
regulator-mapped documentation templates — these buy audit defensibility, not personal decision quality.

**Minimum viable model card fields**: Model ID; name/one-line purpose; asset class + market(s); tier;
data source(s)/provider (TV vs. IBKR — makes the "never Yahoo" rule structurally enforced, not just
remembered); owner script/repo path + version; last-validated date + next due; key metric(s) + current
value + noise-band/threshold; status (active/paper/watch/retired); known limitations/failure modes;
dependencies (feeds into / depends on).

**ID scheme convention**: category prefix + sequence, mirroring the existing `WL_xx` watchlist
convention — e.g. `EQ-014` (single-name equity), `OPT-003` (options), `MAC-007` (macro/FX), `IDX-`
(index/sector), `UTIL-` (infra/data-quality tools like the freshness indicator or close guard).

**How needs evolve after a year of heavy use**:
- **Ensembles**: once models start combining (e.g., an RF signal + a pattern backtest + a dashboard
  score feeding one pick), the inventory needs a *composite* entity with declared component
  dependencies, or lineage silently breaks.
- **Champion/challenger**: adopt a fixed decision window (60–90 days is typical) so challengers don't
  run forever un-promoted; log every promote/retire event.
- **Retirement**: needs an explicit decommission step — "I stopped looking at it" isn't retirement;
  an un-retired model keeps serving numbers nobody trusts.
- **Drift alerts**: move from eyeballing to automated PSI/noise-band breach flags — 100 models is
  already past the threshold one person can review by hand daily.
- **Cost/benefit tracking**: log compute/API cost and maintenance time against attributed value;
  prunes models that cost more attention than they return.
- **Decision logs → outcome attribution**: first capture which model output drove which trade; once
  that log has history, retroactively tag realized P&L back to the signal(s) that drove entry — this
  is what turns "100 models" into "know which dozen are worth keeping."

## Sources

- https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm
- https://www.sia-partners.com/en/insights/publications/sr-11-7-vs-sr-26-2-model-risk-management-modernization
- https://validmind.com/blog/sr-26-2-what-every-bank-needs-to-know-and-why-acting-now-is-a-competitive-advantage/
- https://www.databricks.com/blog/model-risk-management-2026-bankers-guide-revised-interagency-guidance
- https://www.yields.io/blog/risk-tiering-prioritising-oversight/
- https://mitratech.com/resource-hub/blog/top-8-model-risk-management-mrm-software-solutions-for-2026/
- https://www.carringtonlabs.com/blog/model-monitoring-101-for-credit-risk-teams-drift-stability-and-change-control
