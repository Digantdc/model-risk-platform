# MODEL HUB wave 2 — state + resume protocol (started 2026-09-03)

Resume rule: read THIS file only; never replay a transcript. Lanes write `state/LANE_<X>.md`
(≤25 lines: done / outputs / open). Localhost only (`sp500-dashboard/.deploy-hold` stays).

## Refined prompt (owner ask 2026-09-03, made precise)
1. CLASSIFY: add a MODEL vs TOOL classification to the Models tab, grounded in the regulatory
   definition (SR 11-7 → verify the "SR 26-2" successor the tiering policy cites; PRA SS1/23 DQMs;
   OSFI E-23; MAS; RBI; others). Owner's prior: DCF/WACC = tools that calculate; ML prediction =
   model; "other criteria too" → build the test, apply it, show the reasoning, then deploy.
2. DOCUMENT: every model behind the Companies tab and the Options tab gets Moonshot-parity
   governance: MODEL_CARD.json (summary/development/validation/tiering/cadence/classification/
   frequency/outputs) + DEVELOPMENT.md + VALIDATION.md, registered on the platform, visible at
   http://127.0.0.1:8799/#mrm. If a component publishes no ranked output, the Outputs view says
   "empty" rather than inventing one. Every other model-like engine on the dashboard is at least
   registered (stub card) so the tab houses ALL models.
