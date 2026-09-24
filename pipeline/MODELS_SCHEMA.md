# Models platform — data contract (web/data/mrm_models.json)

Built by `pipeline/engine_models.py` from: `pipeline/models_registry.json` (model list → repo
folder relative to the projects root + GitHub URL), each model repo's `MODEL_CARD.json` (narrative + ratings + links +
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
                                                                          // (card value; else links.github + outputs.source for a model repo)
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

## schema v3 (2026-09-03) — models AND tools: classification, frequency, outputs_status, registry include, exporter contract

`schema_version: 3` on the feed and on every entry. **Additive**: every v2 key keeps its shape, so a
v2 reader keeps working. Spec/state: `MODEL_HUB_STATE.md`. Policy: `pipeline/policy.json` v1.1
(`classification_test`, `regulations[]`); prose: `docs/MODEL_TIERING_POLICY.md` §0.

### Feed level (new)

| key | meaning |
|---|---|
| `meta.counts` | contracted home of the counts: every `summary` key plus `models`, `tools`, `by_class_label` (`{"Model · ML/Stat": n, "Tool · Calculator": k, …}`), `by_status_kind`, `outputs_empty`. `summary` mirrors the same keys so v2 readers keep working. |
| `meta.registry` | `{explicit, discovered}` — entries that came from `models[]` vs from `include[]` globs |
| `models[]` order | by id: `M-###` first, then `T-###`, numeric within a prefix |
| `policy.classification_test` / `policy.regulations[]` | the decision test (T0-T3, rules, subtypes, DQM rule, ids) and the jurisdiction rows (row shape: `policy.regulations_row_shape`) for the policy view |

### Entry level (new keys on every model and tool)

| key | meaning |
|---|---|
| `classification` | `{class, subtype, tests{complex, estimates_unknown, theory_assumptions, decision_use, fitted_to_data}, rationale, feeds[], review_as_model, override, declared_class, test_class, effective_class, override_applied, derived[]}`. `class` **is** the effective class (override > card > tests > id prefix); `declared_class` / `test_class` keep any disagreement visible; `derived` lists what the engine filled (`"class"`, `"subtype"`). Unrecorded tests are `null`. |
| `frequency` | `{scoring, scoring_note, data_refresh, retrain, revalidation, monitoring, derived[]}`. `scoring` is **never invented** (`""` = the card is silent). `retrain` from the tier when absent (1→monthly, 3→quarterly, 6→semi-annual, 12→annual), except a tool without fitted parameters → `"n/a (no fitted parameters)"`; `revalidation` = `"{revalidate_months}m"`; `monitoring` = the tier's monitor line. |
| `summary.class`, `summary.class_label` | `"model"` \| `"tool"`; label ∈ `Model · ML/Stat`, `Model · Structural`, `Model · Rule`, `Tool · Calculator`, `Tool · Data`, `Tool · Report` |
| `summary.freq` | inventory string from scoring + retrain: `"Daily · retrain Q"`, `"Monthly · retrain M"`, `"Nightly · no retrain"`, `"retrain Q"` (scoring unknown). Abbreviations M / Q / 6m / A; `"no retrain"` when retrain is n/a. |
| `status_kind`, `summary.status_kind` | free-text `status` → `production` \| `research` \| `context-only` \| `retired` \| `other` (colour key for the inventory) |
| `outputs_status`, `summary.outputs_status` | `"ok"` (table built) or `"empty"` (`outputs: null` / absent, source file missing, no rows, ranking column absent or non-numeric, no `symbol` column) |
| `outputs_note` | the card's `outputs_note` when present; else `"This entry publishes no ranked list."` when empty; `null` when ok without a note |
| `outputs_reason` | the engine's reason for an empty table (`null` when ok) — tooling, not UI copy. A declared-but-empty source is also a `card_issues` warn. |
| `policy_scope` | `"model"` · `"tool_reviewed_as_model"` · `"tool"` — whether triggers, cadence and validation apply. For `"tool"` every not-measurable trigger's `note` reads "not applicable — tool …"; `trigger_state` stays `"ok"` and `alerts` is `[]`. |
| `components[]` | pass-through (sub-engines / composite parts) |
| `card_source` | `{discovered: bool, dir}` — `dir` is the card directory's basename only (no local paths in the feed) |
| `links` | passed through; `github` filled from the registry when the card's is absent or null. For an explicitly registered model repo (card at its repo root, `github` = the repo root URL) relative values (`code/`, `docs/DEV.md`, list items) become `<github>/tree|blob/main/<path>`; discovered dashboard-native cards keep their site-relative links. Cards may carry `dev_doc_md` / `validation_doc_md` as URLs relative to `web/`, e.g. `data/mrm_docs/M-002/DEVELOPMENT.md`. |
| `validation.summary.status` | `"n/a"` on a tool whose card says so; its `verdict` is the card's `validation.note` |
| `verdict_strip` (tools) | `"Tool · Calculator · validation n/a[ · reviewed as a model][ · feeds M-002, …]"` |

