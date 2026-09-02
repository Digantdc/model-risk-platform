# LANE_UI — Models platform top-5, UI side (2026-09-02)

**Landed** (all inside the `MODELS TAB` block of `web/app.js` + the MODELS block of `web/styles.css`):
1. Development Summary — verdict, evidence tiles (value · vs · note), <=2 caveats, build stamp; fits at 1400x900 (bottom 523px of 900).
2. Validation Summary — rating chip, may-use / must-not side by side, top-3 findings (click scrolls to the observation), "N open High · oldest Nd"; `verdict_strip` on all six sub-views.
3. Card issues — header chip (red on error), click toggles a path/msg list; warn glyph before the inventory ID.
4. Calibration — new sub-view + `#mrm/<id>/calibration` route; inline-SVG reliability diagram (45° ref, n-sized/labelled points, CI whiskers, top_bins in a 2nd colour), ECE / Brier-vs-base / n / base-rate tiles, plateau chip, instruction chip. Pill hidden when the card has no panel.
5. Monitoring v2 — PSI heat strip (features + score × months + "now", 0.10/0.25 banding, legend), triggers table with state chips, per-model alerts, outcome floor + matured cohorts; legacy series kept below. Alerts chip in the model header and the top bar, inventory alerts strip (deep-links to `#mrm/<id>/monitoring`), "Open alerts" tile.

**Cache busters**: `app.js?v=327`, `styles.css?v=148` (bumped from 324/147 — another session had already taken 324).

**Verified** on `127.0.0.1:8799` at 1400x900, **zero console errors** on `#mrm`, `/development`, `/validation`, `/calibration`, `/monitoring`. The feed still has **no `schema_version`** (DATA lane not landed at 18:59), so: real-feed run proves graceful absence (nothing renders, legacy monitoring/validation unchanged), and an injected fixture proves every v2 panel draws. Details: `scratchpad/ui_shots/VERIFICATION.md`.

**Open items**: (a) re-verify against the real feed once the DATA lane writes `schema_version: 2`; (b) PNG shots not saved — no Chrome/CDP/playwright on this machine, screenshots are in the session transcript only; (c) `.deploy-hold` untouched, nothing deployed; (d) app.js backups: `scratchpad/ui_snapshot/app.js` (18:39) and `app.js.pre_ui2` (18:47, immediate pre-edit state).