3. FREQUENCY: the inventory row (the "brief" in the owner's screenshot) gains a Frequency column
   (scoring daily/weekly/monthly…, retrain, revalidation) with a filter.
4. RECOMMEND (separately, in the reply): how to reposition the tab so it reads as the home of all
   models (name, IA, cross-links, what to fold in).
5. Token efficiency + speed: parallel lanes, compact prompts, state files, no re-reads,
   detached runs for anything long.

## Contract additions — MODEL_CARD.json schema v3 (engine passes through, derives when absent)
```
"classification": {
  "class": "model" | "tool",
  "subtype": "ml" | "structural" | "rule" | "calculator" | "data" | "report",
  "tests": {"estimates_unknown": bool, "theory_assumptions": bool, "decision_use": bool, "fitted_to_data": bool},
  "rationale": "≤240 chars — why this class, citing the failing/passing test",
  "feeds": ["M-002"],            // tools: models that consume this tool's output
  "review_as_model": false,      // DQM flag (PRA SS1/23): tool that is material/sensitive → tiered like a model
  "override": null | {"class": "...", "by": "owner", "date": "YYYY-MM-DD", "why": "..."}
}
"frequency": {
  "scoring": "intraday|daily|weekly|monthly|quarterly|on-demand|n/a",
  "scoring_note": "which job/clock, e.g. 06:15 SGT run_all.sh",
  "data_refresh": "daily|weekly|…",
  "retrain": "monthly|quarterly|semi-annual|annual|n/a (no fitted parameters)",
  "revalidation": "6m|12m|24m|36m",   // engine fills from tier when absent
  "monitoring": "…"                    // engine fills from tier when absent
}
```
Decision test (order matters; first "no" ⇒ tool):
 T1 estimates_unknown — output is an estimate/prediction of an unknown or uncertain quantity
    (future return, probability, unobservable fair value / implied parameter), not a restatement of inputs.
 T2 theory_assumptions — applies statistical/economic/financial/mathematical theory with assumptions
    or fitted parameters that could be wrong (simplifies reality). Any data-fitted component
    (ML, regression, calibration, thresholds tuned on a backtest) ⇒ T2 = yes and fitted_to_data = yes.
 T3 decision_use — output changes a decision (screen membership, rank, size, entry/exit, hedge).
 Model subtypes: ml (fitted) · structural (theory maths with embedded assumptions: DCF fade path,
 DDM, BSM, EVA) · rule (threshold signal validated/tuned on data). Tool subtypes: calculator
 (deterministic formula on known inputs; assumptions are explicit inputs, e.g. WACC, ratios, PSI) ·
 data (pipeline/dedupe/ETL) · report (aggregation, leaderboard, dashboard face).
IDs: models keep `M-###`; tools get `T-###`. Both live in the same inventory.

## File layout for dashboard-native cards
`sp500-dashboard/models/<ID>/MODEL_CARD.json` + `DEVELOPMENT.md` + `VALIDATION.md`
 (+ `export_outputs.py` writing `outputs.json` from web/data when a ranked list exists).
Registry: `model-risk-platform/pipeline/models_registry.json` gains
 `"include": ["sp500-dashboard/models/*/MODEL_CARD.json"]` (auto-discovery; relative to `<project root>`,
 the folder the repos are cloned beside, since 2026-09-24).
Runner: `sp500-dashboard/pipeline/export_model_outputs.py` runs every `models/*/export_outputs.py`
 before engine_models in run_all.sh.


## Classification refinement (from docs/MODEL_VS_TOOL_AND_REGULATIONS.md, 2026-09-03)
SR 26-2 (Fed/OCC/FDIC, 17 Apr 2026, supersedes SR 11-7 + SR 21-8) adds "complex" to the definition and
excludes simple arithmetic/spreadsheets and deterministic rule-based processes. So the test gains
 T0 complex — not simple arithmetic or a fixed deterministic rule (SR 26-2); and two rules:
 (a) classify the ESTIMATION STEP, not the arithmetic wrapper (BSM/WACC are tools when the vol/beta
     they consume is an input; the fitted vol forecast feeding them is the model);
 (b) data-tuned thresholds are fitted parameters ⇒ backtested screens are rule MODELS, not tools.
 Materiality override: a deterministic method that is material or input-sensitive is inventoried as a
 tool with review_as_model=true (PRA SS1/23 "DQM"; SR 26-2 immaterial-model tier).

## ID table + verdicts (single source; lanes write these cards)
| ID | Name | Lane | Class · subtype | Status | Outputs | Materiality × complexity (guide) |
|---|---|---|---|---|---|---|
| M-002 | Capital reverse-DCF & ROIC engine | C | model · structural (BORDERLINE: self-generated fade/terminal assumptions, ranks 10k names; owner prior = tool → override field available) | production | empty (verdict chips, no list) | Medium × Medium (feeds M-003 → note High rule; state both, apply policy literally) |
| M-003 | Valuation Lens Suite (8 lenses + 19 FV context models) | C | model · structural, fitted routing (fitted_to_data true) | production (context; heat on 2 edge cells) | empty | Medium × Medium |
| T-001 | Fundamentals pipeline & composites | C | tool · data | production | n/a | Low × Low; feeds M-002,M-003,M-011 |
| T-002 | Cost-of-capital calculator (WACC/ROIC/CoD, markets.py) | C | tool · calculator, review_as_model=true | production | n/a | Medium × Low; feeds M-002,M-003 |
| T-003 | Countries board (+ world-cap dedupe, GDP) | C | tool · report | production (weighted-family bias open) | n/a | Low × Low |
| T-004 | Sector rotation & leaderboard | C | tool · report | production | n/a | Low × Low |
| M-004 | Options strategy tags (US + NSE) | O1 | model · rule (thresholds tuned on audit) | production | empty | Medium × Medium |
| M-005 | Options Picks structure selector | O1 | model · rule | production (structures unvalidated) | YES ranked (options_picks.json) | Medium × Medium |
| M-006 | Option Lens Suite V/E/S/T/F/X | O1 | model · ml (HAR-RV OLS, AR(1)) | production (4 of 6 cells hold) | empty (per-row reads) | Medium × High |
| T-005 | Options chain / IV / OI pipeline (IBKR + NSE) | O1 | tool · data | production | n/a | Low × Medium; feeds M-004..M-010 |
| T-006 | Options tag audit harness | O1 | tool · report (validation harness) | production | n/a | Low × Medium |
| T-007 | IV history fetch | O1 | tool · data | production | n/a | Low × Low; feeds M-004,M-006,T-006 |
| M-007 | Wing pricing SHAPE × VOL | O2 | model · ml (empirical touch odds) | production (diagnostic) | YES ranked wing_edge excl. deal_pinned/drift_driven, thesis = shape/vol | Low × Medium |
| M-008 | Strategy Board (24 structures, P_emp − P_model) | O2 | model · structural, fitted_to_data true | research (NO forward P&L test) | YES ranked edge_pp | Medium × High |
| M-009 | Option pricing models (Model Lab pricer) | O2 | model · structural (BSM/BAW/CRR/smile) | production (pricing only, no edge claimed) | empty | Low × Medium |
| M-010 | Dealer gamma / OI positioning (GEX) | O2 | model · structural (sign assumption; unvalidated) | production-diagnostic | empty | Low × Medium |
| M-011 | Daily Picks two-track screen | S | model · rule | production | YES ranked (picks.json rank/track) | Medium × Medium |
| M-012 | High/Low retest strength (logistic) | S | model · ml | production (confirmed edge; Picks veto) | empty | Medium × Medium |
| M-013 | Gap board | S | model · rule | production | empty (board, not list) | Low × Low |
| M-014 | Swing setup score | S | model · ml (composite, decile base rates) | retired → heuristic | empty | Low × Medium |
| M-015 | Chart patterns | S | model · rule | context-only (0/36) | empty | Low × Low |
| M-016 | Candle patterns | S | model · rule | context-only (0/15 BH) | empty | Low × Low |
| M-017 | MA episodes | S | model · rule | retired | empty | Low × Low |
| M-018 | Volume records base rates | S | model · ml (empirical-Bayes) | production-context | empty | Low × Low |
| T-008 | IBD scoreboard | S | tool · report | production | n/a | Low × Low |
| T-009 | Paper tracker | S | tool · report | production (private) | n/a | Low × Low |
| T-010 | Macro gauges | S | tool · data | production | n/a | Low × Low; feeds M-009 (rf) |
| T-011 | FX board | S | tool · calculator | production | n/a | Low × Low |
Frequency facts: Companies engines = daily (run_all 22:30 SGT + 06:15 close refresh; India 12:00); Options = daily on US
sessions (run_options.sh ladder 21:35–05:05 SGT); Picks = daily 21:00 SGT US / 10:45 India; Gap = intraday q15min;
retrain = "n/a (no fitted parameters)" for structural/rule cards unless thresholds are re-tuned on a re-audit
(then "on re-audit (semi-annual)"); M-006 HAR coefficients frozen 2024-08 → retrain "annual"; M-012 logistic → per tier.

## Lanes (2026-09-03)
- R  regulations + model-vs-tool research → docs/MODEL_VS_TOOL_AND_REGULATIONS.md (agent, running)
- I  dashboard inventory → scratchpad INVENTORY.md (agent, running)
- E  engine/schema/policy/validator/registry-include/exporter runner (model-risk-platform + run_all hook)
- U  UI: Class + Frequency columns/filters, policy sections, tool page variant, empty outputs, docs view
- C  Companies cards (Capital, Valuation Lens Suite, WACC/ROIC calculators, sector/country reports)
- O  Options cards (option lenses, strategy tags/picks, wings, dealer gamma, IV history, pricer, India)
- S  stub cards for the remaining engines (picks, gap, ibd, swing, chartpat, candles, ma, volume, …)
- Main: classification verdicts, policy regulation rows, engine run, localhost verify, memory, reply.

## Status
- [x] R · [x] I · [x] E (see state/LANE_E.md) · [ ] E · [ ] U · [ ] C · [ ] O · [ ] S · [ ] engine run · [ ] localhost verify · [ ] reply

## Relaunch note (2026-09-03 11:20 IST)
All six lanes were cut off by the session rate limit at ~03:10; E finished (LANE_E.md), U wrote nothing, C/O1/O2 left partial
cards (M-002 card+dev doc; M-004 card; M-005 card+exporter; M-007/M-008 cards+exporters, cap errors), S nothing. Fresh lanes
relaunched from the brief. Card rules learned from the validator: rationale/verdict ≤240 chars; frequency.retrain must be one of
monthly|quarterly|semi-annual|annual|"n/a (no fitted parameters)" (nuance goes in frequency.retrain_note).
TODO before the FINAL engine run: delete today's M-005/M-007/M-008 snapshots from sp500-dashboard/data/model_outputs.json (they were
persisted at 11:19 from half-built exporters), then run `python3 pipeline/engine_models.py` once.

