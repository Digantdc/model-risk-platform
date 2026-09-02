# Models platform — data contract (web/data/mrm_models.json)

Built by `pipeline/engine_models.py` from: `pipeline/models_registry.json` (model list → local
repo path + GitHub URL), each model repo's `MODEL_CARD.json` (narrative + ratings + links +
pointers to result files), and `data/model_outputs.json` (accumulated output snapshots, IBD-style,
with forward performance recomputed from `data/ohlcv.parquet` on every run).

```jsonc
{
  "schema_version": 2,                         // bumped 2026-09-02 — see "schema v2" at the end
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

---

## schema v2 (2026-09-02) — card-declared panels, validator, summaries, triggers

`schema_version: 2` appears at the top of the feed and on every model. Everything below is
**additive**: every v1 key is still written with the same shape, so a UI built against v1 keeps
working. The engine is `pipeline/engine_models.py`; the policy it evaluates is
`pipeline/policy.json`; the card checker is `pipeline/validate_card.py`.

### Feed level

| key | meaning |
|---|---|
| `schema_version` | `2` |
| `alerts[]` | every breached trigger across all models: `{id, severity:"red"\|"amber", model_id, model, text, view, trigger_id, since}`. Red first. Deep-link target is `#mrm/<model_id>/<view>`. |
| `policy` | now loaded from `pipeline/policy.json` rather than a dict in the engine. Same keys as v1 plus `version`, `effective`, `psi_bands` and `triggers[]`. |
| `summary.alerts_by_severity` | `{red, amber}` counts |
| `summary.card_issues` / `summary.card_errors` | totals across models |

### Model level

| key | meaning |
|---|---|
| `schema_version` | `2` |
| `card_issues[]` | `{path (JSON pointer), severity:"error"\|"warn", msg}` from `validate_card.py` plus every artifact this run failed to read. **A dead path is an issue, never a blank panel.** Render as an amber "card issues (N)" chip in the model header. |
| `card_issue_counts` | `{error, warn}` |
| `panels` | `{<panel_id>: {status:"ok"\|"missing"\|"error", path, as_of, error?}}` — one entry per `panels` key on the card. When `status=="ok"` the file's JSON is embedded **verbatim** at `m.<panel_id>`. |
| `calibration` | the embedded `results/calibration_v1.json` (present iff `panels.calibration.status=="ok"`) |
| `monitoring_v2` | the embedded `results/monitoring_v1.json`, with `triggers` and `outcome.matured_cohorts[].hit_rate` filled in by the engine |
| `development.summary` | `{verdict, evidence[{label,value,vs,note}] (3-6), caveats[] (≤2), build{version,trained_through,data_snapshot,commit,run_date}}` |
| `validation.summary` | `{rating, verdict, may_use[], must_not[], top_findings[{id,severity,title}] (≤3), open_high, oldest_open_days, open_conditions[], date, validator}` |
| `verdict_strip` | one line ≤160 chars for the header of all six sub-views: `"{rating} · {n} open High (oldest {d}d) · {perf₀} · retrain due {date}"` |
| `triggers[]` | evaluated policy triggers (mirror of `monitoring_v2.triggers` so a model with no monitoring panel still reports): `{id,name,metric,value,threshold,rule,severity,view,action,state,since,note}`, `state ∈ ok\|watch\|breach\|not_measurable` |
| `trigger_state` | worst state across triggers |
| `alerts[]` | this model's breached triggers, same shape as the feed-level list |

`state: "not_measurable"` is load-bearing: a trigger that cannot be computed yet says so, with
the reason in `note` and (where known) `measurable_from`. It is never silently `ok`.

### What the card now declares (and the engine no longer hardcodes)

