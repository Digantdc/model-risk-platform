# Models platform — enhancement plan (v1, 2026-09-02)

Assessment of the Models tab / MRM platform (`MODEL_CARD.json` → `pipeline/engine_models.py` → `web/data/mrm_models.json` → the
`MODELS TAB` block in `sp500-dashboard/web/app.js`) against professional MRM practice (SR 26-2 / OCC 2011-12 / PRA SS1/23 / MAS
proportionality) and modern ML-platform practice, with a ranked build backlog. Lane E owns the inventory summary-table redesign and
the `summary` card block; this plan assumes that lands and does not restate it.

## 0. Verdict first

**The platform is a strong publishing surface and a weak evidence surface.** The half that is genuinely good is the *output* half —
vintage snapshots with entry prices persisted, MFE/MAE, alpha vs SPY, vs equal-weight universe, a per-pick verdict and a "young
cohort" guard. That is better than most bank MRM tools manage. The half that is thin is everything a validator would actually open
the tool for: **there is no screen that answers "does this model work, and how do I use it today" without reading nine prose
blocks**, and **nothing on the platform evaluates the triggers the tiering policy already defines** — PSI bands are rendered but
never acted on, cadence dates are computed but never alert, observations have no owner or due date even though the policy forbids
production without them.

The cheapest large win is not new computation. `growth-model/validation/` holds 22 JSON artifacts and `results/` ~20 more
(calibration curves, capacity grid, split verification, knockout ablations, segment coverage, precision-at-k with CIs, stress by
regime). **The card wires six.** Most of Phase 1 below is rendering evidence that already exists on disk.

Top-5 to build next: (1) Development Summary, (2) Validation Summary, (3) engine v2 with card-declared panels + a card validator,
(4) calibration panel, (5) monitoring v2 with live trigger evaluation. Acceptance criteria in §5.

## 1. Current-state assessment

| Lifecycle stage | What exists today | Strength | Gap |
|---|---|---|---|
| **Inventory** | Tiles (count, by-tier, overdue retrain/validation, open High/Med, rated share), materiality×complexity matrix with model IDs plotted, 17-column table, search + category/status/tier filters, compare tick-boxes | Tier and cadence are *derived* in the engine from one policy object, not typed per model — no drift between policy and rows | Counts only; no due-date calendar, no findings-ageing view, no dependency/concentration view. SR 26-2 asks the inventory for "dependencies, concentrations and performance"; this shows none of the three |
| **Model page shell** | Header (tier, status, version, owner, materiality/complexity with rationale tooltips, cadence dates, links) + 5 sub-views | Cadence + overdue flags visible on every sub-view | No verdict strip: rating, usable-for, drift state and trigger status are not above the fold |
| **Development** | 9 prose blocks, data-source table with PIT flags/caveats, performance headline tiles + metric table + auto-rendered extra dicts, features panel (SHAP block shares, top-20 with direction) | PIT flag per data source is a real control and structurally enforces the "never Yahoo" rule; direction chips are plain-English | No summary/verdict; no protocol (CV scheme, embargo, leakage tests, seeds); no capacity/overfit evidence; no calibration; no segmentation; features are SHAP-only — no ablation, permutation, correlation clusters, IC by period, or per-feature stability |
| **Validation** | Rating banner + reliance, conditions table, 9 section blocks, observations table with severity filter and counts | Rating→colour and severity chips make the state readable at a glance | No summary/verdict ("what may I use this for"); observations are read-only, `status` is inferred by string-matching the remediation text for "closed"/"positive"; no owner, due date, ageing, evidence link or closure evidence; conditions are not tied to a version |
| **Outputs / tracking** | Recommendations (screened) + full scored universe with the scanner toolbar, per-pick tracking (12 cols), 18-column vintage scoreboard, entry prices frozen at snapshot | The best part of the platform. Realised performance is measured honestly (MFE/MAE, vs SPY *and* vs equal-weight universe, "young" flag under 20 days) | The loop is one-sided: realised outcomes are never compared to what the model **predicted** for those same picks. No cohort maturity accounting, no CI bands, no per-vintage predicted-vs-observed |
| **Versions** | Lineage list, newest first, with a free-form metrics key/value block | Version = any change to data/features/label/protocol/cutoff — the right definition, and it is documented | No diff between versions, no promote/retire event log, no challenger concept at all despite the policy mandating a forced 60–90 day decision |
| **Monitoring** | Regime line, 1–3 bar-chart series, PSI alert table with 0.10/0.25 banding and a good explanatory tooltip | PSI thresholds match the policy and the tooltip explains the read in plain English | Static: PSI has no dates and no history, so "> 0.10 sustained 3 months" cannot be evaluated. No score-distribution-vs-training, no per-feature × month heat-strip, no retrain-trigger status, no alerting anywhere |
| **Compare** | 2–4 models side by side, ~23 fixed rows + a union of headline metrics | Union of headline labels means heterogeneous models still line up | Text-heavy and pairwise-blind: no diff highlighting, no output-overlap or agreement, no champion/challenger framing |
| **Policy** | Definitions, tier matrix, cadence table, doc links | Rendered from the feed, so it cannot go stale relative to the engine | The policy object is **duplicated** in `engine_models.py` and `docs/MODEL_TIERING_POLICY.md` — two sources that will drift. No version/effective date, no attestation log |
| **Engine** | 301 lines; card + registry → tier/cadence → SHAP features → observations → monitoring series → outputs + forward performance | Small, readable, single-pass; forward performance recomputed every run from the price panel | Model-specific hardcoding (`eval_v3`, `eval_v3_6m`, `shortlists_v3`, `FULL_COLS`) means model #2 needs an engine edit; `load_json` swallows every exception so a bad path renders as an empty panel with no signal; no `schema_version`; no card validation; `m["development"]["features"]` assumes `development` exists |

