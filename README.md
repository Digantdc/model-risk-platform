# model-risk-platform

Model inventory, tiering policy and monitoring feed for every model and tool on the Trading Cockpit
(markets.digantdc.com): it compiles each entry's `MODEL_CARD.json` into the one JSON feed the Model Hub tab renders.

Model Risk Management platform for the Trading Cockpit — a model inventory, tiering policy,
development/validation summaries, and an IBD-style outputs log with forward-performance tracking,
designed to scale to ~100 trading models (equities, options, macro). SR 26-2-aligned tiering
(materiality × complexity → Tier 1-4 → cadence).

## What is on the site

The Model Hub tab (`#mrm`) of the Trading Cockpit: 33 entries — 22 models (`M-001`…`M-022`) and 11 tools
(`T-001`…`T-011`) — with an inventory (tier matrix, due dates, alerts, owner decision queue), one page per
entry (Development · Validation · Outputs · Versions · Monitoring), Compare (2-4 entries) and Policy.
Deep links: `#mrm`, `#mrm/M-001/outputs`, `#mrm/compare`, `#mrm/policy`.
Latest review of every entry: [docs/ESTATE_ASSESSMENT_2026-09-24.md](docs/ESTATE_ASSESSMENT_2026-09-24.md).

## How it fits together

```
model repo (e.g. moonshot-odds-model)      this repo                         trading-cockpit (folder sp500-dashboard)
  MODEL_CARD.json  ─────────────┐          pipeline/models_registry.json      pipeline/engine_models.py (shim)
  results/*.json, validation/*  ├────────▶ pipeline/engine_models.py ───────▶ web/data/mrm_models.json
  scores_today_*.csv            ┘          docs/MODEL_TIERING_POLICY.md       web/app.js  "MODELS TAB" block
                                           ui/mrm_tab.{js,css} (versioned copy)   data/model_outputs.json (vintages)
```