### Card keys (schema v3)

```jsonc
"classification": {"class": "model|tool", "subtype": "ml|structural|rule|calculator|data|report",
  "tests": {"complex": true, "estimates_unknown": true, "theory_assumptions": true, "decision_use": true, "fitted_to_data": true},
  "rationale": "≤240 chars — which test passes/fails", "feeds": ["M-002"], "review_as_model": false,
  "override": null},                       // or {"class": "model", "by": "owner", "date": "2026-09-03", "why": "…"}
"frequency": {"scoring": "intraday|daily|nightly|weekly|monthly|quarterly|on-demand|n/a", "scoring_note": "06:15 SGT run_all.sh",
  "data_refresh": "daily", "retrain": "monthly|quarterly|semi-annual|annual|n/a (…)", "revalidation": "12m", "monitoring": "…"},
"validation": {"status": "n/a", "note": "how the tool is reviewed instead"},   // tools only (unless review_as_model)
"outputs": null, "outputs_note": "why there is no ranked list",               // or an outputs block (next section)
"components": ["engine_capital.py"],
"links": {"github": null, "dev_doc_md": "data/mrm_docs/T-001/DEVELOPMENT.md", "validation_doc_md": "…"}
```

Validator (`validate_card.py`): `classification` and `frequency` are RECOMMENDED (warn when absent);
class / subtype outside the vocabularies = error; declared class disagreeing with the tests = warn
(record an override); override without class = error; a **production** model with
`validation.status: "n/a"` = error (warn when not production); `outputs: null` without
`outputs_note` = warn; id prefix not matching the class = warn.

### Registry `include[]` (auto-discovery)

`models_registry.json` → `"include": ["sp500-dashboard/models/*/MODEL_CARD.json"]`. Every match is
registered with `path` = the card's directory, `card` = its basename, `github` = `links.github` or
null. An explicit `models[]` entry wins on a duplicate id (logged "explicit entry wins"). The run
log lists every discovered id; `meta.registry` carries the counts.