**Scale check.** The stated target is ~100 models. Today's architecture registers one. Nothing breaks at 5, but the engine's
per-model special-casing, the absence of a card validator and the absence of any cross-model view all bind well before 100.

## 2. Ranked enhancement backlog

Rank = value per unit effort against the owner's two goals (a tool that catches decay; a showcase a validator would respect). E =
effort S/M/L, I = impact H/M/L.

| # | Item | E | I | Depends on |
|---|---|---|---|---|
| 1 | Development Summary (verdict-first, one screen) | S | H | — |
| 2 | Validation Summary (verdict-first, one screen) | S | H | — |
| 3 | Engine v2: card-declared panels, `schema_version`, validator CLI, loud failures | M | H | — |
| 4 | Calibration panel | S | H | 3 |
| 5 | Monitoring v2: drift dashboard (PSI heat-strip, score distribution) | M | H | 3 |
| 6 | Trigger engine: policy triggers evaluated, retrain/validation status | M | H | 5 |
| 7 | Alerting into the dashboard header/freshness machinery | S | H | 6 |
| 8 | Observation & condition tracker (owner, due, evidence, ageing) | M | H | 3 |
| 9 | Outcome loop: predicted vs realised per vintage | M | H | 3 |
| 10 | Performance over time on matured cohorts, with CI bands | M | H | 9 |
| 11 | Feature panel v2 (ablation, permutation, clusters, IC, per-feature PSI) | M | M | 3 |
| 12 | Training-protocol panel (CV/embargo, leakage tests, capacity, seeds) | M | H | 3 |
| 13 | Data & segmentation panel (coverage, exclusions, segment performance) | M | M | 3 |
| 14 | Assumptions & limitations register ("tested how / last tested") | S | M | 3 |
| 15 | Champion/challenger + version diff, with the 60–90 day clock | L | M | 3, 9 |
| 16 | Portfolio view across models (agreement, overlap, output correlation) | L | H | ≥3 models |
| 17 | Model + data lineage graph | M | M | 3 |
| 18 | Reproducibility badge (seed, env lock, data checksum, rebuild cmd) | S | M | 3 |
| 19 | Regulatory mapping view (principle → evidence on this platform) | M | M | 1, 2, 12 |
| 20 | Pre-mortem + incident log | S | M | 3 |
| 21 | Export: card → dev doc / validation report (DOCX, PDF) | M | M | 1, 2 |
| 22 | Onboard a new model in 15 minutes (generator CLI + dry-run) | M | H | 3 |
| 23 | Public showcase mode (publication + redaction block) | M | M | 3 |
| 24 | Policy as data (`policy.json`), versioned, with attestation log | S | M | — |
| 25 | Inventory heat views: due-date calendar + findings ageing | M | M | 8, 24 |
| 26 | Suite-comparison columns (coverage, strengths, known limitations, data refresh) in the All set + Compare view | S | M | lane-E summary block |

### Detail

