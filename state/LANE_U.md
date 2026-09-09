# LANE U — Models tab UI for schema v3 (wave 2, 2026-09-03) — DONE
Spec: MODEL_HUB_STATE.md + state/LANE_E.md. Localhost only; nothing deployed.

DONE (all inside the `// ===== MODELS TAB` block; targeted mtime-guarded edits, file never rewritten)
1. Inventory: **Class** column (chip from `summary.class_label`, models blue / tools grey, +DQM and
   +override chips) after Model, **Frequency** column (`summary.freq`, tooltip = every `frequency`
   line incl. `retrain_note` and engine-derived keys) after Output. Class in Overview+All, Frequency
   in Overview+All+Governance. `T-` ids muted + row rail; Status cell colours by `status_kind`.
   Header pill and count line read "N models · K tools" from `meta.counts`.
2. Filters: `Class: all | Models (n) | Tools (n)` and `Frequency` (canonical rungs + any extra the
   feed uses, with counts), beside Region/Used-for/Status/Tier; same view-state model, hash untouched.
3. Model page: classification strip (class chip, subtype, four ✓/✗ test chips, rationale, clickable
   `feeds`, review-as-model + override badges, override line) — full for tools, one-line for models.
   Tools drop Outputs/Calibration/Monitoring unless the card carries real data; a bare/row-click link
   lands on Development, an explicit deep link keeps its hash and gets "not applicable, this is a tool".
4. Outputs when `outputs_status === "empty"`: "Empty — this model publishes no ranked list." + note +
   engine reason. Inventory Top picks shows "—" with the reason on the hover.
5. Policy `#mrm/policy`: "Model vs tool — the test" (T0–T3 verbatim, rule, 3 corollaries, 6-row
   subtype table, DQM/override/ids/engine_defaults) + "Regulations" (11 rows, 8 cols, source links,
   both verification notes as footnotes; "(none loaded)" when empty).
6. `components[]` → Components table in Development (also shown when a card has no development block).
7. `links.dev_doc_md` / `validation_doc_md` → "Dev doc" / "Validation doc" pills opening an in-tab
   markdown viewer at `#mrm/<id>/docs/dev|val` (hash now takes a 3rd segment). Renderer: headings,
   paras, ul/ol, bold/italic/code, fenced code, pipe tables, links, quotes, rules — escaped first,
   href scheme-limited. 404 → "Doc not published yet" (the current state: web/data/mrm_docs is empty).
8. Also fixed: Region chips now cap at 4 with "+N" (M-002's 20 markets made a 20-line row once the two
   new columns narrowed the column); empty table says "No entries match."

FILES  sp500-dashboard/web/app.js · web/styles.css (MRM block only) · web/index.html
NEW ?v=  app.js?v=340 · styles.css?v=153
DEEP LINKS  #mrm · #mrm/inventory/{overview|governance|all} · #mrm/policy · #mrm/<id>/<sub> ·
  #mrm/<id>/docs/dev · #mrm/<id>/docs/val
VERIFIED at 127.0.0.1:8799 — console clean (only the expected doc 404s), all 6 entries render,
  filters/compare/pendingRows intact, tool page exercised with an in-memory T-999 fixture.
OPEN  No `T-` or `components`-bearing card is in the live feed yet (T-999 was a browser-only fixture);
  re-check the Class filter counts and a real tool page after the card lanes + engine run.
