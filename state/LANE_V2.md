# LANE V2 — Models tab repositioned as the Model Hub (2026-09-03) — DONE

Files: sp500-dashboard/web/{index.html, app.js, styles.css}. No data/pipeline changes.
Verified at 127.0.0.1:8799 on app.js?v=342 / styles.css?v=155 (V1's concurrent app.js
edits present and intact; console clean at 1280px).

1. Nav tab "Models" -> **Model Hub** (index.html, data-tab="mrm" unchanged); in-tab
   header -> "Model Hub · inventory · validation · monitoring" (one edit in the MRM
   block, at the `.mrm-title` span).
2. Companies face "◇ Models" -> **◇ Valuation Models** (full label; .controls wraps, no
   overflow at 1280). Tooltip lead + the two guide strings renamed; id `f-face-val`,
   state keys and hashes untouched.
3. "Model Lab" -> **Option Pricer**: nav button REMOVED (route `#models`, TABS.models and
   the renderer untouched — deep links still open it). Breadcrumb `#tab-crumb`
   "Model Hub › M-009 Option pricing models › Option Pricer" (links `#mrm`, `#mrm/M-009`).
   Hub M-009 page gained "Open Option Pricer →" via `mrmUiTabBtn(m)` appended to `back`
   (one edit in the MRM block); the helper ALSO honours a card's `links.ui_hash`, so a
   model that grows a face later needs no code.
4. ID badges: `mrmBadge(id)` reads names from `mrmModel()` (falls back to the bare id),
   models blue / tools grey. Faces: T-001, M-002+T-002, M-003, T-003 (beside each button,
   mirroring its hidden flag). Tabs: pills at the right end of the playbook strip for all
   19 mapped tabs. Pattern tabs split precisely — chartpat=M-015, candles=M-016.
   New code sits OUTSIDE the MRM block (app.js ~line 12310, "MODEL HUB BADGES" block).

OPEN (data, deliberately not touched): option_lenses.json's method text and M-009's feed
name still say "Model Lab" — sources are pipeline/engine_option_lenses.py:910 and
mrm_models.json. The crumb trims at " — " so it reads "Option pricing models".