## Findings surfaced by the card lanes (relay to owner)
- O1/M-006 H-1: engine_option_lenses.py RE-FITS the HAR-RV OLS every run (latest const 7.48 / 0.121 / 0.125 / 0.543) while the
  validated fit is the frozen 2021-08→2024-08 set (10.132 / 0.033 / 0.094 / 0.589) — the shipped forecaster was never tested in the
  form it ships. Carded High + condition C1. Fix = freeze coefficients in the engine or re-validate the rolling fit.
- O1/T-005: sampled OI (present on 127 of 4,021 rows) is a hard gate in M-005 (≥5,000) and M-004 (<5,000) → DQM candidate
  (review_as_model) — owner's call.
- O1: options_audit.json as_of 2026-07-31 vs iv_history.parquet to 2026-09-01 → T-006 re-run needed; cards now quote the live
  audit numbers (141,296 symbol-days / 604 names, baseline +1.33, VRP>8 +1.27, IV%ile≤10 +2.76).
- [x] O1 done (state/LANE_O1.md)
- [x] U done (state/LANE_U.md; app.js?v=340, styles.css?v=153; deep links #mrm/<id>/docs/dev|val)
- [x] C done (state/LANE_C.md). Notes: T-002 (review_as_model) carries a full rated validation because the validator rejects n/a for
  DQM-flagged production tools — intended behaviour (DQM = treated like a model), keep. M-003 retrain = annual (route→lens map and
  tiers are re-derived per fiscal year). T-001 review_as_model left false though it feeds 3 models — owner question. Doc-vs-code:
  cost_of_debt_q already implements the debt_scale fix but CAPITAL_METRICS_AUDIT.md §4.1 still lists it open → fix the audit doc.
- [x] O2 done (state/LANE_O2.md). Notes: M-009 live American pricer is Bjerksund-Stensland; the binomial (Leisen-Reimer, not CRR) is
  only in optmodels.py's self-test — correct the shorthand if reused. M-010 fitted_to_data=false (fixed conventions). Stale
  11:19 vintages for M-005/M-007/M-008 still in data/model_outputs.json → delete before the final engine run.
- [x] S done (state/LANE_S.md) · [x] final engine run 2026-09-03 (29 entries: 18 models, 11 tools, 0 card issues; exporters 4/4)
  · [x] localhost verified (#mrm inventory, #mrm/T-002 tool page, #mrm/policy sections, #mrm/M-002/docs/dev viewer) · [ ] owner review → publish

## Wave 3 (2026-09-03 afternoon) — readability + repositioning (owner feedback on the v3 screenshot)
Spec: docs/MODELS_UI_SPEC_v4.md (refined prompt, patterns borrowed, KPI row + details panel, Scope All|Models|Tools beside
Overview|Governance|Full, density, Group by "Where it runs"/Class, wide Problem column, Method name + detail, IN/OUT lines,
Governance cell = status_kind + tier + rating_short). Owner mid-turn decision: implement ALL repositioning recommendations, but the
Companies face is renamed "◇ Valuation Models" (not "Lenses"). Lanes: K (sonnet) = summary.method_name/inputs_short/output_short +
summary.surface on all 29 cards, engine fallbacks + rating_short/status_note, pipeline/decisions.json (D-001..D-006) → feed
decisions[] · V1 (opus) = inventory v4 inside the MRM block + Decisions sub-view + grouping · V2 (opus) = nav "Model Hub", face
"◇ Valuation Models", Model Lab → "Option Pricer" folded under M-009 (hidden from nav, breadcrumb, #models route kept), ID badges
on every backed tab/face.
- [ ] K · [ ] V1 · [ ] V2 · [ ] engine run · [ ] localhost verify · [ ] reply
- [x] V2 done (state/LANE_V2.md; app.js?v=342 / styles.css?v=155; Model Lab hidden from nav, #models kept, badges via mrmBadge)
- [x] K done (state/LANE_K.md; the addendum was executed by the main session instead: summary.surface on 29 cards, M-009 renamed
  "… — Option Pricer", pipeline/decisions.json D-001..D-006, engine emits decisions[] / meta.counts.open_decisions / decisions_open)
- [x] V1 done (state/LANE_V1.md; app.js?v=349 / styles.css?v=163) · [x] engine run · [x] localhost verified (KPI row, scope/columns/
  density/group, wide Problem, Decisions view with 6 items, nav "Model Hub", no "Model Lab" in nav; residual "Model Lab" strings in
  cards/docs replaced with "Option Pricer" and feed regenerated) · [ ] owner review → publish
Open (V1): facet/select counts are inventory-wide, not scope-relative; Category select dropped from the toolbar (still in Full + search).
- [x] PUBLISHED 2026-09-03 (owner: "push it on markets.digantdc.com"): .deploy-hold released, deploy_public.sh OK (86 files uploaded), live checks passed on markets.digantdc.com — app.js?v=352, nav Model Hub + Macro, mrm_models 18/11/6 decisions, mrm_docs served, country_macro 40 series.

## Wave 4 — ESTATE BAND (2026-09-04, shipped + deployed)
Ask: the hub opened straight onto 31 rows; owner wanted the tier framework back above the
list ("it showed the whole tier framework then listed all models in it") plus a tools
summary behind a toggle.
Verdict on the ask: the 3x3 materiality x complexity MATRIX alone is a poor summary (it is
the assignment rule, and 13 of 31 land in one cell). Shipped a TIER LADDER as the spine —
tier is what sets the cadence — with the matrix kept beside it as "how a tier is set".
Tools do NOT get a tier ladder (9 of 11 unrated, 8 at T4, so it says nothing): they are
summarised BY KIND (calculator/data/report) with what each feeds and the DQM flag.
Built in web/app.js (mrmEstateHtml + mrmTierLadderHtml + mrmToolLadderHtml +
mrmEstateVerdictHtml + mrmEstFilter, ~215 lines before mrmKpiBlockHtml) and web/styles.css
(.mrm-est-*). Order on the page: alerts strip -> KPI tiles -> ESTATE BAND -> Details facets
-> filters -> table. The tier matrix was REMOVED from the Details facets panel (the band
owns it now, no duplicate).
Behaviour: "Summarise: Models | Tools | Both" changes the band's SHAPE only, the list stays
whole (owner: "then the whole list"); clicking a RUNG filters the table AND sets the row
scope to the band's scope, so a T4 rung read under Models cannot open the 8 T4 tools;
second click clears both. ID chips open the model page. Fold state + scope persist
(dash-mrm-estopen / dash-mrm-estate). Band height: 353px models / 318 tools / 553 both.
Cache buster: app.js?v=396, styles.css?v=176. Deployed to markets.digantdc.com (verified
live: index serves v396/v176 and the band renders).
rating_short bug — FOUND AND FIXED 2026-09-04 23:15 (separate session), diagnosis corrected:
the CARDS never carried summary.rating_short; engine_models.py derives it (_rating_short /
_rating_head). The old derivation matched on the whole rating string, so M-019 "FIT WITH
CONDITIONS" was chopped to "FIT WITH CONDI" and M-005 "NOT VALIDATED (structure, direction,
strikes) — FIT FOR LIMITED USE (…)" matched LIMITED before NOT VALIDATED. Now matched on the
HEAD (everything before the first ' — ' / ' · ' / '('), so a card that leads with the failure
is rated on the failure: M-005 -> NOT VALIDATED, M-019 -> LIMITED. All 31 entries are inside
the five-value vocabulary; mrmRatingShort() in app.js already agreed and needed no change.
Live effect: the estate verdict now reads "2 live, unvalidated M-005 M-010" (was 1) and the
T2 rung reads LIMITED 7 / NOT VALIDATED 2. Deployed and verified on markets.digantdc.com.

## Symbol clicks → Competitor Analysis (2026-10-07, shipped + deployed)
Owner ask: a symbol on a model's Outputs (and the pick chips) should open that company's
Competitor Analysis, not a Markets search. Done in the Cockpit's app.js: mrmOpenCompany routes to
the Competitor Analysis layer (cvGo) when company.js is on the build and Markets carries the symbol;
the ▦ Fundamentals search stays as the fallback. Back returns to the hub page. Cockpit commit 890a2cf, app.js ?v=443.
