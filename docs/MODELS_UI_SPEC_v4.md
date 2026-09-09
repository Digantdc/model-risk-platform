# Models tab UI v4 — readable inventory (spec, 2026-09-03)

## Refined prompt (owner feedback on the v3 screenshot, made precise)
1. The summary strip wastes space: the BY REGION tile lists 25 markets; region belongs in the Region dropdown
   (with counts), not a tile. The "29 models in inventory" tile should open a details section instead of
   listing everything inline.
2. Add a scope control Models | Tools | All alongside the column sets Overview | Governance | All.
3. The inventory table is too text-heavy: Status and Rating hog width while Problem → Output are cramped.
   Widen Problem so the sentence reads; Method becomes a short name (one line) with detail below; Inputs and
   Output become short summaries; Status + Tier + Rating collapse into one compact governance cell with a
   fixed vocabulary and tooltips for the long text.
4. Reading goal, left to right: what problem → how (method) → what comes out → how well (performance) →
   governance state. Everything else is secondary (muted) or one click away.
5. Assess how the best registry/inventory products do it and borrow the patterns.

## Patterns borrowed (assessment)
| Product | Pattern taken |
|---|---|
| MLflow / Databricks Model Registry | scope tabs, one-line description per row, stage/status badges with a small vocabulary, version chip, KPI cards that filter |
| Hugging Face Hub | one readable "what it does" line, tag chips for task/method, facet sidebar with counts, numbers as numbers |
| SAS Model Manager · IBM OpenPages · ValidMind (MRM suites) | inventory health strip (validated / overdue / findings / alerts), tier + rating + next-validation as compact badges, findings counts, drill-down to the model page |
| Linear · Notion databases | density toggle, sticky header, hover reveals full text, saved column presets, consistent chip sizing |
| Bloomberg-style grids | right-aligned monospace numerics, muted secondary line, no ellipsis on the primary text column |
Principles: one prose column per row (Problem) and chips/numbers for everything else · facets with counts instead
of tiles · fixed status/rating vocabulary (long text → tooltip) · progressive disclosure (details panel, hover,
model page) · scope + columns + density as three independent controls.

## A. Summary strip → KPI row + details panel
- KPI row (one line, 6 tiles, each click applies a filter; active tile highlighted):
  Inventory `29` (sub: 18 models · 11 tools) · Validated `19/29` (sub: 10 unrated) · Ranked outputs `4`
  (sub: 25 empty) · Alerts `3` (sub: 1 red · 2 amber) · Open High obs `15` (sub: Medium 36) · Overdue `0/0`.
- "Details ▾" toggle on the Inventory tile opens a facet panel (collapsed by default, state in localStorage):
  facets By status (status_kind + count) · By tier (stacked bar T1..T4 with counts) · By class (6 labels) ·
  By rating (short vocabulary) · By region (top 5 chips + "+N more" popover listing the rest) · By outputs
  (ranked / empty). Every facet chip is a filter toggle; active ones show in a "Filters:" row with ✕.
- The BY REGION tile is removed. The Region select gains counts per option ("🇺🇸 US (28)").

## B. Toolbar
Row 1: search · Scope segmented control **All 29 | Models 18 | Tools 11** · Columns **Overview | Governance | Full**
· Density **Comfortable | Compact** · "N of 29 · click a row for its page · tick to compare".
Row 2 (filters, selects with counts): Region · Used for · Status · Tier · Rating · Frequency · Class (kept for
sub-class filtering inside a scope, e.g. Model · Rule) · Clear.
Deep links: `#mrm/inventory/<set>/<scope>` (scope optional, default all). Existing hashes keep working.

## C. Overview table (models scope) — columns, widths, content
| # | Column | Width | Content |
|---|---|---|---|
| 1 | ☐ | 28 | compare tick |
| 2 | ID / Class | 92 | `M-001` bold; class chip under it (Model · ML/Stat); T- ids muted; DQM/override micro-badge |
| 3 | Model | 190 | name bold (wrap ≤2 lines); muted line: owner · version · created; region flags ≤3 + "+N" |
| 4 | Problem | min 320 / grow | full `summary.problem`, 13px, wraps ≤3 lines, NO ellipsis (this is the read column) |
| 5 | Method | 170 | line 1 `summary.method_name` (≤32, semi-bold); line 2 muted `summary.method` detail (1 line, ellipsis + tooltip) |
| 6 | Data → Output | 230 | `IN` label + `summary.inputs_short` (≤48) / `OUT` label + `summary.output_short` (≤48) · horizon chip |
| 7 | Frequency | 105 | `summary.freq`; tooltip = frequency block |
| 8 | Outputs | 120 | top-3 pick chips (clickable) or "—" with reason tooltip; empty → muted "empty" |
| 9 | Performance | 190 | up to 2 `summary.perf` pairs: short label muted + value bold, numerics right-aligned/monospace |
| 10 | Governance | 150 | line 1: status chip (status_kind vocabulary) + tier chip; line 2: rating chip (short vocab); tooltips carry the long status/rating text and next-validation date |
Rows: vertical-align top; comfortable = up to 3 lines (~64px), compact = 2 lines (~44px, 12px type); zebra
striping; hover highlight; sticky header; sortable on ID, Model, Frequency, Tier, Rating, Status.
Tools scope Overview swaps columns 8-10 for: **Feeds** (M-id chips) · **Check** (correctness headline from perf)
· **Governance** (status + tier + review flag; rating "n/a" hidden).
Governance set: ID/Class · Model · Status · Tier · Rating · Version · Last/Next retrain · Last/Next validation ·
Open obs H/M · Alerts · Docs (Dev/Val links) · Card issues. Full: Overview + Governance + category · asset
class · used for · region list · horizon · universe.

## D. Vocabulary (engine-derived, UI renders only these)
- `summary.rating_short`: FIT (FIT FOR PURPOSE) · LIMITED (FIT FOR LIMITED USE / RELIABLE WITH CONDITIONS) ·
  NOT VALIDATED · NOT RELIABLE · n/a (tools). Long rating text → `summary.rating_note` (tooltip).
- `summary.status_kind` chip; when the card's `status` string is longer than the kind, the remainder →
  `summary.status_note` (tooltip). Chip colours: production green · research blue · context-only grey ·
  retired red · other neutral.

## E. Card fields added (schema v3.1, all optional, engine falls back)
`summary.method_name` (≤32) · `summary.inputs_short` (≤48) · `summary.output_short` (≤48).
Fallbacks: method_name = `summary.method` cut at the first "," / " — " / "(" then ≤32 at a word boundary;
inputs_short / output_short = the long field ≤48 at a word boundary + "…". Validator: caps are errors.

## F. Out of scope now (phase 2 candidates)
Saved views · column-width drag · hover "peek" card with the verdict strip · sparkline of forward performance
in the Outputs cell · "Where it runs" grouping (tab/face) · Decisions sub-view.
