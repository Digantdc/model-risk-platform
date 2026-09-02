# LANE E — model summary table (BUILD, localhost only) · done 2026-09-02

DONE
- growth-model/MODEL_CARD.json: top-level `summary` (region/scope/problem/method/inputs/
  output/horizon/universe/used_for/perf) beside `asset_class`; all strings from the card's
  own development text, every length cap respected. Commit 0a1caed (main, not pushed).
- model-risk-platform/pipeline/engine_models.py: +`build_summary(card, outputs)` +
  `derive_region`/`derive_scope`/`_sentence`/`_clause`, `re` import, one call in build_model.
  MODELS_SCHEMA.md: "summary (v2)" section + fallback table + UI contract. Commit d46d48d.
- sp500-dashboard (no git): web/app.js 1,029,170→1,040,680 B (+144 lines, 24 hunks, ALL inside
  the MODELS TAB block 12399-13693) — MRM_INV_DEFS/MRM_COL_KEYS/MRM_COL_SETS replace
  MRM_INV_COLS, mrmRegionChips/mrmClamp/mrmOutputCell/mrmPickChips/mrmPerfChips, mrmSetCols,
  region+used-for filters, search over problem/method/inputs/output, hash #mrm/inventory/<set>.
  web/styles.css 137,327→140,413 B (one block after `.mrm-clip`). index.html app.js?v=310,
  styles.css?v=138. `.deploy-hold` untouched; nothing deployed; models.json (Model Lab) not written.
- Engine run OK: `mrm_models.json: 1 models; M-001 … tier 2 vv3 outputs=ok hist=1`;
  models[0].summary.top_picks = EOSE(11)/BW(32)/SEDG(39), as_of_picks 2026-09-01.

VERIFIED at http://127.0.0.1:8799/#mrm (1400×900, hard reload, zero console errors)
- 3 pills; Overview 13 cols / table 1344px, no page overflow, rows 46px (2 lines); Governance
  14 cols; All 25 cols / 2450px scrolls inside #table-wrap. Region chip 🇺🇸 US (hover
  "US · single-country"), Problem/Method/Inputs/Output(+12m chip) clamped, picks hover = thesis,
  perf 2 lines + "+1". Deep link .../governance, text sort, sort falls back to id when a set
  hides the key, filters + search, compare bar, tier matrix, row→model page, back, sticky header
  (100 cloned rows) all pass. Physical click on the EOSE chip → Companies, EOSE first row.

LEFT: only M-001 is registered, so Region/Used-for each offer one value; the engine fallbacks
are proven on a summary-stripped copy of the card, not yet on a real second model card.
