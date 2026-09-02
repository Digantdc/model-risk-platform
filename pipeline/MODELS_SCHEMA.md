# Models platform — data contract (web/data/models.json)

Built by `pipeline/engine_models.py` from: `pipeline/models_registry.json` (model list → local
repo path + GitHub URL), each model repo's `MODEL_CARD.json` (narrative + ratings + links +
pointers to result files), and `data/model_outputs.json` (accumulated output snapshots, IBD-style,
with forward performance recomputed from `data/ohlcv.parquet` on every run).

```jsonc
{
  "as_of": "2026-09-01",                      // engine run date (drives freshness indicator)
  "policy": {                                  // tiering + cadence policy (rendered on Policy view)
    "materiality_levels": ["High","Medium","Low"],
    "complexity_levels":  ["High","Medium","Low"],
    "tier_matrix": {"High|High":1,"High|Medium":1,"High|Low":2,"Medium|High":2,"Medium|Medium":2,
                    "Medium|Low":3,"Low|High":3,"Low|Medium":3,"Low|Low":4},
    "cadence": {"1":{"retrain_months":1,"revalidate_months":6,"monitor":"monthly"},
                "2":{"retrain_months":3,"revalidate_months":12,"monitor":"monthly"},
                "3":{"retrain_months":6,"revalidate_months":24,"monitor":"quarterly"},
                "4":{"retrain_months":12,"revalidate_months":36,"monitor":"annual/trigger"}},
    "definitions": {"materiality":"...","complexity":"...","tiers":{"1":"...","2":"...","3":"...","4":"..."}},
    "source_doc": "https://github.com/.../MODEL_TIERING_POLICY.md"
  },
  "models": [ {
    "id": "M-001", "name": "Moonshot Odds Model", "slug": "moonshot",
    "category": "Equity · cross-sectional ML", "asset_class": "US equities",
    "summary": { ... },                        // schema v2 — the inventory row; see "summary (v2)" below
    "status": "production",                    // development | validated | production | monitoring | retired
    "owner": "Digant", "created": "2026-09-01",
    "version": "v2", "versions": [             // lineage, newest last
      {"v":"v1","date":"2026-09-01","summary":"...","metrics":{"auc":0.846,"prec20":0.168}} ],
    "tier": 2, "materiality": {"rating":"Medium","rationale":"..."},
    "complexity": {"rating":"High","rationale":"..."},
    "cadence": {"retrain_months":3,"revalidate_months":12,"last_retrain":"2026-09-01",
                "next_retrain":"2026-12-01","last_validation":"2026-09-01","next_validation":"2027-09-01",
                "overdue": false},
    "links": {"github":"...","dev_report":"...","validation_report":"...","workbook":"...","artifact":"..."},
    "data_sources": [{"name":"TradingView daily OHLCV","use":"features+labels","pit":true}, ...],
    "development": {                           // one entry per development-document section
      "purpose":"...","use":"...","business_need":"...",
      "data_inputs":"...","methodology":"...","how_built":"...",
      "assumptions":["..."],"limitations":["..."],"testing":"...",
      "performance": {"headline":[["OOT AUC","0.845"],["KS","0.55"],["precision@20","18.7%"]],
                      "table":[{"metric":"AUC","dev_cv":0.843,"oot1":0.826,"oot2":0.845}] },
      "features": {"n":48,"blocks":[{"name":"volatility","share_pct":58.6}, ...],
                   "top":[{"feature":"atr_pct","share_pct":20.2,"direction":"+"}, ...]}
    },
    "validation": {                            // one entry per validation-report section
      "date":"2026-09-01","validator":"independent 7-lane review",
      "rating":"FIT FOR LIMITED USE — RELIABLE WITH CONDITIONS",
      "reliance":"...","conditions":[{"id":"C1","text":"...","status":"open"}],
      "sections": {"conceptual_soundness":"...","data_quality":"...","implementation":"...",
                   "replication":"...","backtesting":"...","benchmarking":"...",
                   "sensitivity":"...","monitoring":"...","governance":"..."},
      "observations":[{"id":"V-01","severity":"High","title":"...","remediation":"...","status":"open"}],
      "counts":{"High":8,"Medium":10,"Low":7}
    },
    "monitoring": {                            // time series for charts (may be empty initially)
      "series":[{"name":"oot_auc_by_year","points":[["2023",0.826],["2024",0.862]]}],
      "psi_alerts":[{"feature":"vix","psi":3.14}]
    },
    "outputs": {                               // IBD-style latest picks
      "as_of":"2026-08-31","universe_scored":3023,"ranking_column":"score",
      "columns":[{"key":"symbol"},{"key":"rank"},{"key":"tier"},{"key":"score","fmt":"0.000"},
                 {"key":"p150","fmt":"pct"},{"key":"thesis"},{"key":"flags"}],
      "rows":[{"symbol":"ENVX","rank":1,"tier":"A","score":0.219,"p150":0.091,"thesis":"...","flags":""}]
    },
    "outputs_history": [                       // one per snapshot date; forward perf recomputed each run
      {"date":"2026-08-31","n":83,"picks":["ENVX","EOSE",...],
       "forward":{"days":0,"mean_ret":null,"median_ret":null,"hit50":null,"hit100":null,"hit150":null,
                  "spy_ret":null,"ew_universe_ret":null}}
    ]
  } ]
}
```

