# model-risk-platform

Model Risk Management platform for the Trading Cockpit (markets.digantdc.com) — a model
inventory, tiering policy, development/validation summaries, and an IBD-style outputs log with
forward-performance tracking, designed to scale to ~100 trading models (equities, options,
macro). SR 26-2-aligned tiering (materiality × complexity → Tier 1-4 → cadence).

## How it fits together

```
model repo (e.g. moonshot-odds-model)      this repo                         sp500-dashboard
  MODEL_CARD.json  ─────────────┐          pipeline/models_registry.json      pipeline/engine_models.py (shim)
  results/*.json, validation/*  ├────────▶ pipeline/engine_models.py ───────▶ web/data/mrm_models.json
  scores_today_*.csv            ┘          docs/MODEL_TIERING_POLICY.md       web/app.js  "MODELS TAB" block
                                           ui/mrm_tab.{js,css} (versioned copy)   data/model_outputs.json (vintages)
```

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
  (2-4 models), Policy. Deep links: `#mrm`, `#mrm/M-001/outputs`, `#mrm/compare`, `#mrm/policy`.

## Registering a new model

1. Add `MODEL_CARD.json` to the model's repo (copy the Moonshot card as a template).
2. Append `{id, path, github, card}` to `pipeline/models_registry.json` (IDs `M-###`, never reused).
3. Run `python3 pipeline/engine_models.py` (or wait for the nightly `run_all.sh`).

## Policy

`docs/MODEL_TIERING_POLICY.md` — materiality/complexity criteria, tier matrix, cadence by tier,
triggers, lifecycle states, ID/version conventions, report ratings.
`docs/MRM_GUIDANCE.md` — SR 26-2 and industry MRM-platform research the policy draws on.

## Registered models

| ID | Model | Tier | Repo |
|---|---|---|---|
| M-001 | Moonshot Odds Model (P(+150%/12m), US equities) | 2 | https://github.com/Digantdc/moonshot-odds-model |
