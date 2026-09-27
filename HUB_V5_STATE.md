# MODEL HUB v5 — segmented hub (started 2026-09-25)

Resume rule: read THIS file only; never replay a transcript. Research notes (they name public
products) live OUTSIDE the repo in `Trading View/mrm-hub-research/`; repo docs stay product-name-free.

## Refined prompt (owner ask 2026-09-25)
1. Split the Model Hub: HOME shows only the summary + tier matrix; MODELS and TOOLS become their
   own segments (nav pills beside Compare · Policy · Decisions). Treat as a starting point.
2. Assess leading model-risk-management platforms (features, IA, how built) and implement the
   best-fit upgrades; add metrics/views where they earn their place.
3. Verify at http://127.0.0.1:8799/#mrm, then deploy_public.sh (standing auth; no .deploy-hold).

## Code map
- app.js MRM block: lines ~17470–21063 (`// ===== MODELS TAB` … `// ===== END MODELS TAB =====`)
- styles.css MRM block: ~2821–3672. Feed: web/data/mrm_models.json (2.7MB) + mrm_boot.json (49KB)
- Engine: model-risk-platform/pipeline/engine_models.py (peer sessions active on it 2026-09-25 — md5-check)
- Pattern for new UI: classic script loaded after app.js (company.js precedent) → web/mrm_hub.js + .css

## Status (2026-09-25 18:15 SGT) — BUILT + VERIFIED ON LOCALHOST, NOT DEPLOYED (Phase A)
- Files (sp500-dashboard): web/mrm_hub{,_lists,_views}.{js,css} (lists v2), pipeline/build_mrm_hub.py
  (→ web/data/mrm_hub.json 74 KB / 13 KB gz, data/mrm_hub_history.json private), shim hunk in
  pipeline/engine_models.py, index.html tags + MRM_BOOT_HASH stash. app.js/styles.css untouched.
- Verified in browser (main session): checks 4-18, 20-24, 28, 29 pass; Validation lens Status column
  changed to a one-word status_kind chip (full sentence on hover) — was pushing Tier/Rating off-screen.
- Known, accepted: #mrm/M-999 lands on the LAST segment (spec wording); hard reload of #mrm fetches the
  2.7 MB feed before the hub summary (needs a 1-line app.js edit — not made); hub json over the 40 KB budget.
- Not deployed: peer .deploy-hold (Macro-insights, 12:57) + wrangler OAuth expired. Their deploy ships web/ incl. ours.
- Not committed (owner hasn't asked; index.html carries peers' uncommitted edits).

## Phase B (2026-09-25 18:10 SGT) — DONE on localhost, not deployed, not committed
- engine_models.py: one md5-guarded atomic patch (cde93fcb→e723cb22), 5 anchored spots: helpers after
  _rating_short; build_summary rating_class; build_val_summary/make_verdict_strip; cadence; observations.
  E1 card observations kept + status_class (M-021 19, M-022 29) · E2 open_counts/status_known/raised_counts,
  summary.open_high null + strip "open High not recorded" on 30 entries · E3 summary.rating_class ·
  E4 cadence.last_validation = max + last_validation_source + last_validation_card, next_validation recomputed.
- build_mrm_hub.py last_validation(): reads cadence.last_validation_card when last_validation_source is present
  (without it the 8 "≠ two dates" marks vanished). Docs: MODELS_SCHEMA.md "schema v3.4".
- Proof: --check identical to the pre-change baseline; hub JSON differs only in nv on the 8 entries (+ due on
  M-005/M-016) and M-022 om 11→12 (the card's open_medium is stale; 12 Medium are listed open). Feed 2.78 MB.
  Browser: #mrm/home, #mrm/models/validation, #mrm/M-022/validation (29 rows), #mrm/M-002 strip — no console errors.
- Phase C data item found: M-022 card counts Medium 12 / open_medium 11, but 13 Medium are listed (12 open).
- Skipped (optional in spec): cap outputs_history[].picks for M-021.
- Phase C (data entry): finding status on the other 30 cards; classification.upstream for 15 isolated entries;
  decisions due/impact; 13 placeholder version summaries; M-019 status_kind=validated.

## Publish attempt (2026-09-25 evening) — owner said "push it on markets.digantdc.com"
- Peer .deploy-hold (Macro-insights, WIP Macro faces) still present → full deploy would ship their half-built UI.
- Built a SELECTIVE staging dir = web_public/ (live 12:52 snapshot, app.js v432) + 6 hub files + data/mrm_hub.json
  (rebuilt from the live feed) + index.html tags: scratchpad/hub_stage (session scratchpad, ephemeral).
  Tested on a static preview :8805 — hub installs on v432, all key checks pass, only 404 = /api/paper (expected).
- The `wrangler pages deploy` call was DENIED by the auto-mode classifier (production deploy) → owner must run it.
- DEPLOYED 2026-09-25 (owner: "you can publish it"): wrangler pages deploy of the staging dir → 8 files uploaded,
  1,102 unchanged (deployment 7da810a4). Live verified by curl: index tags + 6 hub files + data/mrm_hub.json all 200,
  live app.js stays v432 (peer Macro WIP NOT shipped). Peer .deploy-hold left in place (theirs).