| Path | What it holds |
|---|---|
| `pipeline/engine_models.py` | the engine: registry + cards + result files → `web/data/mrm_models.json` |
| `pipeline/validate_card.py` | card validator (standard library only) |
| `pipeline/models_registry.json` | the three model repos with their own card + the `include[]` glob that discovers the 30 dashboard-native cards |
| `pipeline/policy.json` | tier matrix, cadence by tier, monitoring triggers (policy as data) |
| `pipeline/decisions.json` | owner decision queue shown on the Model Hub |
| `pipeline/MODELS_SCHEMA.md` | the feed contract |
| `ui/` | versioned copies of the Model Hub UI blocks (the live code in the cockpit's `web/app.js` / `web/styles.css` is authoritative and can be newer) |
| `docs/` | tiering policy, MRM guidance, model-vs-tool test, UI spec, enhancement plan, estate assessments |
| `state/` | engagement state and lane notes (history) |
| `requirements.txt`, `DATA_MANIFEST.md` | pinned Python packages; every file the engine reads or writes, with producer and source |

- **Model card** (`MODEL_CARD.json` in each model repo) is the single source of truth for a
  model's narrative: purpose, use, business need, data inputs, methodology, how built,
  assumptions, limitations, testing, performance; validation rating, reliance, conditions,
  section summaries; materiality/complexity ratings; links; pointers to result artifacts.
- **Engine** compiles every registered card + live artifacts into `web/data/mrm_models.json`
  (contract: `pipeline/MODELS_SCHEMA.md`), computes tier + next retrain/validation dates from
  the policy, parses validation observations, and maintains `data/model_outputs.json` — one
  snapshot of picks per scoring date, with forward return / hit rates / vs SPY / vs
  equal-weight universe recomputed from the price panel on every nightly run.
- **Outputs are IBD-style** (v2, 2026-09-02): every model page shows *Top recommendations* (the
  rows that passed the model's production screen, with a per-name thesis), the *Full output* (the
  entire scored universe, filterable/sortable exactly like the IBD and Companies tabs), and
  *Tracking* — one row per pick per vintage with entry price, current price, return, MFE/MAE,
  alpha vs SPY, hit flags and a verdict, plus a per-vintage scoreboard. Entry prices are persisted
  at snapshot time in `data/model_outputs.json`.
- **UI** (`ui/mrm_tab.js`, `ui/mrm_tab.css` — versioned copies of the delimited blocks living in
  the dashboard's `web/app.js` / `web/styles.css`): inventory with tier matrix and due-date
  flags, model pages (Development · Validation · Outputs · Versions · Monitoring), Compare
  (2-4 models), Policy.

## Replicate in 7 steps

`<project root>` below = one folder that holds this repo and the repos it reads, side by side.

1. **Environment** — Python 3.13:
   `python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt` (numpy, pandas, pyarrow).
2. **Clone side by side**, each under the folder name the registry expects (all five repos are private — you need read access):
   ```bash
   cd "<project root>"
   git clone https://github.com/Digantdc/model-risk-platform
   git clone https://github.com/Digantdc/trading-cockpit sp500-dashboard
   git clone https://github.com/Digantdc/moonshot-odds-model growth-model
   git clone https://github.com/Digantdc/swing-target-odds-model swing-odds-model
   git clone https://github.com/Digantdc/swing-excess-return-ranker swing-excess-ranker
   ```
3. **Registry paths** — `pipeline/models_registry.json` stores folder names relative to `<project root>`
   (`root: ".."` = the folder that holds this repo; `dashboard`, `models[].path`, `include[]`). Cloned under other
   names? Edit those fields, or set `MRM_PROJECTS_ROOT` (the projects folder) and/or `DASHBOARD_ROOT` (the cockpit folder).
   Absolute paths also work but must never be committed.
4. **Inputs, in this order** (the engine reads files; it fetches nothing itself — every file is listed in `DATA_MANIFEST.md`):
   1. the cockpit's price panel — `data/ohlcv.parquet`, `data/benchmarks.parquet`, `data/universe.csv` — built by the
      cockpit's own pipeline from TradingView (not in git; see the cockpit's README and `DATA_MANIFEST.md`). Every entry
      that publishes outputs needs it for the forward performance of its vintages;
   2. each model repo's result files that its card points to (`results/…`), produced by that repo's scoring job (see its README);
   3. dashboard-native outputs: `python3 "<project root>/sp500-dashboard/pipeline/export_model_outputs.py"`
      (writes `models/<ID>/outputs.json` from the cockpit's `web/data`).
5. **Validate the cards** — `python3 pipeline/validate_card.py "<project root>/growth-model/MODEL_CARD.json"`
   (prints `0 error(s)` or the pointer + message of each problem; exit 1 on any error). Run it on every card you add or change.
6. **Build the feed** — `python3 pipeline/engine_models.py` writes `<project root>/sp500-dashboard/web/data/mrm_models.json`
   and updates `data/model_outputs.json` (the vintage history). Dry run that touches neither:
   `python3 pipeline/engine_models.py --registry R.json --out /tmp/feed.json`. In production the cockpit's shim
   (`sp500-dashboard/pipeline/engine_models.py`) runs this engine in-process, then writes the slim `web/data/mrm_boot.json`.
7. **Serve and schedule** — serve the cockpit's `web/` folder as static files and open `#mrm`. Nothing in this repo
   schedules itself: the cockpit's close pipeline (`run_all.sh`, `run_close_refresh.sh`) runs the exporters and then the shim.

## Data sources and licensing

This repo reads only files that other repos produce: model cards and result files (the model repos) and the cockpit's
price panel (TradingView; option chains come from IBKR upstream). It calls no data source and no per-use-billed API.
Market data is licensed for personal use, so raw panels (parquet) are never committed to any of these repos; the cards,
result files and the feed carry derived statistics only.

## Registering a new model or tool

1. **Dashboard-native** entry: add `sp500-dashboard/models/<ID>/MODEL_CARD.json` (+ `DEVELOPMENT.md`, `VALIDATION.md`,
   optional `export_outputs.py`) — it is discovered through `include[]`, no registry edit needed.
   **Own repo**: put `MODEL_CARD.json` at the repo root (copy the Moonshot card as a template) and append
   `{id, path, github, card}` to `models[]` — `path` = the folder name under `<project root>`, `github` = the repo root URL
   (relative links in the card, such as `docs/DEV.md`, then resolve to that repo on GitHub). IDs `M-###` / `T-###`, never reused.
2. `python3 pipeline/validate_card.py <card>` → 0 errors.
3. `python3 pipeline/engine_models.py` (or wait for the nightly run).

## Policy

`docs/MODEL_TIERING_POLICY.md` — materiality/complexity criteria, tier matrix, cadence by tier,
triggers, lifecycle states, ID/version conventions, report ratings.
`docs/MRM_GUIDANCE.md` — SR 26-2 and industry MRM-platform research the policy draws on.
`docs/MODEL_VS_TOOL_AND_REGULATIONS.md` — the model-vs-tool test behind the `M-` / `T-` split.

## Registered models and tools

All 33 entries in the feed (run 2026-09-24, data as of 2026-09-23). Rating = the first clause of the card's
`validation.rating`; the full text (scope, conditions) is on each entry's page. Tools marked n/a carry a review, not a
validation rating. Repo = where the card, development and validation documents live.

| ID | Name | Class | Tier | Rating (head) | Repo |
|---|---|---|---|---|---|
| M-001 | Moonshot Odds Model | Model · ML/Stat | 2 | FIT FOR LIMITED USE | [moonshot-odds-model](https://github.com/Digantdc/moonshot-odds-model) |
| M-002 | Capital reverse-DCF & ROIC engine | Model · Structural | 1 | FIT FOR LIMITED USE | [trading-cockpit/models/M-002](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-002) |
| M-003 | Valuation Lens Suite (8 lenses + 19 fair-value context models) | Model · Structural | 2 | FIT FOR LIMITED USE | [trading-cockpit/models/M-003](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-003) |
| M-004 | Options strategy tags (US + NSE) | Model · Rule | 2 | FIT FOR LIMITED USE | [trading-cockpit/models/M-004](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-004) |
| M-005 | Options Picks structure selector | Model · Rule | 2 | NOT VALIDATED | [trading-cockpit/models/M-005](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-005) |
| M-006 | Option Lens Suite V/E/S/T/F/X | Model · ML/Stat | 2 | FIT FOR LIMITED USE | [trading-cockpit/models/M-006](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-006) |
| M-007 | Wing pricing — SHAPE × VOL | Model · ML/Stat | 3 | FIT FOR LIMITED USE | [trading-cockpit/models/M-007](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-007) |
| M-008 | Strategy Board — 24 structures × 4 expiry rungs | Model · Structural | 2 | NOT VALIDATED | [trading-cockpit/models/M-008](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-008) |
| M-009 | Option pricing models — Option Pricer | Model · Structural | 3 | FIT FOR PURPOSE | [trading-cockpit/models/M-009](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-009) |
| M-010 | Dealer gamma / OI positioning (GEX) | Model · Structural | 3 | NOT VALIDATED | [trading-cockpit/models/M-010](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-010) |
| M-011 | Daily Picks — Two-Track Screen | Model · Rule | 2 | FIT FOR LIMITED USE | [trading-cockpit/models/M-011](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-011) |
| M-012 | High/Low Retest Strength | Model · ML/Stat | 2 | FIT FOR LIMITED USE | [trading-cockpit/models/M-012](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-012) |
| M-013 | Pre-open Gap Board | Model · Rule | 4 | FIT FOR LIMITED USE | [trading-cockpit/models/M-013](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-013) |
| M-014 | Swing Setup Score | Model · ML/Stat | 3 | NOT RELIABLE | [trading-cockpit/models/M-014](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-014) |
| M-015 | Chart Pattern Scanner | Model · Rule | 4 | NOT RELIABLE | [trading-cockpit/models/M-015](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-015) |
| M-016 | Candlestick Pattern Scanner | Model · Rule | 4 | NOT RELIABLE | [trading-cockpit/models/M-016](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-016) |
| M-017 | Moving-Average Support/Resistance Episodes | Model · Rule | 4 | NOT RELIABLE | [trading-cockpit/models/M-017](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-017) |
| M-018 | Volume Climax Base Rates | Model · ML/Stat | 4 | NOT VALIDATED | [trading-cockpit/models/M-018](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-018) |
| M-019 | Realized-Volatility Forecaster | Model · ML/Stat | 2 | FIT WITH CONDITIONS | [trading-cockpit/models/M-019-rv-forecaster](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-019-rv-forecaster) |
| M-020 | Crash-Odds Model | Model · ML/Stat | 3 | NOT RELIABLE | [trading-cockpit/models/M-020-crash-odds](https://github.com/Digantdc/trading-cockpit/tree/main/models/M-020-crash-odds) |
| M-021 | Swing Target Odds Model | Model · ML/Stat | 2 | NOT FIT | [swing-target-odds-model](https://github.com/Digantdc/swing-target-odds-model) |
| M-022 | Swing Excess-Return Ranker | Model · ML/Stat | 2 | FIT WITH CONDITIONS | [swing-excess-return-ranker](https://github.com/Digantdc/swing-excess-return-ranker) |
| T-001 | Fundamentals pipeline & composites | Tool · Data | 4 | n/a (tool) | [trading-cockpit/models/T-001](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-001) |
| T-002 | Cost-of-capital calculator (WACC / ROIC / cost of debt) | Tool · Calculator | 3 | FIT FOR PURPOSE | [trading-cockpit/models/T-002](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-002) |
| T-003 | Countries board (macro, GDP and world-cap dedupe) | Tool · Report | 4 | n/a (tool) | [trading-cockpit/models/T-003](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-003) |
| T-004 | Sector rotation & leaderboard | Tool · Report | 4 | n/a (tool) | [trading-cockpit/models/T-004](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-004) |
| T-005 | Options chain / IV / OI pipeline (IBKR + NSE) | Tool · Data | 3 | n/a (tool) | [trading-cockpit/models/T-005](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-005) |
| T-006 | Options tag audit harness | Tool · Report | 3 | n/a (tool) | [trading-cockpit/models/T-006](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-006) |
| T-007 | IV history fetch | Tool · Data | 4 | n/a (tool) | [trading-cockpit/models/T-007](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-007) |
| T-008 | IBD Scoreboard | Tool · Report | 4 | n/a (tool) | [trading-cockpit/models/T-008](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-008) |
| T-009 | Paper Trade Tracker | Tool · Report | 4 | n/a (tool) | [trading-cockpit/models/T-009](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-009) |
| T-010 | Macro Gauges | Tool · Data | 4 | n/a (tool) | [trading-cockpit/models/T-010](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-010) |
| T-011 | FX / Currencies Board | Tool · Calculator | 4 | n/a (tool) | [trading-cockpit/models/T-011](https://github.com/Digantdc/trading-cockpit/tree/main/models/T-011) |

## Status and known gaps (2026-09-24)

- Options family (M-004 US branch, M-005 to M-010, T-005 US chains) is frozen at 2026-09-15: the IB Gateway is not
  running, and only the owner can start it. Details and the full review: `docs/ESTATE_ASSESSMENT_2026-09-24.md`.
- No panel-less mode: without the cockpit's price panel the engine stops at the first entry that publishes outputs (step 4.1).
- Links to the five private repos work only for accounts with access.
- `ui/` copies can lag the live cockpit code.
