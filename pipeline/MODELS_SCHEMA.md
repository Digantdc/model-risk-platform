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
  "basket_k": 20, "n_basket": 20
  // "rows" (a byte-identical alias of recommendations) is no longer written — v3.2 below
},
"tracking_file": "data/model_tracking/M-001.json",  // v3.2: where this model's tracking rows now live
                                                  //       (path relative to the cockpit root; not published)
"tracking_rows": 118,                             // v3.3: rows TRACKED this run (the population behind the
                                                  //       excursion stats); the file may persist fewer, see v3.3
"tracking": [ {                                   // v3.2: NOT in the feed any more — the shape of each row in
                                                  // tracking_file's "tracking" array. One row per (vintage, pick)
  "symbol":"EOSE","vintage":"2026-09-01","version":"v3","entry_date":"2026-09-01","entry_close":7.12,
  "last_date":"2026-09-02","close":7.30,"ret_now":0.025,"mfe_pct":0.04,"mae_pct":-0.01,
  "hi_since_date":"...","lo_since_date":"...","days_since":1,"sessions_since":1,"spy_ret":0.003,"alpha_now":0.022,
  "hit50":false,"hit100":false,"hit150":false,"hit150_ever":false,"hit50_ever":false,
  "state_now":"0..+50%","verdict":"working","thesis":"..." } ],
"outputs_history[].forward": "+ median_mfe, median_mae, hit150_ever (per-vintage scoreboard, whole screen)",
"outputs_history[].forward_basket": "same shape, computed on basket=true picks only (the validated K)",
"outputs_history[].n_basket": 20
// UI (2026-09-02): the per-pick tracking table is NOT rendered — the site shows "Results by vintage"
// only (Screen row + Core basket row per snapshot date). Tooling reads tracking from tracking_file (v3.2).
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
| `validation.summary.open_high` / `oldest_open_days` | — | always engine-computed from the observations (`raised`, else the validation date); `open_high` is `null` when finding status is not recorded (v3.4) |
| `panels` | each path loaded and embedded | no panel keys; the panel triggers report `not_measurable` |
| `derived` | applied | nothing derived; `versions[].metrics` and `development.performance` stay as authored |
| `outputs.full_columns` | used | falls back to `outputs.columns` |
| `outputs.stamp` | first file carrying the key wins | `outputs.as_of` is `null` and no snapshot is persisted |
| `outputs.source` | table built | model renders with no outputs table (not an error) |
| `outputs.tag` / `outputs.banner` (2026-12-17, D-024) | copied to `outputs.tag` / `outputs.banner`; the tag is a short label shown with the list (Hub model page, Outputs board, the today line), the banner the line printed above the list | no label |
| `outputs.compare` (2026-12-17, D-024) | `{file, key, label, short, note[, as_of_key]}`: the model-root JSON `file`'s `key` holds a baseline list of symbols for the same universe and date; the engine writes `outputs.compare = {label, short, note, as_of, source, rows:[{rank, symbol, name, sector, in_model}], overlap, n}` (names and sectors from the scored table, never invented) and the Hub draws it beside the basket | no comparison list; a missing file or key also drops it |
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

`data/model_outputs.json` is the only copy of past vintages, and they cannot be re-derived (2026-09-25).
Every run, scratch or live, stops with exit 3 and writes nothing when the file exists but does not parse,
when it is not an object keyed by model id, or when it is missing while `model_outputs.json.bak` exists.
A live run copies the file it loaded to `model_outputs.json.bak` before its first save. Any save that would
drop a loaded vintage or change any of its pick records is refused. The check is a per-vintage fingerprint
of the whole pick list, so a pick that lost a field is caught too. To restore, copy the `.bak` (or the latest
release copy) over the file. Coverage: until 2026-10-07 `entry_close`, `forward` / `forward_basket` and tracking priced
only names in the US panel (`prices()` kept `universe.csv` region US), so NSE (`.NS`) picks carried no `entry_close`
and were left out of every result. Since schema v4.1 (below) every `universe.csv` symbol is priced on its own market's
session calendar; picks persisted without an `entry_close` take their first close at or after the snapshot session.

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

