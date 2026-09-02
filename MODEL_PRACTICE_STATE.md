# MODEL PRACTICE ENGAGEMENT — state + resume protocol (started 2026-09-02)

Resume rule: read THIS file only; never replay a transcript. Each lane writes its own
`state/LANE_<X>.md` (≤25 lines: done / outputs / open). Main session consolidates.

## Refined prompt (what the owner actually asked, made precise)
1. LEARN: from the 11 professional model documents (dev docs + validation reports across
   fraud ML, credit PD/LGD/CECL, CRE stress, rates/inflation pricing, crypto TRS + options,
   MRM policy) + the Edge Lab dev/validation templates + CFA/FRM quant curriculum + ML/stats
   practice → distil what separates high-performing models from average ones, how models
   fail/drift, how populations change, calibration, monitoring, documentation, regulation.
   HARD RULE: methodology only — no client names, portfolio figures, record counts, thresholds
   or any number that identifies a source document may appear in any output.
2. SKILL: package the learning as a reusable Claude skill `build-validate-models`
   (~/.claude/skills/build-validate-models/SKILL.md + references/) usable for any future
   model build or validation: lifecycle gates, technique selection by use case, feature
   engineering + correlation/segmentation analysis, training/overfitting checks, metrics by
   problem type, probability calibration, monitoring + drift, failure catalogue, regulations
   by country, documentation templates (dev doc, validation report, model card, summary row).
3. MOONSHOT: assess M-001 against those standards → ranked improvement plan (v4) with
   experiments + pass criteria, token-efficient execution (detached runs, checkpoints).
4. PLATFORM: assess the Models tab / MRM platform → ranked enhancement plan (features, UI,
   functionality) incl. auto-generated dev/validation summaries, feature/correlation views,
   calibration + drift dashboards, champion/challenger, observation workflow, reg mapping.
5. BUILD NOW (localhost only, .deploy-hold stays): model summary table redesign so 100 models
   can be understood at a glance — region/scope, problem statement (thesis), method, inputs,
   output + horizon, top 2-3 current picks, headline performance, status/tier/rating, with a
   column-set toggle (Overview | Governance | All) and region/used-for filters. Backed by a
   `summary` block in MODEL_CARD.json (schema v2) passed through the engine with fallbacks.
   Verify at http://127.0.0.1:8799/#mrm. Public deploy ONLY after owner approval.
6. Token efficiency + speed: parallel lanes, compact prompts, state files, no re-reads.

## Sources (read-only; extracts made by an earlier session)
EXTRACTS_DIR="<session extracts dir, local only>"
  DOC-A.txt (fraud/surveillance ML dev doc, 105KB) · DOC-B.txt (real-time fraud NN governance, 29KB)
  DOC-C.txt (vendor PD suite baseline review, 40KB) · DOC-D.txt (CECL/ACL change review, 62KB)
  DOC-E.txt (CRE stress-testing model review, 64KB) · DOC-F.txt (crypto TRS valuation validation, 24KB)
  DOC-G.txt (inflation bond pricing validation, 28KB) · DOC-H.txt (crypto exchange-option/corr valuation, 27KB)
POLICY_PDF="<local docs folder>/MRM-policy.pdf" (use `pdftotext -layout`)
TEMPLATES: /Users/digant/Downloads/Edge Lab Model Development Documentation.docx ,
           /Users/digant/Downloads/Edge Lab Model Validation Report.docx (python-docx)
Existing learnings (do not redo): growth-model/validation/best_practice.md,
  growth-model/results/validation_checklist.md, model-risk-platform/docs/MRM_GUIDANCE.md,
  model-risk-platform/docs/MODEL_TIERING_POLICY.md

## Lanes (all parallel, 2026-09-02)
- A1 dev-doc learnings  → ~/.claude/skills/build-validate-models/references/lessons-development.md
- A2 validation learnings → …/references/lessons-validation.md
- B1 quant methods refs → …/references/{technique-selection,feature-engineering,evaluation-calibration,monitoring-drift}.md
- B2 risk/reg/failures + SKILL.md skeleton → …/references/{failure-modes,regulations,documentation-templates}.md + SKILL.md
- C  moonshot v4 plan → growth-model/IMPROVEMENT_PLAN_v4.md
- D  platform plan → model-risk-platform/docs/PLATFORM_ENHANCEMENT_PLAN.md
- E  summary table build → MODEL_CARD.json summary block, engine pass-through, MODELS_SCHEMA.md,
     app.js/styles.css MRM inventory redesign, index.html ?v= bump, localhost verify
- A1b/A2b (2026-09-02, second pass on the ORIGINAL docs now at <local model-documents folder>:
     tables + embedded figures + suite-comparison image; extracts/deltas/images in scratchpad mdocs/) → update lessons-*.md in place