### outputs v2 (IBD-style, 2026-09-02) — additional keys on each model
```jsonc
"outputs": {
  "full_columns": [{"key":"symbol","label":"Symbol","fmt":null}, {"key":"score","label":"Score 12m","fmt":"0.000"},
                   {"key":"p150","label":"p(+150%)","fmt":"pct"}, ...],   // fmt: null | "0.000" | "pct" | "0.0" | "0"
  "full_url": "https://github.com/.../results/scores_today_v3.csv",       // the WHOLE output stays on GitHub
                                                                          // (owner decision 2026-09-02: site = picks only)
  "recommendations": [ {...rows that passed the production screen, keys = outputs.columns incl. thesis,
                        + basket (bool: first basket_k by score = validated core basket), name, sector...} ],
  "basket_k": 20, "n_basket": 20,
  "rows": "(alias of recommendations, kept for compatibility)"
},
"tracking": [ {                                   // one row per (vintage, pick); IBD-style forward tracking
  "symbol":"EOSE","vintage":"2026-09-01","version":"v3","entry_date":"2026-09-01","entry_close":7.12,
  "last_date":"2026-09-02","close":7.30,"ret_now":0.025,"mfe_pct":0.04,"mae_pct":-0.01,
  "hi_since_date":"...","lo_since_date":"...","days_since":1,"sessions_since":1,"spy_ret":0.003,"alpha_now":0.022,
  "hit50":false,"hit100":false,"hit150":false,"hit150_ever":false,"hit50_ever":false,
  "state_now":"0..+50%","verdict":"working","thesis":"..." } ],
"outputs_history[].forward": "+ median_mfe, median_mae, hit150_ever (per-vintage scoreboard, whole screen)",
"outputs_history[].forward_basket": "same shape, computed on basket=true picks only (the validated K)",
"outputs_history[].n_basket": 20
// UI (2026-09-02): the per-pick tracking table is NOT rendered — the site shows "Results by vintage"
// only (Screen row + Core basket row per snapshot date); `tracking[]` stays in the feed for tooling.
```
Snapshots persist each pick's `entry_close` at creation (data/model_outputs.json) so tracking never
drifts with later panel revisions. Fractions everywhere (×100 on display).

### summary (v2, 2026-09-02) — the inventory row
One block per model so 100 models can be read at a glance: what question it answers, how, on what,
what it emits, what it currently likes, and how well it scores. Authored in the model repo's
`MODEL_CARD.json` (top-level `summary`, beside `asset_class`); the engine passes it through and
fills anything missing from the card's own `development` narrative — it never invents a claim.

```jsonc
"summary": {
  "region":   ["US"],                       // codes: US | India | Singapore | Europe | UK | Global
  "scope":    "single-country",             // single-country | multi-country | global
  "problem":  "Which US-listed stocks return ≥+150% over 12 months, …?",  // the thesis, ≤110 chars
  "method":   "RandomForest classifier, monthly cohorts, purged-block CV",  // ≤60
  "inputs":   "42 price/volume/regime features + 13 SEC point-in-time fundamentals",  // ≤80
  "output":   "Rank-ordered monthly shortlist; p(+150%) over 12m, consumed as ranks", // ≤80
  "horizon":  "12m (+6m companion)",        // rendered as a chip next to the output
  "universe": "US listings ≥$2M/day, ≥$1, ≥1y listed (~3,000 names)",      // ≤60
  "used_for": ["25% momentum/speculative sleeve", "Models · Outputs"],     // consuming sleeves/tabs → filter
  "perf":     [["Gate AUC 12m","0.826"], ["prec@20","17.9% vs 4.9% base"], ["Decile-10 lift","3.3×"]],  // ≤3 pairs
  // engine-written, never authored in the card:
  "top_picks": [{"symbol":"EOSE","rank":11,"thesis":"…"}],                 // first 3 outputs.recommendations
  "as_of_picks": "2026-09-01"               // snapshot date those picks came from
}
```

Engine fallbacks when a card omits a field (`build_summary(card, outputs)`):

| field | fallback |
|---|---|
| `region` | keyword map (word-boundary) over `asset_class` + `category` + `development.purpose` |
| `scope` | region count: 1 → `single-country`, ≥2 → `multi-country`, contains `Global` → `global` |
| `problem` | first sentence of `development.purpose` |
| `method` | first clause of `development.methodology` (to the first `.`, `;` or dash) |
| `inputs` | first clause of `development.data_inputs` |
| `output` | first sentence of `development.use` |
| `perf` | `development.performance.headline[:3]` |
| `horizon`, `universe`, `used_for` | empty — the UI renders "—" |
| `top_picks`, `as_of_picks` | always engine-written from `outputs.recommendations`, so the UI never scans the outputs table |

UI: the Models inventory has three column sets — **Overview** (region · problem · method · inputs ·
output+horizon · top picks · performance · status/tier/rating), **Governance** (cadence dates,
observation counts, repo) and **All** — plus Region and Used-for filters. Search matches
problem/method/output text as well as id/name/category.

UI contract: the Models tab renders ONLY from this file; symbol cells link into the existing
Companies/Fundamentals views via the dashboard's existing symbol-navigation helper.
