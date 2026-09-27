# DATA_MANIFEST — model-risk-platform

This repo tracks no data files. The engine fetches nothing: it reads the files below and writes the Model Hub feed.
Paths outside this repo are given relative to `<project root>`, the folder that holds this repo and the repos it reads
(see README, "Replicate"). Figures as of 2026-09-24.

| Path | What it is | Rows / size | as_of | Producer (command) | Source | In git? |
|---|---|---|---|---|---|---|
| `pipeline/models_registry.json` | registry: 3 model repos with their own card + the include glob for dashboard-native cards; `root` / `dashboard` folder names | 3 explicit + 1 glob | 2026-09-24 | hand-edited | this repo | yes (here) |
| `pipeline/policy.json` | tier matrix, cadence by tier, monitoring triggers, model-vs-tool test | 1 file | last changed 2026-09-09 | hand-edited | this repo | yes (here) |
| `pipeline/decisions.json` | owner decision queue (D-001 … D-006) | 6 items, all open | last changed 2026-09-09 | hand-edited | this repo | yes (here) |
| `growth-model/MODEL_CARD.json`, `swing-odds-model/MODEL_CARD.json`, `swing-excess-ranker/MODEL_CARD.json` | cards of the three model repos (M-001, M-021, M-022) | 3 files | per card | each repo's finalize step | the model repos | yes (in each repo) |
| `sp500-dashboard/models/<ID>/MODEL_CARD.json` | cards of the 30 dashboard-native entries | 30 files | per card | written with each entry's validation | trading-cockpit | yes (cockpit) |
| result files named in a card (`panels`, `artifacts`, `outputs.source`, `outputs.stamp`, `monitoring_regime`) | validation panels, scores, monitoring snapshots | per card | per run | each model repo's scoring / monitoring job | the model repos | yes when ≤ 10MB (in each repo) |
| `sp500-dashboard/models/<ID>/outputs.json` | ranked lists of dashboard-native entries | per entry | per run | `python3 "<project root>/sp500-dashboard/pipeline/export_model_outputs.py"` | the cockpit's `web/data` | cockpit decides |
| `sp500-dashboard/data/ohlcv.parquet` | daily OHLCV panel, all markets (the engine reads US closes for forward performance) | 34,873,906 rows · 761MB | 2026-09-23 close | cockpit close pipeline (`run_all.sh` / `run_close_refresh.sh`) | TradingView | **no** (licence, size) |
| `sp500-dashboard/data/benchmarks.parquet` | benchmark closes (SPY for alpha) | 38,043 rows · 2MB | 2026-09-23 close | cockpit close pipeline | TradingView | **no** (licence) |
| `sp500-dashboard/data/universe.csv` | symbol list with region (the engine keeps the 3,682 US names) | 16,541 rows · 1.5MB | 2026-09-24 | cockpit close pipeline | TradingView scanner | cockpit decides |
| `sp500-dashboard/web/data/mrm_models.json` | **output**: the Model Hub feed (33 entries) | 25.2MB | data 2026-09-23, run 2026-09-24 | `python3 pipeline/engine_models.py` (via the cockpit shim) | derived | no (> 10MB; rebuilt every close run) |
| `sp500-dashboard/data/model_outputs.json` | **output, irreplaceable**: vintage history, i.e. each scoring date's published picks with their entry prices (M-001 2, M-005 4, M-007 4, M-008 4, M-011 15, M-021 11, M-022 10 vintages). A local `model_outputs.json.bak` beside it holds the file as the last live run loaded it | 7 entries · 11.1MB | 2026-09-24 | `python3 pipeline/engine_models.py` (not rewritten in `--out` scratch mode; a file that exists but does not parse stops the run with exit 3, nothing written) | engine-written snapshots: forward stats are recomputed every run, but past picks and entry prices **cannot be re-derived** | **no**: the cockpit gitignores `data/`. Off-machine copies: the cockpit's `data-2026-09-24` release (`model_outputs_2026-09-24.json`) and, from the next monthly pack on, the rebuild kit's irreplaceable-data asset (`scripts/pack_assets.sh` lists it since 2026-09-25) |
| `sp500-dashboard/web/data/mrm_boot.json` | **output**: slim file the site loads first | 0.05MB | 2026-09-24 | cockpit shim `pipeline/engine_models.py` → `build_mrm_boot.py` | derived | cockpit decides |