Paths (2026-09-24): `models[].path`, `include[]` and `dashboard` are relative to the **projects root** —
the folder the repos are cloned beside. Resolution: `$MRM_PROJECTS_ROOT`, else the registry's `root`
(resolved against this repo's root; `".."` = the folder that holds model-risk-platform). Absolute paths
still work; `$DASHBOARD_ROOT` still overrides the dashboard folder. No local path is stored in the repo.

### Exporter contract — what `outputs.source` must contain

`sp500-dashboard/pipeline/export_model_outputs.py` runs every `models/*/export_outputs.py`
(cwd = the dashboard root, own process, must exit 0; a failure is logged and never aborts the run)
immediately **before** `engine_models.py` in `run_all.sh`. Each exporter writes the file the
card's `outputs.source` names, relative to the card directory: `outputs.json` (preferred) or
`outputs.csv`.

* **outputs.json** = `{"as_of": "YYYY-MM-DD", "rows": [ {…}, … ]}`. A bare list of rows is also
  accepted (then `as_of` comes from `outputs.stamp` or an `as_of` column). A CSV is the same rows.
* **Each row**: `symbol` (required — the dashboard symbol as it appears in `data/ohlcv.parquet`, so
  forward tracking can price it; non-US symbols stay in the table but are not tracked), the
  **ranking column** (numeric; rows with a non-numeric value are dropped), optionally the **screen
  column** (bool — passed the production screen; recommendations = screened rows, else the top
  `top_n`), the **thesis column** (one line of text; never invented when absent), `name`, `sector`,
  and every key listed in `outputs.columns` / `full_columns`.
* **Card block**: `"outputs": {"source": "outputs.json", "ranking_column": "score", "screen_column": "screen",
  "thesis_column": "thesis", "top_n": 40, "basket_k": 20, "columns": [{"key","label","fmt"}, …],
  "full_columns": […], "stamp": {"files": […], "key": "score_date"}, "full_url": "…"}`.
  `ranking_column` is required (else `outputs_status: "empty"` with the reason); `columns` defaults
  to symbol / rank / score; `basket_k` marks the first K screened rows as the core basket — set it
  to the validated K, or to `top_n` when no basket was validated.
* **`as_of` precedence**: `outputs.stamp` files → `as_of` in outputs.json → an `as_of` column →
  `null` (then no vintage is persisted). The engine sorts by the ranking column descending, writes
  `rank` / `score` / `screen` / `thesis` / `basket`, persists one vintage per `as_of` in
  `data/model_outputs.json` (non-scratch runs only) and tracks forward performance from
  `data/ohlcv.parquet`.
* A card with no ranked list declares `"outputs": null` plus an `outputs_note`; the Outputs view
  then says "empty" — never an invented list.

### Fallback table (v3 additions)

| card key | present | absent |
|---|---|---|
| `classification.class` | used (an override wins) | from the tests (T0-T3), else the id prefix; `derived` lists `"class"` |
| `classification.subtype` | used | model: `ml` when the card's own methodology names a fitted method (random forest, boosting, classifier, regression, …), else `structural`; tool: `calculator`; `derived` lists `"subtype"` |
| `frequency.scoring` | used | `""` — never invented; `summary.freq` shows the retrain part only |
| `frequency.retrain` | used | tier cadence; tools without fitted parameters: `n/a (no fitted parameters)` |
| `outputs` | table built when the source is readable | `outputs_status: "empty"` + `outputs_note` |
| `validation` on a tool | rating etc. as for a model | `{"status": "n/a", "note"}` accepted; `verdict_strip` says so |

### Commands (v3)

```bash
python3 pipeline/engine_models.py --registry R.json --out OUT.json     # include[] globs in R.json are honoured
python3 "<project root>/sp500-dashboard/pipeline/export_model_outputs.py" [ID …]   # run exporters (all, or only these ids)
```

## schema v3.1 (2026-09-03) — compact summary fields for the inventory row (additive, all optional)
`summary.method_name` (≤32) · `inputs_short` / `output_short` (≤48), after `summary.output`; validator
caps error only when present. Fallback: `method_name` = `method` cut at first `,` / ` — ` / `(`, word-
capped to 32 (no ellipsis); `inputs_short` / `output_short` = the long field word-capped to 48 + `…`.
Engine also always derives `summary.rating_short` (FIT / LIMITED / NOT VALIDATED / NOT RELIABLE / n/a,
from `validation.rating`) + `rating_note` (full text when longer), and `status_note` (`status` minus the `status_kind` word, when longer).

- v3.1 addendum (2026-09-03): `summary.surface` = {tab, face} (where the model runs; UI 'Group: Where it runs'); feed-level `decisions[]` from `pipeline/decisions.json` (owner decision queue, rows D-00n with model_id/title/question/options/recommendation/status/opened/decided/decision), `meta.counts.open_decisions`, per-entry `decisions_open`.