- Main: merge A→SKILL.md, consolidate, commit repos, memory update, report. Deploy: HOLD.

## Status
- [x] A1 · [x] A2 · [x] A1b · [x] A2b · [x] B1 · [x] B2 · [x] C · [x] D · [x] E · [x] merge · [x] commit · [ ] owner review

## Owner review (pending)
- Review http://127.0.0.1:8799/#mrm — Overview | Governance | All pills, Region/Used-for filters, top picks, perf chips.
- On "publish": bump nothing further (already ?v=310/138), remove sp500-dashboard/.deploy-hold, run deploy_public.sh;
  push growth-model + model-risk-platform (commits are local only: 0a1caed/+plan, d46d48d/+docs).
- Open: only M-001 registered (filters single-valued); iCloud source documents still EPERM (extracts used);
  regulations.md items tagged (verify) need a check before quoting; E0 delisted-name probe is the first moonshot experiment.

## Second pass (2026-09-02, originals in <local model-documents folder>) — COMPLETE
- Deltas vs the earlier extracts: ~135KB of table rows + 59 embedded figures + the suite-comparison image
  (extraction script + deltas + images in the session scratchpad mdocs/; resume-points PDF has no model-doc content).
- lessons-development.md 433→585 lines (table shapes, 21-figure catalogue, +9 failure patterns, suite table, 30 Qs);
  lessons-validation.md 835→1080 lines (replication/back-test/threshold/observation table shapes, 20-figure
  catalogue, patterns 36-50, failure lessons 26-33, 35 Qs); SKILL.md §7 now 26 distilled lessons;
  documentation-templates.md summary spec + optional coverage/strengths/limitations/data_refresh;
  PLATFORM_ENHANCEMENT_PLAN.md item 26 (suite-comparison columns). Leak scans clean.
- BUILD HOLD: nothing from the plans is built until the owner approves; localhost table from lane E stays as shipped.

## Build wave 1 (owner-approved 2026-09-02): platform plan items 1-5 — BUILT + VERIFIED on localhost (deploy held)
- Owner decisions: build top-5 first; Yahoo allowed for DELISTED-name price history only (moonshot E0); deploy still held.
- Contract: scratchpad TOP5_CONTRACT.md (schema_version 2: card_issues, panels, development.summary, validation.summary,
  verdict_strip, calibration, monitoring_v2, alerts, policy.triggers).
- [x] Lane DATA (done 2026-09-02, growth-model c346e53, model-risk-platform a1e4599; feed schema_version 2, panels ok, 0 card issues) → engine v2 + validate_card.py + policy.json + growth-model calibration_v1/monitor_v1 + card panels; commits both repos.
- [x] Lane UI (done 2026-09-02, app.js?v=327 styles?v=148, verified vs fixture; real-feed re-check pending) → app.js/styles.css/index.html: dev summary, validation summary + verdict strip, card-issues chip, calibration
  sub-view, monitoring v2 (PSI heat-strip, triggers, alerts strip, header chip). Verifies on localhost; .deploy-hold stays.
- Next after wave 1: integrated verification by main session → owner review at http://127.0.0.1:8799/#mrm → E0 delisted probe.
- Main-session verification vs the REAL feed (app.js?v=328, styles?v=149, zero console errors): development summary
  (5 evidence tiles, build stamp, caveats), validation summary (may/must-not, top-3 findings → V-01, 8 open High),
  verdict strip on every sub-view, calibration (13 points, plateau, instruction, ECE "0 by construction" note added
  by main session), monitoring v2 (160 PSI cells × 13 months incl. now, 6 triggers, outcome floor 13.7% not_measurable
  until 2027-09-01), inventory alerts strip deep-links to #mrm/M-001/monitoring, Alerts 3 chip/tile.
- LIVE ALERTS ARE REAL: atr_pct PSI 0.54 (red), score PSI >0.10 for 8 months (amber), 8 open High (amber).
- Owner next: review at http://127.0.0.1:8799/#mrm ; on "publish" → remove .deploy-hold + deploy_public.sh + push both repos.
  Then moonshot E0 delisted-name probe (Yahoo allowed for delisted names only). Open: MODEL_TIERING_POLICY.md prose vs policy.json.

## History rewritten 2026-09-02 (owner request: scrub source-document identifiers)
- All commits were rewritten with a scrub script; main was force-pushed (old head 40085f4 → new head 3f525cb).
- Any other clone or worktree of this repo made before the rewrite must NOT push its old history. Recover it with:
  `git fetch origin && git rebase --onto origin/main <old-base> ` (or, with a clean tree, `git reset --hard origin/main`).
  Working-tree content is identical apart from the scrubbed notes. Same applies to moonshot-odds-model (v3 tag moved too).
