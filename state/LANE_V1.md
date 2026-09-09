# LANE V1 — Models INVENTORY rebuilt for readability (spec MODELS_UI_SPEC_v4 §A–D) — DONE
All edits inside the `// ===== MODELS TAB` block, mtime-guarded single-string patches; app.js never rewritten
(peer lane V2 was editing it and index.html the whole time — three of my anchors had to be re-grepped).

1. KPI ROW replaces the tile strip: Inventory 29 (18 models · 11 tools) · Validated 19/29 · Ranked outputs 5 ·
   Alerts 3 · Open High obs 15 · Overdue 0/0 · **Open decisions 6** (rendered only when the feed carries
   `decisions[]`/`meta.counts.open_decisions` — it now does; links to `#mrm/decisions`). Every tile toggles a
   filter (`MRM.flags` + `MRM_FLAGS`); the Inventory tile clears them. BY REGION tile gone.
2. "Details ▾" (localStorage `dash-mrm-facets`) opens the facet panel: By status (status_kind) · By tier
   (stacked bar) · By class · By rating · By region top-5 + `<details>` "+N more" · By outputs, plus the tier
   matrix. Every chip is a filter; active ones list in a "Filters:" row with ✕ and "clear all".
   The old "Hide summary" fold (MRM.ui.invSum) is retired — the KPI row is one line and needs no fold.
3. TOOLBAR row 1: search · Scope All|Models|Tools (counts from meta.counts) · Columns Overview|Governance|Full ·
   Density Comfortable|Compact (localStorage `dash-mrm-den`) · Group None|Where it runs|Class · "N of 29".
   Row 2: Region/Used-for/Status(status_kind)/Tier/Rating(short vocab)/Frequency/Class(label) selects, every
   option with a count, + Clear. Deep link `#mrm/inventory/<set>/<scope>`; old hashes still resolve.
4. OVERVIEW per §C: ID/Class · Model(+owner·ver·created+flags) · Problem (30%, ~400px, wraps, NO ellipsis) ·
   Method (name/detail) · Data → Output (IN/OUT + horizon chip) · Frequency · Top picks · Performance (mono,
   right-aligned) · Governance (status_kind+tier / rating_short, long text on hover). Tools scope swaps the last
   three for Feeds · Check · Governance. Governance/Full sets add Alerts · Docs · Card issues · Horizon · Universe.
   Rows top-aligned, zebra, sticky header, sortable ID/Model/Frequency/Tier/Rating/Status. Comfortable 68–85px
   (a long Problem is allowed to run to 4 lines rather than be clipped), compact 46–56px.
   `summary.method_name/inputs_short/output_short/rating_short/status_note/surface` are read when present and
   otherwise derived (`mrmCut` at a word boundary) — the engine can add them with no UI change.
5. `#mrm/decisions` + a Decisions pill (faded when the feed has none): id · model link · title · question ·
   options · recommendation · status · opened. Grouping "Where it runs" groups by `summary.surface.tab` (grouping
   by tab › face gave 29 groups of one), faces on the header.
FILES sp500-dashboard/web/app.js · web/styles.css (MRM block) · web/index.html — NEW ?v= app.js=349 styles.css=163
VERIFIED 127.0.0.1:8799 — console clean; 29 rows; scope/density/group/facets/tiles/filters, both sort keys,
compare (2 up), model + tool pages, docs viewer, policy, decisions (6 live), pendingRows 0 all exercised.
OPEN Facet/select counts are inventory-wide, not scope-relative (a contradicting Class + Scope now widens the
scope instead of showing an empty table). Category select dropped from the toolbar (still in Full + search).
