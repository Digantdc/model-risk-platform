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

UI contract: the Models tab renders ONLY from this file; symbol cells link into the existing
Companies/Fundamentals views via the dashboard's existing symbol-navigation helper.