**1 · Development Summary.** One screen, above every prose block: verdict sentence ("works / works with conditions / does not clear
its gates"), what it predicts and over what horizon, the three numbers that carry the claim (OOT AUC, precision@20 vs base rate,
decile-10 lift), what drives it (top 3 feature blocks as a share bar), the two limits that change how you use it, and the build
stamp (train window, rows, features, cutoff). *Why:* SR 26-2 wants machine-readable, decision-useful metadata over descriptive
prose; the owner abandons detail he can't act on. *Contract:* `development.summary{verdict, verdict_class, one_liner, evidence[],
caveats[], build{...}}`, engine falls back to composing it from `performance.headline` + `features.blocks` when absent. *UI:* top of
Development, a two-column card — verdict + evidence tiles left, caveats + build stamp right. Nothing else changes.

**2 · Validation Summary.** Rating, one-line reliance, **"may be used for" / "must not be used for"** lists, the three findings that
matter, open-High count with the oldest age, and the next review date with its trigger state. *Why:* the whole point of a validation
report is the use decision; today it is nine sections deep. *Contract:* `validation.summary{verdict, headline[], can_be_used_for[],
must_not[], top_findings[], next_review}`. *UI:* replaces the current rating banner at the top of Validation; the same block,
compressed to one line, becomes the header verdict strip on every sub-view.

**3 · Engine v2 — card-declared panels + validator.** Replace the hardcoded artifact keys with a generic `panels` map on the card:
each panel names its file, the dotted key path inside it, and the panel type the UI renders. Add `schema_version`, a
`pipeline/validate_card.py` CLI (required keys, type checks, dead artifact paths, unreachable files, date sanity), and make
`load_json` record a `load_errors[]` list on the model instead of returning `None` silently. Harden `build_model` against missing
`development` / `validation` blocks. *Why:* this is the actual blocker to 100 models — today model #2 needs an engine edit, and a
typo'd path renders as a blank panel with no signal. *Contract:* `schema_version:2`, `panels:[{id,type,file,key,label}]`, engine
emits `meta.load_errors[]`. *UI:* an amber "card issues (N)" chip in the model header opening a list of what failed to load.

**4 · Calibration panel.** Reliability diagram (predicted vs observed by decile, with n per bin), ECE and Brier / Brier skill vs
base rate, and — critically — the **plateau flag**: the ceiling value, how many names sit on it, the predicted vs empirical rate
there, and the resulting instruction *"probabilities plateau; rank by the raw score, do not read the probability as a probability."*
*Why:* the data is already in `oof_calibration_curve`, `oof_brier_cal`, `calibration_topend.json` and
`today_scores_above_oof_max_share`, and the plateau is a known live property of the model that currently lives only in the owner's
head. *Contract:* `development.calibration{method, reliability[{bin,pred,obs,n}], ece, brier, brier_skill,
plateau{value,n_at,pred,obs}, rank_vs_prob_guidance, monotonic}`. *UI:* a card in Development under Performance — diagram left (45°
reference line, dot size = n), guidance box right with the plateau as a red/amber chip.

**5 · Monitoring v2 — drift dashboard.** (a) A PSI **heat-strip**: rows = feature, columns = month, cell coloured green/amber/red on
the 0.10/0.25 bands, score PSI pinned as the top row. (b) Score distribution now vs training, overlaid, with the shift called out in
words. (c) Live population vs development population on the key segments. *Why:* PSI without a time axis cannot evaluate "> 0.10
sustained 3 months", which is a policy trigger. Monitoring is the single highest-value feature at 100 models — no one re-checks 100
models by hand. *Contract:* `monitoring.psi{score{value,history[[month,psi]]}, features[{feature,psi,history[[month,psi]]}]}`,
`monitoring.score_distribution{train_bins[], live_bins[]}`. *UI:* Monitoring becomes the second sub-view; heat-strip first,
distributions below, existing series after.

**6 · Trigger engine.** Evaluate every trigger the policy already states — PSI > 0.25 in any month; PSI > 0.10 sustained 3 months;
realised top-decile hit rate below the validated floor for 3 matured cohorts; a High observation opened; data/universe/label/feature
change; regime gate closed > 6 months — and render each as a row: rule, current value, threshold, state, since when, and the action
it pulls forward. *Why:* the policy defines these and nothing checks them; a documented trigger nobody evaluates is a documented
trigger nobody meets. *Contract:* engine-derived `monitoring.triggers[{id,rule, metric,current,threshold,state,since,action}]` plus
`monitoring.retrain{last,next,trigger_state}`; the card supplies only `validated_floor` and `regime_gate_key`. *UI:* a status card
at the top of Monitoring — one green line when clear, red rows first when not — and a single chip in the header verdict strip.

**7 · Alerting into the existing dashboard machinery.** Fold MRM breaches into the header freshness badge and add a
`STALE_CAUSE`-style entry for `mrm_models.json` that names the command to run. Alerts: overdue retrain, overdue validation, PSI
breach, gate/trigger fired, card load errors, outputs older than the model's own cadence. *Why:* the platform already has a
freshness/alert idiom the owner reads daily; a second alert surface nobody visits is worthless. *Contract:* feed-level
`alerts[{model,severity,kind,text, action}]` and `summary.alerts_by_severity`. *UI:* header badge count + an "Alerts (N)" strip at
the top of the inventory, each row deep-linking to the offending sub-view.

**8 · Observation & condition tracker.** Turn observations and conditions into tracked items: severity, owner, raised date, due
date, status, evidence link, closure evidence — with engine-derived age and overdue flags, and an ageing bucket view (0–30 / 31–60 /
61–90 / 90+). *Why:* the tiering policy forbids production unless every High condition has an owner and a due date, and the platform
cannot record either; today `status` is guessed from remediation text. *Contract:* extend `validation.observations[]` and
`validation.conditions[]` with `{owner, raised, due, evidence, closed, closure_evidence}`; engine derives `age_days`, `overdue`.
*UI:* extra columns on the existing table, an "open / overdue / closed" pill row beside the severity pills, and an ageing bar in the
Validation Summary.

**9 · Outcome loop — predicted vs realised.** For each vintage: what the model predicted for that list (mean predicted probability,
implied hits) against what happened (realised hits at the matured horizon), with the universe base rate as the honest benchmark and
the cohort's maturity stated. *Why:* outcomes analysis is one of the three validation pillars, and the platform currently measures
only the realised half. This is also the loop that eventually tells the owner which of 100 models deserve attention. *Contract:*
`outcome_loop{vintages[{date,n,predicted_mean, predicted_hits,realised_hits,base_rate,matured,horizon_days}],
in_production_calibration{pred,obs,n}}` — engine joins persisted picks to `p150` at snapshot and to the price panel. *UI:* two
columns added to the vintage scoreboard plus a predicted-vs-realised card above it, greyed until cohorts mature.

**10 · Performance over time.** Rolling AUC / precision@k on **matured** cohorts only, with Wilson or bootstrap CI bands, and the
base-rate series drawn underneath so a metric move caused by the market is not read as model decay. *Why:* the single most common
misread in monitoring is base-rate drift mistaken for degradation; `per_year_base_rate` and `precision_ci` already exist.
*Contract:* `monitoring.performance_over_time[{period,metric,value,ci_lo,ci_hi,n,base_rate,matured}]`. *UI:* line chart at the top
of Monitoring with a shaded CI band and a dashed base-rate line; immature periods hatched, not hidden.

**11 · Feature panel v2.** Extend the existing SHAP panel with: block **ablation** (drop-a-block AUC/precision delta —
`knockout.json`), permutation importance, correlation clusters (members + max pairwise r, so 48 features are read as ~12 ideas),
information coefficient by period per feature, and per-feature stability (PSI now, and its 12-month sparkline). *Why:* importance
without stability or redundancy is the classic overstatement of a feature set; ablation is the only importance measure that answers
"what would I lose". *Contract:* `development.features.{ablations[], permutation[], clusters[], ic_by_period[], stability[]}` — all
optional, all rendered only when present. *UI:* tabs inside the existing Features card — Importance | Ablation | Clusters |
Stability — so the panel does not grow taller.

**12 · Training-protocol panel.** The CV scheme drawn as a diagram (blocks on a time axis with the embargo shaded), fold sizes and
base rates, the leakage tests run and their results, the capacity grid (depth/leaf → CV AUC vs OOT AUC, with the overfit gap and the
selected config marked), and the seeds. *Why:* conceptual soundness and implementation testing are the first two things a validator
opens, and today they are prose. `split_verification.json`, `hyper_capacity.json`, `median_leak.json` and `dilution_lookahead.json`
already hold all of it. *Contract:* `development.protocol{cv_scheme, n_folds, embargo_months, splits[],
leakage_tests[{name,result,detail}], capacity[{config,cv,oot, gap}], selected_config, seed}`. *UI:* a card in Development between
Methodology and Performance; the diagram as inline SVG, capacity as a small table with the selected row highlighted.

**13 · Data & segmentation panel.** Universe coverage (symbols, markets, date range), an exclusions waterfall (rule → rows dropped →
% remaining), field-level missingness with its trend by year, and **segment performance** — AUC / precision / base rate by liquidity
tercile, sector, market cap band and regime. *Why:* segment-level decay precedes headline decay; representativeness is a standing
validation question, and `data_qa.json` already carries coverage by year and by liquidity tercile. *Contract:*
`development.data{universe{}, exclusions[], coverage[], segments[{name,n,auc, precision,base_rate}]}`. *UI:* Development, below Data
sources — waterfall left, segment table right with the weakest segment flagged.

**14 · Assumptions & limitations register.** Convert the two free-text arrays into rows: assumption, why it matters, **how it was
tested, when it was last tested, result, status**, linked observation. *Why:* an untested assumption is a limitation; PRA SS1/23
treats assumptions and overlays as tracked mitigants, and dating the test is what stops a card ageing silently. *Contract:*
`assumptions[{id,text,why,tested_how,last_tested,result,status,linked_obs}]`, same for `limitations[]`; strings still accepted and
upgraded by the engine. *UI:* replaces the two prose blocks in Development; stale rows (last tested older than the revalidation
cadence) chip amber.

**15 · Champion/challenger + version diff.** Register challengers as first-class entities with a decision clock; render champion vs
challenger on one metric set, and a version-to-version diff (what changed in data/features/label/protocol/cutoff, and each metric's
delta with its sign coloured). *Why:* the policy mandates a forced promote/retire decision in 60–90 days; without a clock
challengers run forever. *Contract:* `challengers[{id,name,of,started,decision_due,status, metrics{},diff[]}]`,
`versions[].changes[]`. *UI:* Versions renamed **Versions & Challengers** — lineage list, then a diff table between any two selected
versions, then challenger cards with a days-to-decision countdown.

**16 · Portfolio view across models.** A cross-model board: which models currently name the same symbol (agreement matrix), overlap
of picks between models, correlation of model outputs where they score a shared universe, and concentration (a symbol carried by
many models, a data source carried by many models). *Why:* SR 26-2 asks the inventory for dependencies and concentrations; at 100
models the risk stops being per-model and becomes correlated exposure. Also the most impressive single view for a showcase.
*Contract:* engine-derived `portfolio{agreement[[sym,[model_ids]]], overlap[[a,b,jaccard]], output_corr[[a,b,rho]],
source_concentration[]}`. *UI:* a sixth top-level view beside Compare/Policy: a symbol × model dot grid up top, an overlap heat map
below.

**17 · Lineage graph.** One node-link view: data sources → scripts → model version → outputs → downstream models/decisions, with
each edge carrying its refresh cadence and last-run date. *Why:* answers "what feeds this and what breaks if it stops" in one look;
this project has already been bitten by feed changes, TLS breakage and a wedged gateway. *Contract:*
`lineage{inputs[{id,type,source,path,refresh,owner}], scripts[{path,commit}], upstream_models[], downstream[]}`. *UI:* a new
**Lineage** sub-view; inline SVG, columns left-to-right, stale nodes tinted by age.

**18 · Reproducibility badge.** Seed, environment lock (hash of the pinned requirements), training data checksum, git commit, the
one command that rebuilds, and the date that command was last verified to reproduce the headline metric within tolerance. *Why:*
replication is a validation pillar; a green "reproduced 2026-09-01, AUC within 0.002" chip does more for credibility than a page of
method prose. *Contract:* `reproducibility{seed,env_lock,data_checksum,commit,rebuild_cmd,verified_on,tolerance,status}`. *UI:* a
chip in the model header (green verified / amber stale / grey unclaimed) expanding to the detail; the same chip appears in the
Development Summary.

**19 · Regulatory mapping view.** A table of principle → what it requires → where the evidence lives on this platform → status,
across SR 26-2 (and SR 11-7 lineage), OCC 2011-12's three pillars, PRA SS1/23's five principles, MAS's proportionality expectation,
RBI's model governance expectations and the EU AI Act's transparency/record-keeping duties, with a note where a regime is not
applicable to a personal book. *Why:* it is the clearest demonstration of the owner's professional competence, and it doubles as a
coverage checklist that shows which evidence panels are still missing. *Contract:* `docs/regulatory_map.json` at platform level (not
per card) + per-model `regulatory.evidence{principle_id: panel_key}`; engine marks each cell present/absent by checking whether that
panel resolved. *UI:* a tab on the Policy view; green/amber/grey cells, click through to the evidence.

**20 · Pre-mortem + incident log.** Declared failure modes with their leading indicator, the monitor key that would catch each, and
the tripwire; plus a dated log of what has actually gone wrong, its root cause, the fix, and what now detects it. *Why:* this is the
highest-signal, lowest-effort validator artifact — it shows the builder has thought about how the model dies. The dashboard's own
history (stale feeds, wedged gateway, mis-filed sectors) is the template. *Contract:* `pre_mortem[{failure_mode,leading_indicator,
monitor_key,tripwire,mitigation}]`, `incidents[{id,date,what,impact,root_cause,fix,detected_by, now_caught_by}]`. *UI:* bottom of
Monitoring — pre-mortem rows link to the monitor that watches them, so an unwatched failure mode is visibly unwatched.

**21 · Export to house templates.** `pipeline/export_docs.py` renders the card + resolved panels into the Edge Lab
development-documentation and validation-report DOCX layouts (python-docx), plus a PDF of the model page. *Why:* turns the platform
into the document source rather than a parallel copy — one place to update, and a portable artifact for interviews. *Contract:* none
new; consumes v2. *UI:* an "Export ▾" button in the model header (Dev doc · Validation report · Model page PDF); generated
server-side by the pipeline, linked from `links`.

**22 · Onboard a new model in 15 minutes.** `pipeline/new_model.py --id --name --repo` scaffolds a card from a template, infers what
it can from the repo (artifact discovery by filename convention), runs the validator, and dry-runs the engine for one model with a
rendered preview and a checklist of what is still missing. *Why:* the difference between 5 models and 100 is entirely the marginal
cost of the sixth. *Contract:* `pipeline/card_template.json` + the validator from item 3. *UI:* none (CLI), but the inventory gains
a "draft" status chip for cards that fail validation.

**23 · Public showcase mode.** A per-card `publication` block declaring what is public; the deploy step writes a second, sanitised
feed with live picks, entry prices and tracking either removed or lagged, keeping the governance and methodology surface intact.
*Why:* the public site is a sanitised résumé showcase; the current feed contains the live book. *Contract:*
`publication{public:bool, redact:[json paths], lag_days:int, public_note}`; engine emits `mrm_models_public.json`. *UI:* a "public /
private" chip in the inventory and a banner on the public build stating what has been withheld.

**24 · Policy as data.** Move the policy object into `pipeline/policy.json` read by both the engine and the markdown doc, add
`version` and `effective_from`, and log attestations (who confirmed the model still meets its tier, and when). *Why:* the object is
currently duplicated in code and in the policy markdown; two sources drift. *Contract:* `policy{version,effective_from,...}`,
per-model `attestations[{date,by,statement, version}]`. *UI:* version + effective date in the Policy header; last-attested date in
the model header.

**25 · Inventory heat views.** A due-date calendar (next 90 days of retrains, validations, attestations, challenger decisions) and a
findings-ageing view (open observations bucketed by age, oldest first), both filterable by tier. *Why:* the standard MRM inventory
pattern, and the two views that make an inventory *dynamic* rather than a list. *UI:* two collapsible strips above the lane-E
summary table, off by default so the table stays the landing content.

## 3. Information architecture

**Model page — sub-view order:** `Outputs · Development · Validation · Monitoring · Versions & Challengers · Lineage`. Outputs stays
the landing view (what the model produces is the actionable half, and the owner's tabs lead with action). Monitoring moves ahead of
Versions because it is the only live-risk view.

**Persistent verdict strip** (new, in the model header, visible on every sub-view — one line): `RATING chip · usable-for one-liner ·
drift state chip · trigger status chip · next due date · repro chip · open-High count`. This is the change that makes the page
answer "so what" from any entry point, including a deep link.

Above the fold, per sub-view:

- **Outputs** — unchanged: top recommendations with thesis; scoreboard and full universe below.
- **Development** — Development Summary (verdict + 3 evidence tiles + 2 caveats + build stamp). Then Protocol, Calibration,
  Features, Data & Segments, Performance, then the prose blocks last. Prose stops being the first thing on the page.
- **Validation** — Validation Summary (rating, may-use / must-not, top 3 findings, open-High ageing). Then observations and
  conditions, then the nine sections.
- **Monitoring** — trigger status card (green line or red rows), then PSI heat-strip, then performance-over-time with base rate,
  then distributions, then pre-mortem and incidents.
- **Versions & Challengers** — current version summary, then the diff selector, then lineage list, then challenger cards with
  days-to-decision.
- **Lineage** — the graph, then the input table with refresh cadence and last-run age.

**Inventory** — adopt lane E's design as the landing content unchanged. Two refinements only: (a) an **Alerts (N)** strip above the
table, each row deep-linking to the offending sub-view — one click from "something is wrong" to the evidence; (b) the two heat views
of item 25 as collapsed strips, so the table remains what loads. The tier matrix stays but moves beside them, since at 20+ models a
matrix of IDs stops being readable and the summary table carries the load.

**Top-level views:** `Inventory · Portfolio · Compare · Policy`. Portfolio is the new cross-model board (item 16); Policy gains the
regulatory-mapping tab.

## 4. Data contract v2

`schema_version: 2` on the card. **Every key below is optional**; the engine renders a panel only when its data resolves, so a v1
card keeps working unchanged, and current keys keep their meaning. Types: `s` string, `n` number, `b` bool, `d` ISO date, `[]`
array, `{}` object.

**Engine responsibilities.** *Pass-through:* all narrative, summaries, assumptions, limitations, pre-mortem, regulatory evidence
pointers, publication rules. *Derived (never typed on a card):* tier and cadence dates (already), overdue flags (already),
observation `age_days` / `overdue`, trigger evaluation against the policy, PSI banding, predicted-vs-realised joins, cohort
maturity, cross-model agreement/overlap/correlation, inventory rollups, `alerts[]`, panel `load_errors[]`, and reproducibility
staleness. Rule of thumb: **anything that compares a model to the policy, or a model to another model, or a prediction to an
outcome, is the engine's job.**

**Panel wiring (replaces per-model engine code)** - `panels[] {id:s, type:s, file:s, key:s, label:s}` — `type` selects the renderer
(`reliability | heatstrip | timeseries | table | waterfall | grid | kv`). - `artifacts{}` retained as-is for backward compatibility.

**Development summary** — `development.summary{verdict:s, verdict_class:s ("pass|conditional|fail"), one_liner:s,
evidence:[{label:s, value:s, vs:s}], caveats:[s], build{train_start:d, train_end:d, rows:n, features:n, cutoff:d}}`. Default:
composed from `performance.headline` + `features.blocks`.

**Protocol** — `development.protocol{cv_scheme:s, n_folds:n, embargo_months:n, gap_months:n, splits:[{name:s, start:d, end:d,
rows:n, base_rate:n}], leakage_tests:[{name:s, result:s ("pass|fail|na"), detail:s}], capacity:[{config:s, cv_auc:n, oot_auc:n,
gap:n, selected:b}], seed:n}`.

**Features** (extends the existing block) — `development.features{ablations:[{block:s, auc_delta:n, prec_delta:n}],
permutation:[{feature:s, delta_auc:n}], clusters:[{name:s, members:[s], max_r:n}], ic_by_period:[{feature:s, period:s, ic:n}],
stability:[{feature:s, psi:n, history:[[s,n]]}]}`.

**Calibration** — `development.calibration{method:s, reliability:[{bin:n, pred:n, obs:n, n:n}], ece:n, brier:n, brier_skill:n,
plateau{value:n, n_at:n, pred:n, obs:n}, monotonic:b, rank_vs_prob_guidance:s}`.

**Data & segments** — `development.data{universe{n_symbols:n, markets:[s], start:d, end:d}, exclusions:[{rule:s, rows_dropped:n,
pct_remaining:n}], coverage:[{field:s, missing_pct:n, by_year:{}}], segments:[{name:s, n:n, auc:n, precision:n, base_rate:n}]}`.

**Validation** — `validation.summary{verdict:s, headline:[s], can_be_used_for:[s], must_not:[s], top_findings:[s], next_review:d}`;
`validation.observations[]` and `validation.conditions[]` each gain `{owner:s, raised:d, due:d, evidence:s, closed:d,
closure_evidence:s}` (engine adds `age_days:n`, `overdue:b`); `validation.version:s` ties the opinion to a model version.

**Assumptions / limitations** — `assumptions:[{id:s, text:s, why:s, tested_how:s, last_tested:d, result:s, status:s,
linked_obs:s}]`, `limitations[]` identical. Plain strings still accepted and upgraded to `{text}` by the engine.

**Monitoring** — `monitoring.psi{score{value:n, history:[[s,n]]}, features:[{feature:s, psi:n, history:[[s,n]]}]}`;
`monitoring.score_distribution{train_bins:[[n,n]], live_bins:[[n,n]], shift_note:s}`; `monitoring.performance_over_time:[{period:s,
metric:s, value:n, ci_lo:n, ci_hi:n, n:n, base_rate:n, matured:b}]`; `monitoring.thresholds{validated_floor:n, regime_gate_key:s}`.
Engine derives `monitoring.triggers[]` and `monitoring.retrain{}`.

**Outcome loop** — engine-derived `outcome_loop{vintages:[{date:d, n:n, predicted_mean:n, predicted_hits:n, realised_hits:n,
base_rate:n, matured:b, horizon_days:n}], in_production_calibration{pred:n, obs:n, n:n}}`; the card supplies only
`outputs.prediction_column:s` and `outputs.horizon_days:n`.

**Versions / challengers** — `versions[].changes:[s]`, `versions[].cutoff:d`; `challengers:[{id:s, name:s, of:s, started:d,
decision_due:d, status:s, metrics:{}, diff:[s]}]`.

**Lineage & reproducibility** — `lineage{inputs:[{id:s, type:s, source:s, path:s, refresh:s, owner:s}], scripts:[{path:s,
commit:s}], upstream_models:[s], downstream:[s]}`; `reproducibility{seed:n, env_lock:s, data_checksum:s, commit:s, rebuild_cmd:s,
verified_on:d, tolerance:n}` (engine derives `status`).

**Governance & publication** — `governance{approver:s, approved_on:d, sign_offs:[{role:s, who:s, date:d, version:s}],
attestations:[{date:d, by:s, statement:s}]}`; `pre_mortem:[{failure_mode:s, leading_indicator:s, monitor_key:s, tripwire:s,
mitigation:s}]`; `incidents:[{id:s, date:d, what:s, impact:s, root_cause:s, fix:s, detected_by:s, now_caught_by:s}]`;
`regulatory.evidence{principle_id: panel_key}`; `publication{public:b, redact:[s], lag_days:n, public_note:s}`.

**Feed-level additions** — `alerts:[{model:s, severity:s, kind:s, text:s, action:s}]`, `portfolio{...}` (item 16),
`meta{schema_version:n, engine_version:s, load_errors:[]}`, `policy{version:s, effective_from:d, ...}`.

## 5. Phased roadmap

**Phase 1 — make one model legible (items 1, 2, 3, 4, 11, 12, 13, 14, 18, 24).** Almost all of this is rendering evidence already
sitting in `growth-model/validation/` and `results/`: no new modelling, no waiting for history. It also front-loads item 3, without
which every later panel would be another engine special case. Ships: verdict-first Development and Validation summaries,
calibration, protocol, features v2, data & segments, assumptions register, repro badge, policy as data, card validator.

**Phase 2 — stop it lying to you over time (items 5, 6, 7, 8, 9, 10, 20, 25).** Requires Phase 1's engine and a few months of
accrued vintages and monthly PSI. Ships: drift dashboard, live trigger evaluation, alerts in the header, the observation workflow,
predicted-vs-realised, performance over time with CIs, pre-mortem and incident log, inventory heat views. **This is the phase that
earns the platform its keep** — everything in Phase 1 is a snapshot; this is what catches decay.

**Phase 3 — scale and show it (items 15, 16, 17, 19, 21, 22, 23).** Meaningful only at ≥3 models and with the Phase 2 loop running:
champion/challenger, the portfolio board, lineage, the regulatory map, document export, the onboarding CLI, and public showcase
mode. Order matters — a portfolio view over one model, or a regulatory map over empty panels, is a screenshot rather than a tool.

### Top 5 to build next — acceptance criteria

1. **Development Summary** — opening `#mrm/M-001/development` shows, without scrolling: a verdict sentence, ≥3 evidence tiles each
   with its comparison ("precision@20 18.7% vs 3.8% base"), ≤2 caveats, and the build stamp. A card without `development.summary`
   still renders (engine composes it from headline metrics) and never crashes.