```jsonc
"panels":   {"calibration": "results/calibration_v1.json",
             "monitoring_v2": "results/monitoring_v1.json"},   // {id: path}; embedded verbatim at m[id]
"derived":  {"versions":    [{"v":"v3","file":"…json","only_if_empty":true,
                              "map":{"gate_auc":"gate_eval.auc", …}}],   // dotted key paths
             "performance": [{"key":"v3_gate","file":"…json","map":{…}}]},
"monitoring_regime": {"file":"results/shortlists_v3.json","key":"regime"},
"outputs":  {"full_columns":[{"key","label","fmt"}],            // was FULL_COLS in the engine
             "stamp":{"files":["results/shortlists_v3.json", …],"key":"score_date"}}
```

**A second model that ships only a `MODEL_CARD.json` with a `panels` map renders every panel it
declares with no engine edit.** That is the acceptance test for item 3, and it is exercised by the
scratch-registry run described below.

### Fallback table — what happens when a card omits a key

| card key | present | absent |
|---|---|---|
| `development.summary` | used as-is; engine still fills `build` | composed: `verdict` = first sentence of `development.use` (else `purpose`); `evidence` = `summary.perf` then `development.performance.headline`, each split on `" vs "` into `value` / `vs`; `caveats` = first 2 of `development.limitations` |
| `development.summary.build` | used | `{version, trained_through (last version's `metrics.fit_cutoff`, else `cadence.last_retrain`), data_snapshot (`outputs.as_of`), commit (`git rev-parse --short HEAD` of the model repo), run_date}` |
| `validation.summary` | used as-is | composed: `verdict` = first sentence of `validation.reliance`; `may_use` / `must_not` = the reliance sentence split on `CAN rely on …` / `CANNOT rely on …`; `top_findings` = up to 3 open observations, High first |
| `validation.summary.open_high` / `oldest_open_days` | — | always engine-computed from the parsed observations (`raised`, else the validation date) |
| `panels` | each path loaded and embedded | no panel keys; the panel triggers report `not_measurable` |
| `derived` | applied | nothing derived; `versions[].metrics` and `development.performance` stay as authored |
| `outputs.full_columns` | used | falls back to `outputs.columns` |
| `outputs.stamp` | first file carrying the key wins | `outputs.as_of` is `null` and no snapshot is persisted |
| `outputs.source` | table built | model renders with no outputs table (not an error) |
| `materiality`/`complexity` rating unknown | tier from the matrix | tier 3, **and** a `card_issues` error — never a silent default |

### Triggers (`pipeline/policy.json` → `policy.triggers[]`)

| id | severity | fires when |
|---|---|---|
| `psi_breach` | red | any cross-sectional feature-month PSI > 0.25 |
| `psi_sustained` | amber | some cross-sectional feature has PSI > 0.10 for ≥3 consecutive months |
| `outcome_floor` | red | realised top-k hit rate below `monitoring_v2.outcome.hit_rate_floor` for 3 consecutive matured cohorts |
| `open_high_observation` | amber | `validation.open_high > 0` |
| `retrain_overdue` | amber | today past `cadence.next_retrain` |
| `validation_overdue` | amber | today past `cadence.next_validation` |

Market-wide rows in the PSI strip (`features[].kind == "market"` — `ew_r12m`, `vix`, `breadth_200`)
carry one value per cohort, so their PSI is a degenerate point mass. They stay in the heat-strip
(the regime is this model's largest known risk) but the PSI triggers scope to
`kind == "cross_sectional"`; each market row carries `pctile_vs_baseline` and a `note` saying so.

### Commands

```bash
python3 pipeline/validate_card.py <MODEL_CARD.json>      # exit 1 on any error, prints severity/pointer/message
python3 pipeline/engine_models.py                        # write web/data/mrm_models.json
python3 pipeline/engine_models.py --test-breach /tmp/breach_feed.json
        # injects a synthetic PSI 0.30 cell in memory, writes the feed to that scratch path only,
        # and must produce a red alert with trigger_id "psi_breach" for M-001
python3 pipeline/engine_models.py --registry /tmp/reg.json --out /tmp/feed.json
        # dry-run a new or deliberately broken card without touching the live feed or model_outputs.json
```

`--out` (and therefore `--test-breach`) sets scratch mode: `data/model_outputs.json` is read but
never rewritten.