## schema v3.2 (2026-09-25) — tracking leaves the feed; compact writing (`schema_version` stays 3)

Why: the feed reached 25.9 MiB and Cloudflare Pages rejects any file over 25 MiB, so the whole
public deploy failed. 82% of the bytes were `models[].tracking`, which no view renders (results-only
UI since 2026-09-02). M-021 tracks its whole ~2,250-name screen, so tracking grew ~1.6 MiB per
scoring date. Splitting the feed by model would not have been enough: M-021's tracking alone would
cross the cap within a few sessions.

- `models[].tracking` is **no longer in the feed.** The engine writes each model's rows, unchanged,
  to `data/model_tracking/<id>.json` under the cockpit root:
  `{schema_version, id, as_of, run_date, n, vintages[], tracking[]}`. Rows have the same shape as
  documented above. The file is pipeline-side only: `data/` is never published. The folder mirrors
  the feed, so a file is removed once its model has no tracking rows. The rows are derived data and
  can be recomputed at any time from `data/model_outputs.json` (the snapshot history with each
  pick's entry_close) plus the price panel.
- New entry keys `tracking_file` (path relative to the cockpit root) and `tracking_rows` (row count),
  present only when the model has tracking rows.
- `outputs.rows` is **no longer written.** It was a byte-identical alias of
  `outputs.recommendations`, and every reader (the Hub's `mrmOutRecs`, `build_mrm_boot.py`) takes
  recommendations first.
- The feed is written with compact separators and atomically (temp file + rename). The engine warns
  when it exceeds 20 MiB.
- Scratch runs (`--out X.json` / `--test-breach X.json`) write their tracking to `X_tracking/<id>.json`
  beside the scratch output, never to `data/model_tracking/`.
- Measured on 2026-09-25: the feed went from 25.9 MiB (24.1 compact) to 2.6 MiB. Tracking takes
  20.3 MiB across 7 files, 19.8 of it M-021. Hub rendering is unchanged, checked with a DOM
  fingerprint of every view.

## schema v3.3 (2026-09-25) — tracking cost: vectorised, persisted rows capped for screens (`schema_version` stays 3)

Why: v3.2 moved tracking out of the feed but left its cost in the engine. M-021 treats its whole
screen (~2,250 of ~2,900 scored names) as picks, so each scoring date added ~2,230 rows (~1.6 MiB)
to its tracking file. Every run recomputed all of them with a pandas loop per symbol. The engine also
re-read data/model_outputs.json (12 MB, ~1 MB more per M-021 vintage) once for every registry entry,
and a live run rewrote it once for every entry too. Runtime, memory and disk all grew with every
scoring date.

- **Computation.** Each vintage is tracked as one slice of the price panel (sessions since the
  snapshot × picks). The Results-by-vintage excursion stats (`median_mfe`, `median_mae`,
  `hit150_ever` in `forward` / `forward_basket`) come straight from those arrays: the medians are
  still taken over the 4-dp values a row carries. Row dicts are built only for persisted rows. Every
  value is bit-identical to v3.2. On 2026-09-25 all 27,529 rows and 106 stat blocks were compared,
  and the feed and data/model_outputs.json came out byte-identical between the old and new engines.
- **Persisted rows.** A vintage with more than 500 picks (`TRACK_SCREEN_PICKS` in the engine) is a
  screen, not a pick list. It persists only its core-basket rows (`basket: true`). The exception is
  the model's latest vintage, which keeps every row. Every pick of every vintage is still tracked.
  Today only M-021 is affected; the largest pick list elsewhere is M-007's 113.
- **File header.** The tracking file header gains `n_tracked` (every row tracked this run) and
  `capped_vintages` (the vintages persisted basket-only). `n` is still the number of rows in the file.
  The feed's `tracking_rows` equals `n_tracked`, so for a capped model it is no longer the file's row
  count. Dropped rows are derived data: rebuild them from data/model_outputs.json plus the price
  panel with `track_picks` + `tracking_rows(t)` (no `keep` mask).
- **Snapshot history.** data/model_outputs.json is read once per run and written once after the last
  model, atomically, in its existing layout (indent=0). It is also written once more whenever a model
  appends a new vintage, so the new vintage reaches disk at once. If the file exists but cannot be
  read, it is not written. Scratch runs never write it.
- **Measured 2026-09-25, 12 M-021 vintages.**
  - Live-mode engine run: 30.0–32.3 s → 8.8–9.2 s.
  - Scratch dry run: 14.3–14.7 s → 7.3–7.5 s.
  - Tracking compute: 4.4 s → 0.1 s.
  - M-021 tracking file: 19.8 → 1.7 MiB (26,731 → 2,356 rows).
  - What is left is fixed cost: the price-panel load (~4.6 s, which also sets peak memory at
    ~2–2.7 GB) and the per-card git lookups (~1 s).
  - The one input that still grows with every scoring date is data/model_outputs.json itself,
    ~1 MB per M-021 vintage of persisted pick lists.

## schema v3.4 (2026-09-25) — honest finding counts, rating class, reconciled validation date (`schema_version` stays 3)

Why: the Model Hub (v5) needs one meaning per name. The feed had three false signals. First, the
engine replaced a card's own `validation.observations` with the synthesis-artifact list, which is
empty when the card declares no synthesis artifact, so M-021 (19 findings) and M-022 (29) showed
none. Second, `validation.summary.open_high` was 0 on every card that records no finding status,
and the UI printed that as a green "0 open High". Third, 8 cards carry a `cadence.last_validation`
older than their validation report, so the re-validation clock ran from the wrong date. All
additions are additive; `rating_short` and `counts` keep their meaning.

- **Observations (E1).** Synthesis-table rows still win and still rewrite `validation.counts`.
  Without them, the card's own `validation.observations[]` pass through, and the card's `counts`
  stand as authored. Every row gains `status_class`: `closed` when the status leads with
  closed / done / resolved / mitigated, `open` for any other recorded status, `null` when no
  status is recorded.
- **Open findings (E2).** `validation.open_counts` = `{High, Medium, Low}` or `null`. Counted only
  where status is recorded: (1) observations with a status, counting the ones that are not closed;
  (2) else the card's `open_high` / `open_medium` / `open_low`; (3) else `null` ("not recorded").
  The raised `counts` are never used. Rule 1 also writes `validation.open_high` / `open_medium` /
  `open_low`. `validation.status_known` = `open_counts` is not null. `validation.open_high` is
  still absent when unknown, so the `open_high_observation` trigger and `summary.open_high` keep
  their shape. `validation.summary.open_high` = `null` when unknown, and `verdict_strip` then says
  "open High not recorded". `oldest_open_days` and `top_findings` use `status_class`.
- **Raised findings (E2).** `validation.raised_counts` = `{High, Medium, Low[, Other]}` or `null`,
  keys case-normalised. Source: `counts`, else the observations, else the severity prefix of a
  tool's `findings[]` strings (unparsed prefixes count as `Other`).
- **Rating class (E3).** `summary.rating_class` is one of n/a, NOT FIT, NOT RELIABLE, NOT VALIDATED,
  LIMITED, FIT or UNRECOGNISED. The head is the text before the first " — ", " – " or "(".
  Evaluation order:
  1. `validation.status` "n/a" or no rating → n/a.
  2. Head starts NOT FIT → NOT FIT.
  3. Head contains NOT RELIABLE or UNRELIABLE → NOT RELIABLE.
  4. Head contains NOT VALIDATED → NOT VALIDATED.
  5. LIMITED or WITH CONDITIONS anywhere in the rating → LIMITED.
  6. Head starts FIT, or contains RELIABLE → FIT.
  7. Anything else → UNRECOGNISED.

  Unlike `rating_short`, NOT FIT is its own class. `rating_short` is unchanged for back-compat.
- **Last validation (E4).** `cadence.last_validation` = the later of the card's
  `cadence.last_validation` and `validation.date` (ISO dates only). `cadence.last_validation_source`
  says which one set it: `validation.date`, `cadence` or `both`. `cadence.last_validation_card`
  keeps the card's own date, so a reader can still show both. `next_validation`,
  `overdue_validation` and the `validation_overdue` trigger run from the reconciled date.
- **Measured 2026-09-25.** The feed grows 2.75 → 2.78 MB (+29 KB, mostly the 48 restored findings).
  Rating classes: FIT 1, LIMITED 12, NOT FIT 1, NOT RELIABLE 5, NOT VALIDATED 4, n/a 10. Status is
  recorded on 3 of 33 (M-001, M-021, M-022), 14 High findings open. Eight next-validation dates move
  (M-004, M-005, M-006, M-011, M-012, M-013, M-014, M-016), all now running from their 2026-09-03
  reports. `build_mrm_hub.py --check` output is identical before and after.

## schema v4 (2026-10-07) — the metric standard (`schema_version` stays 3; every key is additive)

Why: the Hub's performance numbers were not comparable (state/METRIC_STANDARD_PROPOSAL.md). Thresholds were
Moonshot-shaped (+50/+100/+150%) on 10–21-session models, the forward window was open-ended instead of the
model's horizon, everything was benchmarked to SPY, and outcome_floor read hit150. Now a card DECLARES its class
and horizon, and the engine measures every pick list at that horizon. Nothing existing changes shape or value:
a card that declares none of it gets `perf_std.state` "not_measurable" ("perf_class not declared").

### Card keys (all optional; absent = not declared; validate_card.py WARNS, never errors, in this wave)
| key | shape | notes |
|---|---|---|
| `perf_class` | ranker \| classifier \| forecaster \| pricing \| descriptive \| tool | governs the declared key vocabulary |
| `horizon_sessions` | int ≥ 1 \| null | validated primary horizon in trading sessions; null = no forward claim |
| `benchmark` | str \| null | the label performance is measured against (live tracking still uses SPY) |
| `target_return` | float \| null | 1.5 = +150% (Moonshot), 0.10 = a +10% touch model |
| `summary.features` | [str ≤ 40 chars] ≤ 5 | key features in plain words |
| `development.period` | {train, test, oos, as_of} | train/test `YYYY-MM→YYYY-MM` (a year alone is accepted), "not stated" (any class), "n/a" (tool only); oos a short label; as_of ISO date |
| `development.performance.standard` | [≤ 5 rows], first = primary | row = {key, value, unit, ci, vs, window, source, measurable, reason}; numbers only from the model's own record; a metric the record lacks is `{measurable: false, reason}` with value null |

Class key vocabularies live in `policy.json` → `metric_standard.classes` (one source for the validator and the
engine): ranker rank_ic, excess_h, hit_h, precision_k, n_obs · classifier auc, precision_k, brier, base_rate,
n_obs · forecaster loss_ratio, dm_p, bias, n_obs · pricing repl_err_median, repl_err_p90, roundtrip_err, n_obs ·
descriptive coverage_pct, cells_tested, cells_surviving, edge_pp, n_obs · tool (none). Units: "", %, pp, bp, x,
vol pts, days.

### Entry level (new keys on every model and tool)
- **`perf_std`** = `{class, h, benchmark, target_return, declared, live, state, reason}`.
  `declared` = the card's rows with exactly the row keys: keys outside the class vocabulary and repeats are dropped
  (validate_card warns), at most 5, a row that is not measurable carries value null, `measurable` defaults to
  "a value is given". `state`, in order: perf_class missing/unknown → `not_measurable`; tool → `n/a`; no pick list
  (no outputs and no history) → `n/a`; horizon missing / null / not an int → `not_measurable` (reason says which);
  else `measured` when a vintage has matured, `early` when none has (reason names the first ≈ date), or
  `not_measurable` when the matured vintages' picks are not in the price panel.
- **`perf_std.live`** (null unless measured/early) = `{h, vintages_total, vintages_matured, excess_h_mean,
  excess_h_se, beat_h, hit_h, target_hit_h, ic_h, n_picks, now, vs, basis, declared_basis, vintages_unpriced,
  next_matures, ic_n}`. Rules: a vintage is matured when the price panel holds the close at session h (h sessions
  after the snapshot session); ret_h = the name's close at session h (its last close at or before it) / entry − 1,
  entry as in per-pick tracking; SPY over the same two dates; excess in percentage points. `excess_h_mean` / `_se`
  = mean and naive s.e. of the per-vintage excess over matured vintages (vintages closer together than h sessions
  overlap, so the s.e. understates); `beat_h` = share of matured vintages with excess > 0; `hit_h` = share of
  picks, pooled, with ret_h above SPY's; `target_hit_h` = share whose best close within h reached target_return
  (a close exactly at the target counts; null without a target); `ic_h` = mean Spearman(score, ret_h) over
  matured vintages with ≥ 50 scored picks (`ic_n` of them); `now` = {mean_excess, n, beat}, today's open-ended
  read, the same arithmetic as build_mrm_hub.fwd(); `basis` is always "close→close" (the panel holds closes);
  `declared_basis` = the basis a declared row's window names ("close→open" on M-023), so a caption can say the
  live read is a different quantity; `vs` = "SPY".
- **`outputs_history[].forward_h`** beside `forward` = `{h, matured, n, mean_ret, median_ret, spy_ret, excess (pp),
  hit, target_hit, ic, matures}`; `forward_basket_h` beside `forward_basket` (same shape, core basket; null without
  one). Both null when the card declares no horizon. `matures` = the date of session h on the pick's market calendar
  (the latest market's when a list spans several), estimated on the NYSE holiday calendar (US names) or weekdays
  (other markets) while the vintage is young. The open-ended `forward` blocks are untouched.
- **`scorecard`** = the Scorecard page's compact row: `{id, cls, class, method, features[≤5], inputs[≤4 data_sources
  names], period{train,test,oos}, horizon_sessions, horizon_text, universe, tier, rating (summary.rating_class),
  rating_full, stage, freq (scoring bucket, = build_mrm_cards.freq_bucket), primary, secondary[≤2], live, state,
  headline, monitoring{psi_max, alerts_n, sev}, as_of (development.period.as_of, else validation.date, else
  created), publishes_list}`. primary / secondary = declared[0] / [1:3] without `source`; with nothing declared,
  primary = {key: null, measurable: false, reason: "perf_class not declared" | "tool: no metric" | "no metric
  declared"}. `headline` = "declared" (primary has a number) | "live" (state measured/early) | "none".
- **`outputs.as_of_ts`** (only when present): an exporter stamp with a time ("2026-10-06T20:35:05+00:00", M-023) is
  kept here and `outputs.as_of` / the vintage date is its own date part. Before this, pd.Timestamp of it raised
  TypeError against the tz-naive price panel and stopped the 2026-10-07 close run's engine step.

### Triggers (policy.json 1.2)
`outcome_floor` (`triggers[].measure`): once the card declares horizon_sessions, every persisted vintage is a
cohort; when its `forward_basket_h` (else `forward_h`) has matured, its hit rate is target_hit_h (target declared)
or hit_h, against the panel's `outcome.hit_rate_floor`, 3 consecutive matured cohorts as before. The engine
rewrites `monitoring_v2.outcome.matured_cohorts` / `n_vintages` / `next_measurable` and adds `outcome.measure`.
A card without horizon_sessions keeps the legacy reading (hit150, point to latest close).

### Builders (cockpit)
- `mrm_hub.json` entries gain **`fwd_h`** = {n, mean_excess, beat, h} beside `fwd`, read from the matured
  forward_h rows with the same outputs gate as fwd (null when nothing has matured). self_checks WARN when fwd_h
  or fwd do not tie to the engine's perf_std.live / live.now.
- `mrm_cards.json` entries gain **`std`** (= perf_std, exactly STD_KEYS) and **`score`** (= scorecard, exactly
  SCORE_KEYS, rows trimmed to ROW_KEYS); a feed without them gives the not-measurable shape. Self-check 6: score
  primary/secondary = std.declared[0]/[1:3] and score.state/live = std's. Self-check 7: std.live ties to the hub's
  fwd_h (n, mean excess, h) and live.now = fwd. Size target 300 → 380 KB (std + score add ~66 KB raw, ~12 KB gzip).

### Commands (v4)
    python3 pipeline/engine_models.py --out /tmp/feed.json                     # scratch feed (the history is not written)
    python3 pipeline/engine_models.py --overlay OV.json --out /tmp/feed.json   # dry-run card edits, {id: {card keys}}
    python3 pipeline/validate_card.py <MODEL_CARD.json>                        # v4 findings are warnings

Measured 2026-10-07 (scratch, all 34 cards declaring the standard): engine 7.7 s (baseline 7.8 s). Live read
measured for M-007, M-008, M-011, M-021; early for M-001, M-005, M-022, M-023; n/a for the other 15 models
(no pick list) and the 11 tools. Against the pre-v4 engine on the same inputs, the only differences outside the
new keys are policy version/effective/changelog and M-001's outcome cohorts (now its engine vintages at 252
sessions; first ≈ 2027-09-02, was the panel's 2027-09-01).

### schema v4.2 (2026-10-08) — metric standard v2: six keys, two derived rows (additive; `metric_standard.version` 2)
(Numbered v4.2 because v4.1, the every-market section below, landed first.)
- **Vocabulary** (`policy.json` → `metric_standard`): classifier += `gini`, `ks`, `bss`, `recall_k`, `f1_k` (after brier,
  before base_rate); ranker += `icir` (after rank_ic). Labels Gini · KS · Brier skill · Recall@k · F1@k · ICIR; bss, ks,
  recall_k and f1_k are in "%", gini and icir unitless. ICIR = mean IC / s.d. of IC across formation dates (M-022 v2:
  0.0244 / 0.1371 = 0.18). `max_rows` 5 → 6 (M-022 declares rank_ic, icir, excess_h, hit_h, precision_k, n_obs).
- **Derived rows** (`engine_models.derived_rows`, classifiers only): appended to `perf_std.declared` AFTER the card's own
  rows, not counted against max_rows, skipped when the card declares the key itself; exactly the row keys, measurable
  true, `vs` 0 (a coin flip / the base-rate forecast), `window` = the source row's, `source` starts "derived:".
  - `gini` = round(2·AUC − 1, 4) from a measurable auc row; `ci` = [2·lo − 1, 2·hi − 1] when the auc row has one.
  - `bss` = round(100·(1 − Brier / b0), 1) %, ci null; b0 = the brier row's numeric `vs`, else p·(1 − p) from a
    measurable base_rate row (a "%" value / 100). The source text names b0 (4 dp) and where it came from.
- `scorecard.primary` stays declared[0] and `secondary` declared[1:3], so a derived row reaches the secondary tiles only
  when the card declares fewer than three rows; build_mrm_cards self-check 6 is unchanged.

### schema v4.3 (2026-10-08) — metric standard v3: lift, decile spread, overlap-corrected s.e., list turnover (additive; `metric_standard.version` 3)
- **Vocabulary** (policy 1.4): classifier += `lift_k` (after precision_k); ranker += `spread_h` (after excess_h) and
  `lift_k` (after precision_k). Labels Lift@k (unit "×", added to `units`) · Decile spread (unit "pp"). `max_rows` 6 → 7
  (M-022 declares rank_ic, icir, excess_h, spread_h, hit_h, precision_k, n_obs).
- **`spread_h`** = mean forward return of the top score decile minus the bottom decile at the card's horizon, in pp; any
  benchmark cancels in the difference, so `vs` is 0. M-022: deciles of its y21 label (21-session return from the next
  open, demeaned within market and date, %) pooled over 486 US formation dates 2016–25: 0.654 − (−0.348) = 1.00 pp.
- **Derived `lift_k`** (`derived_rows`, any class whose vocabulary has precision_k and lift_k): round(p / b, 1) "×" from a
  measurable precision_k row (p in %); b = the row's numeric `vs`, else the first "base N%" / "base rate: N %" in a text
  `vs`; no row when neither, or b ≤ 0, or the card declares lift_k. ci null, `vs` 1 (= no better than random), window =
  the precision row's, source "derived: precision@k ÷ base rate (base b% from the precision row)"; appended after
  gini/bss. M-001 17.94 / 2.43 = 7.4×, M-012 87.6 / 62.2 = 1.4×, M-020 29.23 / 13.46 = 2.2×.
- **`perf_std.live` s.e.** `excess_h_se` = Newey–West (Bartlett) s.e. of the mean of the matured vintages' excess in date
  order: γ_j = (1/n) Σ_{t>j} (x_t − m)(x_{t−j} − m), lrv = γ_0 + 2 Σ_{j≤L} (1 − j/(L+1)) γ_j, se = √(lrv / n), with
  L = max(0, ⌈h / step⌉ − 1) and step = the modal gap between consecutive matured vintages in sessions (calendar days ×
  5/7, rounded, min 1: weekends only, holidays ignored). It is the naive sd/√n when L = 0 (lists do not overlap),
  n < L + 3, lrv ≤ 0, or the corrected figure is below the naive one (overlap can only widen the error on average, so
  a smaller Newey–West figure is small-sample noise). New keys: `excess_h_se_naive` (always), `se_method`
  "newey-west" | "naive" (null when there is no s.e.), `se_lag` (L when newey-west, else null), `se_note` (plain
  English). Both understate the true error at small n (simulated at n = 14, L = 9: naive ≈ 0.23×, Newey–West ≈ 0.32×
  the true s.d. of the mean), so a live mean stays descriptive until n is several times L.
- **List turnover** (`perf_std.live`, rankers and classifiers) is a NEUTRAL metric: neither a high nor a low value is
  better. Vintages with picks in date order; modal gap in calendar days (ties → smallest); a consecutive pair counts when
  its gap is within 0.5–1.5× the modal gap and both lists hold ≥ 5 symbols (all picks, basket ignored): 1 − |prev ∩ cur|
  / |cur|. `turnover` = median × 100, whole %, null below 3 pairs; `turnover_n` pairs used; `turnover_step` the modal gap
  in sessions (same 5/7 rule); `turnover_reason` null | "lists under 5 names" | "fewer than 3 comparable pairs" |
  "one vintage" | "no vintage" | "not computed for a <class>".
  `turnover_k` = 20 when the lists exceed 100 names (a whole-universe score): each list's top 20 by rank (list order
  when ranks are absent) is what gets compared; null otherwise.
- Ties: build_mrm_hub `fwd_h` and build_mrm_cards self-check 7 compare vintages_matured and excess_h_mean, never the
  s.e.; self-checks 7/7 on the 2026-10-08 scratch feed.

## schema v4.1 (2026-10-07) — every market priced (`schema_version` stays 3; additive)

Why: `prices()` kept `universe.csv` region US, so a non-US pick carried no `entry_close` and dropped out of every forward
number. M-001 v5 scores all 22 Cockpit markets (369 of its 556 persisted picks are non-US; its 2026-10-06 core basket
had no US name, so `forward_basket` was null), M-022 has India/Korea shadow lists and M-011's NSE names were blank.

- **Price panel.** Every `universe.csv` symbol's closes (16.6k names), one column per symbol, from
  `PANEL_LOOKBACK_DAYS` (400) calendar days before the earliest persisted vintage (nothing reads a close before a
  snapshot's pad session; the floor keeps the panel near 60 MB). Each market is tracked on its own **session
  calendar** = the panel dates on which any of its names closed, so a US holiday on which Asia trades is not a US
  session and session h for a Tokyo pick is Tokyo's h-th session. The US calendar is exactly the old panel's index,
  so US-only vintages read identically (verified 2026-10-07: every M-005/007/008/021/022/023 forward block and tracking
  row byte-identical apart from the new keys). Engine 7.7 s → 4.2 s, peak RSS 2.8 GB → 1.3 GB.
- **A pick's market** = its persisted `market` (new picks carry it when the outputs table has a `market` column, as
  M-001 v5 does), else its symbol's `universe.csv` region. A market the panel has not seen since the snapshot (China
  over Golden Week) leaves its picks unpriced (no `forward` contribution, no tracking row) until it reopens; the
  snapshot session is then the market's last session at or before the vintage date, the close the model actually saw.
- **`entry_close`** at persistence = the close at the pick's market's last session at or before `outputs.as_of`.
  Picks persisted before v4.1 without one take their first close at or after that session (the same value when the
  name traded that day); stored pick records are never edited.
- **`forward` / `forward_basket`** (same keys as before, plus one): each pick from its market's snapshot session to
  that market's latest session; `spy_ret` = SPY from its last close at or before the vintage date to its last close at
  or before the latest of those sessions (SPY stays the stated benchmark for every pick); `ew_universe_ret` = each
  pick's own market's equal-weight universe return (names with a close on both dates), pick-weighted across markets;
  **`markets`** = `{market: {n, ew_universe_ret}}`, the per-market pieces (`"unknown"` for a symbol without a region).
  `days` = latest session − earliest snapshot session across the list's markets.
- **`forward_h` / `forward_basket_h`**: ret_h / target_hit per pick on its own market's sessions; `spy_ret` = the mean
  of SPY's return over each pick's two dates (one value for a one-market list), `hit` = each pick against SPY over its
  own two dates; a list has `matured` when every market in it has, `matures` = the latest market's date.
- **Tracking rows** gain `market`; dates (`entry_date`, `last_date`, `hi_since_date`, `lo_since_date`, `days_since`)
  are the slot's own market's.
- UI: "Results by vintage" explains EW univ as the picks' own-market universe; the Picks cell's hover lists the
  priced count per market and the EW cell's hover the per-market pieces when a list spans several.

## schema v4.4 (2026-10-26) — structural materiality discount (policy.json 1.5, owner decision D-001; additive, `schema_version` stays 3)

Why: §1 of the tiering policy rated a deterministic engine High on "feeds other models" / "≥25% of capital" exactly like an
ML model, although it has no estimation error, overfit or drift for PSI, an outcome loop or a challenger to catch.
policy.json `materiality_discount` (id `structural_no_fit`) now drops **High → Medium** (never to Low) when the entry is a
structural model or a tool with `review_as_model = true`, AND the card declares the two fields below.

### Card keys (optional; absent = not declared = no discount)
| Key | Meaning |
|---|---|
| `classification.fitted_parameters` | `"none"` \| `"fitted"`. A fitted parameter is estimated from data by fitting/optimisation (coefficients, weights, a calibration map, a backtest-tuned threshold) and re-estimated on a retrain. |
| `classification.frozen_choices` | list of strings: discrete design choices compared on data once and frozen (a base period, a horizon); why `tests.fitted_to_data` may stay true beside `fitted_parameters = "none"`. A tuned threshold is never a frozen choice. |
| `materiality.base_rating` | the rating §1 returns before any discount (defaults to `rating`). |
| `materiality.human_reviewed` | `true` = every decision it informs is human-reviewed, nothing auto-sized/entered/exited, positions reversible within a month. |
| `materiality.rating` | the EFFECTIVE rating the tier uses; must equal the policy-derived one (warning otherwise, and the derived one wins). |

### Feed (entry level)
`materiality` keeps the card's text and gains `base_rating`, `declared_rating` and `discount` = `{id, label, policy, applied,
from, to, checks{method, fitted_parameters_none, human_reviewed, base_is_high}}` — `null` for a card that declares none of
the keys. `tier` = `tier_matrix[effective rating | complexity]`. One implementation: `validate_card.materiality_discount()`,
used by the engine and the validator (`base_rating` outside the levels = error; the other checks warn).

### Measured 2026-10-26 (scratch run, 40 entries)
Tier changes: **M-002** High → Medium, Tier 1 → 2 (D-001); **T-001** Low × Low (Tier 4) → base High, effective Medium × Low
(Tier 3) once flagged `review_as_model` (D-002). New entry **M-029** (FX Trend chip, split from T-011 by D-006) at Tier 4.
No other entry moves: M-002 was the only High card, and T-001 is the only other card that declares the keys.
