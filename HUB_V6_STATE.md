# MODEL HUB v6 — summary-first revamp (2026-09-30)

Resume rule: read THIS file only; never replay a transcript. Research notes that name public
products live OUTSIDE the repos in `Trading View/mrm-hub-research/` (R1–R3 from 09-25, `R4_ui_patterns.md` 09-30).

## Owner ask (2026-09-30)
v5 was "still too cluttered". (1) Summary table → click → all details, for Models AND Tools. (2) He could not
prioritise what to look at: the outputs he uses (M-001 Moonshot, M-022/M-021 swing) were hard to find and he
did not know each model's run frequency — cards + UI upgrades. (3) Policy was text-heavy and unused. (4) An
entry's page was text-heavy: a brief summary of every aspect first (cards, charts, colour), detail after.

## What shipped (localhost, verified in the browser)
- Pills: Home · Outputs (new) · Models · Tools · Decisions · Compare · Policy.
  A finder box in the top bar jumps to any entry by id, name or what it does.
- Home: verdict call → "Your outputs" (pinned cards + every other ranked list one line each) → six health
  tiles → Do next | When models run (every entry under its cadence) → Trust by tier (stacked bars) |
  Where the risk sits (3×3 tier matrix).
- Outputs board: one card per entry — cadence chip, as-of + age + on time/late, top picks, "N new since <the list
  before>" (a set difference of two published lists, computed in the card feed: `out.prev/new/new_n/dropped_n`),
  trust chip, forward-record mini bars, "Open the list" / "Open <Cockpit tab>". Pins (★) persist in localStorage `dash-mrm-pins`;
  default pins M-001, M-022 (from the card feed's `pins_default`).
- Models / Tools: slim summary tables (5–6 content columns, two lines a row), grouped by stage by default,
  chips from mrm_hub.json, search, cadence filter, sortable headers, compare ticks. Row click → entry page.
- Entry page: header (identity, cadence, last list, links, prev/next) + lifecycle strip + Summary tab
  (default) in four lanes — Right now · Can I trust it · How it works · Upkeep — cards with a forward-record
  bar chart, findings bar, condition/cycle meters, trigger grid, version timeline, lineage. Detail tabs
  (Outputs, Development, Validation/Review, Calibration, Versions, Monitoring, docs) are still drawn by
  app.js; long text blocks and per-pick reasons are folded with "Show more" / hover.
- Policy: one-page cheat-sheet — four tier cards, the four-question model/tool test, rating scale with counts,
  the ten controls as a scoreboard, the six triggers; the written policy sits in a fold at the bottom.
- Decisions: cards (recommendation, options, the question in a fold) + the hub's suggested decisions with
  "Copy stub" + a 30-day change log fold.
- Compare: rebuilt from the two small files — 2–4 entries side by side, one aspect per row (19 rows), an
  "Add a model or tool" box on the page itself, remove-per-column, and "Differences only".

## Architecture (zero app.js edits)
- v6 is a layer OVER v5 (v5 stays installed; its feed fixes and summary loader are reused).
- `web/mrm6_pages.js`, `web/mrm6_model.js` only define `h6*Html` functions; `web/mrm6_core.js` (loaded LAST)
  installs: it rebinds `mrmParseHash / mrmApplyRoute / mrmHash / mrmGo` and `TABS.mrm.build / .custom`, keeps
  state in `MRM.h6`, and delegates clicks on `#table-wrap` via `data-h6-*` attributes. `web/mrm6.css` is
  scoped under `.h6`. If `mrm_cards.json` (or the summary) is missing, `h6Off()` hands every page back to v5.
- Data: `pipeline/build_mrm_cards.py` → `web/data/mrm_cards.json` (schema 1; descriptive card per entry,
  ~275 KB raw / 69 KB gzip; contract in `sp500-dashboard/state/briefs/HUB6_CARDS.md`; tests in
  `tests/test_build_mrm_cards.py`). Governance numbers stay in `mrm_hub.json` — nothing is derived in the browser.
  Wired as a third try-block in the dashboard shim `pipeline/engine_models.py` (after build_mrm_hub).
- Light pages (Home, Outputs, Models, Tools, Policy, Decisions, Compare, an entry's Summary) paint from the
  two small files; the 2.8 MB feed is prefetched when idle and only an entry's detail tabs wait for it.
- A repaint (the feed landing, a data refresh) keeps what the reader was doing: typing focus and caret, the
  finder's text, open folds, scroll (`h6Snap` / `h6Restore`); a new page starts at its top.
- Hashes: `#mrm/home`, `#mrm/outputs`, `#mrm/models[/<chip>]`, `#mrm/tools[/<chip>]`, `#mrm/<id>` (= Summary),
  `#mrm/<id>/<outputs|development|validation|calibration|versions|monitoring|docs/dev|docs/val>`,
  `#mrm/policy`, `#mrm/decisions`, `#mrm/compare`. v5 links `#mrm/models/<lens>/<chip>` and
  `#mrm/inventory/...` still parse. Extra chips: `picks` (publishes a list), `pins`.
- Cadence colours: a fixed categorical slot per cadence (daily blue, weekly orange, monthly aqua, intraday
  yellow, quarterly magenta, on-demand violet), checked for colour-blind separation on the light and dark
  surfaces, always beside the word. Status colours are the cockpit's own tokens.

## How to change things
- A new card on the Summary: add an `h6M<Name>(r)` in mrm6_model.js and list it in a lane in `h6MSummary`.
- A new column: `H6_COLS` + `H6_CELL` (+ `H6_SORT`) in mrm6_pages.js. A new Compare row: `H6_CMP_ROWS`.
- A new field from the feed: add it to `build_mrm_cards.py` (+ the brief's table + a test), bump nothing else.
- Any web edit: bump `?v=` for that file in `web/index.html`.

## Status (2026-09-30)
- [x] card feed + tests + shim hunk · [x] R4 research · [x] css / core / pages / entry page · [x] index.html tags
- [x] browser verification: all 33 entries × every page render with no exception; routes, deep links, back,
      search/sort/group/pins/compare, fallback to v5, light + dark, 822 px and 2000 px wide
- [x] independent read-only audit lane (192 headless page states, every JSON key fuzzed, numbers tied out):
      no HIGH; 10 MED + the useful LOWs applied — data-file links are in-page hashes only (`h6Hash`), header
      links http(s) only (repo-relative `links.code` was a 404), a matrix number now opens exactly that many
      rows (models and "+N tools" linked apart), "too young to score" split from "not scored"
      (`vintages_pending` / `vintages_unscored`), "Unrated" named in the findings legend, unknown stage/tier
      rows grouped under Other, scroll resets on return from another tab, color-mix behind @supports.
      Left as is: M-022 observations 29 vs raised 28 (a card disagreement), sentence-counted limits on 5 prose cards.
- [x] DEPLOYED 2026-09-30 ~16:05 SGT — owner said "push it on markets.digantdc.com": full
      `bash deploy_public.sh --strict` (9 files uploaded, 1,109 unchanged; Pages deployment 452a007c).
      Live verified: md5 of the four mrm6 files + mrm_cards.json + mrm_hub.json match web_public/,
      `bin/cockpit deploy verify` OK, and the hub was driven on the live domain (Home, an entry's Summary
      and Outputs tab, Models, Policy) with no console error. Audit fixes pushed the same way ~16:50
      (deployment 6e64fb26, live = local again). Later web edits: bump ?v= and deploy again.
- [ ] Not committed (owner has not asked).

## Ideas not built (each needs data the feed does not carry)
- "Next run ≈" on cards (needs the schedule as a field, not prose in `frequency.scoring_note`).
- Run-history strip per entry (delivered / late / missed) — needs a run log.
- Two-stage staleness (warn / fail windows per cadence) — today one threshold per cadence in build_mrm_hub.