2. **Validation Summary** — the Validation view opens with rating, a may-use list and a must-not list, top-3 findings, and
   open-High count with the oldest item's age. The same content, on one line, appears in the header verdict strip on all six
   sub-views.
3. **Engine v2** — a second model registered with only a `MODEL_CARD.json` (no engine edit) renders every panel its card declares;
   `validate_card.py` exits non-zero on a missing required key, a dead artifact path or an out-of-range date, and prints the
   offending JSON pointer; a deliberately broken path surfaces as an amber "card issues" chip, not a blank panel.
4. **Calibration panel** — reliability diagram with n per bin, ECE and Brier vs base rate, and the plateau stated in words with
   its own chip plus the explicit instruction to rank by raw score. Numbers reconcile to `calibration_topend.json` and
   `oof_calibration_curve` exactly.
5. **Monitoring v2 + triggers** — PSI heat-strip renders feature × month with correct 0.10/0.25 banding; every policy trigger
   appears as a row with its current value and state; a synthetic breach (PSI 0.3 injected) turns the header chip red, produces an
   `alerts[]` entry, and the inventory Alerts strip deep-links to that model's Monitoring view.

**Constraints on all of the above:** localhost-first at `http://127.0.0.1:8799/#mrm` with `.deploy-hold` in place; public deploy
only on the owner's approval; market data from TradingView or IBKR only (`lineage.inputs[].source` should make any other source
structurally visible); bump the `?v=` cache buster in `web/index.html` on every `app.js` / `styles.css` edit; snapshot `app.js` and
check its mtime before writing, since other sessions edit the same file.

### 26. Suite-comparison columns (added 2026-09-02, second pass over the model documents)

**What.** Vendor model suites are compared on one slide with seven columns: core methodology · primary inputs · outputs ·
typical use & coverage · strengths · known limitations · data refresh. The lane-E summary block already carries the first
three; add the optional `coverage`, `strengths` (≤2), `limitations` (≤2) and `data_refresh` fields (spec in the skill's
`documentation-templates.md` §(c)) and render them in the **All** column set and as rows in the **Compare** view.

**Why.** At 100 models the question is rarely "how good is this one" but "which of these is fit for this population, and
what is each one known to get wrong". Strengths and limitations side by side is what a validator reads first; data refresh
tells the user whether a stale-looking output is a defect or the cadence.

**Contract.** All four optional; engine passes through, derives nothing (limitations must be authored, never inferred from
`development.limitations` — the card's list is long-form, the summary needs the two that change use). UI: clamp to 2 lines,
Compare view shows them as a 4-row block under the existing metrics block. Effort S; no new data.
