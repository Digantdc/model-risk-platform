// ===== MODELS TAB (MRM platform) =====
/* MODEL RISK MANAGEMENT VIEW (2026-09-02). Renders ONLY from the feed described in
   pipeline/MODELS_SCHEMA.md: an inventory of every quantitative model on the platform,
   a page per model (Outputs / Development / Validation / Versions / Monitoring), a
   side-by-side Compare view and the tiering Policy.

   BLEED GUARD (2026-09-02). The scanner streams a big tab's leftover rows into the
   FIRST <tbody> under #table-wrap on scroll (appendPendingChunk). Arriving here from
   Companies with that queue still pending, a scroll of the Models page appended
   BSX/ZTS/… rows under the tier matrix — the first table in this DOM. mrmHtml() drops
   the queue on every paint; Companies rebuilds its own on its next render.

   FILE. The contract names web/data/models.json, but that path was ALREADY the Model
   Lab feed (TABS.models above: { as_of, method, rows }). The loader therefore accepts
   models.json only when it carries a `models` array and otherwise looks for
   mrm_models.json, so neither tab can be fed the other's file by mistake.

   ROUTING. The dashboard router only knows bare tab hashes, so this block keeps its
   own state under the tab: #mrm, #mrm/inventory, #mrm/compare, #mrm/policy and
   #mrm/<model id>/<subview>. A deep link is parsed BEFORE boot (this block sits ahead
   of the boot switchTab), scrubbed to "#mrm" so the router lands here, and written
   back in full once the view has painted. The nav button always returns to the
   inventory (capture-phase listener, so it runs before switchTab's own render).

   Everything is delegated on #table-wrap and gated on state.tab === 'mrm', so the
   handlers cost the other tabs nothing.

   VIRTUAL WATCHLISTS (2026-09-02). A model's picks become watchlists in the dashboard's
   own picker — "M-001 · picks 2026-09-01" (every recommendation) and "M-001 · core
   basket" (the basket rows) — so every tab that filters by watchlist (Companies,
   Moving Averages, Swing, Highs & Lows, Patterns, Volume Climax, Options…) can be cut to
   the model's names with no code of its own, and the Outputs view can hand the picks to
   Companies on any face. They live only in WL.lists in memory, rebuilt from this feed;
   watchlists.json is never written. The feed is therefore fetched at boot, not on the
   first visit here. Three one-line hooks outside this block, each marked `MRM hook`:
   the watchlists.json loader waits for this feed before its first paint (so a stored
   selection of one of these lists survives wlValidVal), TABS.rotation has its picker
   switched on, and defaultFilters gives Companies an empty default watchlist (the whole
   tape is that tab's identity). */

const MRM_FILES = ['models.json', 'mrm_models.json'];   // contract path first; alt path only if it lacks `models`
/* Outputs is the landing sub-view (2026-09-02): what a model PRODUCES and how those
   picks are doing is the actionable half of the page; the paperwork follows. */
const MRM_SUBS = [['outputs', 'Outputs'], ['development', 'Development'], ['validation', 'Validation'],
                  ['versions', 'Versions'], ['monitoring', 'Monitoring']];
const MRM_DEFAULT_SUB = 'outputs';
/* Avg-$-value floor rungs — the SAME as the toolbar's #f-val select, so the liquidity
   gate reads identically here and on the scanners. */
const MRM_VAL_OPTS = [[0, 'Avg $ value: any'], [2e6, '≥ $2M/day'], [5e6, '≥ $5M/day'], [1e7, '≥ $10M/day'],
                      [5e7, '≥ $50M/day'], [1e8, '≥ $100M/day'], [2e8, '≥ $200M/day'], [5e8, '≥ $500M/day'],
                      [1e9, '≥ $1B/day'], [2e9, '≥ $2B/day'], [5e9, '≥ $5B/day'], [1e10, '≥ $10B/day']];
const MRM_MODEL_FLOOR_M = 10;      // the model's own liquidity screen, $M/day (engine: liq_ok)
/* IBD-style tracking table: key, label, numeric, tooltip */
const MRM_TRK_COLS = [
  ['symbol', 'Symbol', false, 'The pick — ＋ shortlists it (or click the row), click the symbol to open it in Companies, ↗ for TradingView'],
  ['rank', '#', true, 'The pick\'s rank on its snapshot date — the model\'s own order'],
  ['vintage', 'Vintage', false, 'Snapshot date the pick was published on; the chip is the model version that produced it'],
  ['entry_close', 'Entry', true, 'Close on the snapshot date — the anchor every figure on the row is measured from (date on hover)'],
  ['close', 'Now', true, 'Latest close (date on hover)'],
  ['ret_now', 'Ret', true, 'Return from the entry close to the latest close — the stock\'s own move, never sign-flipped'],
  ['mfe_pct', 'MFE', true, 'Maximum FAVOURABLE excursion: the best the pick ever got from entry, whatever it reads now (date on hover)'],
  ['mae_pct', 'MAE', true, 'Maximum ADVERSE excursion: the worst the pick ever got from entry — the heat you had to sit through (date on hover)'],
  ['alpha_now', 'vs SPY', true, 'Return minus SPY over the identical window (SPY\'s own move on hover)'],
  ['days_since', 'Days', true, 'Calendar days since entry (trading sessions on hover)'],
  ['state_now', 'State', false, 'Where the pick sits now, bucketed by return from entry'],
  ['verdict', 'Verdict', false, 'MOONSHOT = touched +150% at some point (the model\'s target); hit +100 / +50 = touched that level; working = above entry; underwater = below entry. Hover for the path.'],
  ['thesis', 'Why', false, 'The model\'s reasoning at the snapshot date — frozen, so what changes is the row beside it'],
];
const MRM_DEV_SECTIONS = [['purpose', 'Purpose'], ['use', 'Use'], ['business_need', 'Business need'],
                          ['data_inputs', 'Data inputs'], ['methodology', 'Methodology'], ['how_built', 'How it was built'],
                          ['assumptions', 'Assumptions'], ['limitations', 'Limitations'], ['testing', 'Testing']];
const MRM_VAL_SECTIONS = [['conceptual_soundness', 'Conceptual soundness'], ['data_quality', 'Data quality'],
                          ['implementation', 'Implementation'], ['replication', 'Replication'], ['backtesting', 'Backtesting'],
                          ['benchmarking', 'Benchmarking'], ['sensitivity', 'Sensitivity'], ['monitoring', 'Monitoring'],
                          ['governance', 'Governance']];
const MRM_LINKS = [['github', 'GitHub'], ['dev_report', 'Dev report'], ['validation_report', 'Validation report'],
                   ['workbook', 'Workbook'], ['artifact', 'Artifact'], ['spec', 'SPEC'], ['state', 'Project state']];
const MRM_STATUS_CLS = { development: 'chip-blue', validated: 'chip-green', production: 'chip-green',
                         monitoring: 'chip-amber', retired: 'chip-grey' };
/* INVENTORY COLUMNS (redesigned 2026-09-02). One row per model has to answer, at a
   glance: where does it operate, what question does it answer, how, on what, what does
   it emit, what does it like right now, and how well does it score — with the paperwork
   (cadence dates, observation counts) one click away rather than in the way. Hence three
   COLUMN SETS over one row object: Overview (the model), Governance (the file), All.

   Each column renders its own cell, so a set is just a list of keys. `sort: false` marks
   the two chip-list columns (top picks, performance): there is no scalar to order by.
   The narrative cells clamp to two lines and carry the full text on hover — the feed's
   own limits (MODELS_SCHEMA.md "summary (v2)") keep them short at the source. */
const MRM_REGION_META = {                     // code → [flag, short label]
  US: ['🇺🇸', 'US'], India: ['🇮🇳', 'IN'], Singapore: ['🇸🇬', 'SG'],
  Europe: ['🇪🇺', 'EU'], UK: ['🇬🇧', 'UK'], Global: ['🌐', 'Global'],
};
const MRM_COL_SETS = [['overview', 'Overview'], ['governance', 'Governance'], ['all', 'All']];
const MRM_COL_SET_TIPS = {
  overview: 'What each model is: region, the question it answers, method, inputs, output, what it likes now, how it scores',
  governance: 'The file on each model: status, tier, retrain and re-validation dates, open observations, repo',
  all: 'Every column — overview and governance, plus category, asset class and what consumes the model',
};
const MRM_INV_DEFS = {
  _cmp: { label: '', tip: 'Tick two to four models and press Compare',
          cell: r => `<td class="mrm-cmp-td"><input type="checkbox" data-mrm-cmp="${esc(r.id)}"${r._cmp >= 0 ? ' checked' : ''} title="Compare"></td>` },
  id: { label: 'ID', tip: 'Model identifier from the registry',
        cell: r => `<td><b class="mrm-id">${esc(r.id)}</b></td>` },
  name: { label: 'Model', tip: 'Model name — owner and current version beneath',
          cell: r => `<td class="mrm-name"><span class="mrm-nm">${esc(r.name)}</span>` +
            `<span class="hc-name mrm-sub">${esc([r.m.owner || '', r.version || ''].filter(Boolean).join(' · ') || '—')}</span></td>` },
  _region: { label: 'Region', tip: 'Where the model operates (scope on hover)',
             cell: r => `<td class="mrm-c-region">${mrmRegionChips(r._region, r._scope)}</td>` },
  _problem: { label: 'Problem', tip: 'The question the model answers — its thesis (full text on hover)',
              cell: r => `<td class="mrm-c-problem">${mrmClamp(r._problem)}</td>` },
  _method: { label: 'Method', tip: 'How it answers it (full text on hover)',
             cell: r => `<td class="mrm-c-method">${mrmClamp(r._method)}</td>` },
  _inputs: { label: 'Inputs', tip: 'What it reads (full text on hover)',
             cell: r => `<td class="mrm-c-inputs">${mrmClamp(r._inputs)}</td>` },
  _output: { label: 'Output', tip: 'What it emits, and over what horizon',
             cell: r => `<td class="mrm-c-output">${mrmOutputCell(r)}</td>` },
  _picks: { label: 'Top picks', tip: 'The model\'s highest-ranked current recommendations — click one to open it in Companies, hover for its thesis', sort: false,
            cell: r => `<td class="mrm-c-picks">${mrmPickChips(r._picks, r._picksAsOf)}</td>` },
  _perf: { label: 'Performance', tip: 'Headline metrics from the development record (all of them on hover)', sort: false,
           cell: r => `<td class="mrm-c-perf">${mrmPerfChips(r._perf)}</td>` },
  category: { label: 'Category', tip: 'Model family', cell: r => `<td class="mrm-cat">${esc(r.category || '—')}</td>` },
  asset_class: { label: 'Asset class', tip: 'What the model scores', cell: r => `<td>${esc(r.asset_class || '—')}</td>` },
  _used: { label: 'Used for', tip: 'The sleeves and views that consume this model',
           cell: r => `<td class="mrm-c-used">${(r._used || []).length ? r._used.map(u => `<span class="chip chip-grey">${esc(u)}</span>`).join(' ') : '<span class="muted">—</span>'}</td>` },
  status: { label: 'Status', tip: 'Lifecycle state: development → validated → production → monitoring → retired',
            cell: r => `<td>${mrmStatusChip(r.status)}</td>` },
  version: { label: 'Ver', tip: 'Current version', cell: r => `<td>${esc(r.version || '—')}</td>` },
  tier: { label: 'Tier', tip: 'Materiality × complexity tier (1 = highest risk) — see Policy', num: true,
          cell: r => `<td class="num">${mrmTierBadge(r.tier === 99 ? null : r.tier)}</td>` },
  _headline: { label: 'Headline', tip: 'The first headline metric in the development report',
               cell: r => `<td class="mrm-head">${r._headline ? esc(r._headline) : '<span class="muted">—</span>'}</td>` },
  _lr: { label: 'Last retrain', tip: 'Date of the last retrain', cell: r => `<td>${mrmDateCell(r._lr)}</td>` },
  _nr: { label: 'Next retrain', tip: 'Retrain due date from the tier cadence — red when past', cell: r => `<td>${mrmDateCell(r._nr, r._ro)}</td>` },
  _lv: { label: 'Last validation', tip: 'Date of the last independent validation', cell: r => `<td>${mrmDateCell(r._lv)}</td>` },
  _nv: { label: 'Next validation', tip: 'Re-validation due date from the tier cadence — red when past', cell: r => `<td>${mrmDateCell(r._nv, r._vo)}</td>` },
  _rating: { label: 'Rating', tip: 'Validation rating (hover for the full wording)', cell: r => `<td>${mrmRatingChip(r._rating)}</td>` },
  _high: { label: 'High', tip: 'Open High-severity observations', num: true,
           cell: r => `<td class="num">${isNil(r._high) ? '<span class="muted">—</span>' : `<span class="${r._high ? 'bear' : ''}">${r._high}</span>`}</td>` },
  _med: { label: 'Med', tip: 'Open Medium-severity observations', num: true,
          cell: r => `<td class="num">${isNil(r._med) ? '<span class="muted">—</span>' : r._med}</td>` },
  _gh: { label: 'Repo', tip: 'Source repository',
         cell: r => `<td>${r._gh ? `<a class="mrm-gh" href="${esc(r._gh)}" target="_blank" rel="noopener" title="${esc(r._gh)}">GitHub ↗</a>` : '<span class="muted">—</span>'}</td>` },
};
const MRM_COL_KEYS = {
  overview: ['_cmp', 'id', 'name', '_region', '_problem', '_method', '_inputs', '_output', '_picks', '_perf', 'status', 'tier', '_rating'],
  governance: ['_cmp', 'id', 'name', 'status', 'version', 'tier', '_lr', '_nr', '_lv', '_nv', '_rating', '_high', '_med', '_gh'],
  all: ['_cmp', 'id', 'name', '_region', '_problem', '_method', '_inputs', '_output', '_picks', '_perf',
        'category', 'asset_class', '_used', 'status', 'version', 'tier', '_headline',
        '_lr', '_nr', '_lv', '_nv', '_rating', '_high', '_med', '_gh'],
};
function mrmColKeys() { return MRM_COL_KEYS[MRM.cols] || MRM_COL_KEYS.overview; }

/* persisted view toggles (2026-09-02): the inventory summary (tiles + tier matrix) and
   the model page header block each fold away to a line, and stay folded across reloads */
const MRM_UI_KEYS = { invSum: 'dash-mrm-invsum', mhead: 'dash-mrm-mhead' };
function mrmUiLoad() {
  const ui = {};
  for (const k in MRM_UI_KEYS) {
    let v = null;
    try { v = localStorage.getItem(MRM_UI_KEYS[k]); } catch (e) { /* private mode */ }
    ui[k] = v !== '0';                    // default expanded
  }
  return ui;
}
function mrmUiSet(k, open) {
  if (!(k in MRM_UI_KEYS)) return;
  MRM.ui[k] = !!open;
  try { localStorage.setItem(MRM_UI_KEYS[k], open ? '1' : '0'); } catch (e) { /* ignore */ }
}
function mrmSumToggleHtml(key) {
  const open = MRM.ui[key];
  return `<button type="button" class="mrm-btn mrm-btn-ghost mrm-btn-sm mrm-sumtog" data-mrm-toggle="${key}" ` +
    `title="${open ? 'Fold the summary away — remembered across reloads' : 'Show the summary again'}">${open ? 'Hide summary ▾' : 'Show summary ▸'}</button>`;
}

const MRM = {
  env: undefined,            // feed | 'error' | undefined (not fetched yet)
  loading: null,
  view: 'inventory',         // inventory | model | compare | policy
  modelId: null, sub: MRM_DEFAULT_SUB,
  compare: [],               // model ids ticked in the inventory, in tick order (max 4)
  q: '', fCat: '', fStatus: '', fTier: '', fRegion: '', fUsed: '',
  cols: 'overview',          // inventory column set: overview | governance | all (also in the hash)
  sort: { key: 'id', dir: 'asc' },
  sev: '',                   // observations severity filter
  out: mrmOutDefaults(),     // outputs view: toolbar filters, ranking basis, face, vintage, sorts
  ui: mrmUiLoad(),           // collapse state of the two summaries (persisted)
  _wlKeys: [],               // virtual watchlist names this block put into WL.lists
  _noted: false,             // feed date handed to the freshness reference yet?
};

/* ---------------- loading ---------------- */
function mrmFetch(f) {
  return fetch(DATA_DIR + f, { cache: 'no-store' })
    .then(r => (r.ok ? r.json() : null)).catch(() => null);
}
function mrmLoad() {
  if (MRM.loading) return MRM.loading;
  MRM.loading = mrmFetch(MRM_FILES[0])
    .then(d => ((d && Array.isArray(d.models)) ? d : mrmFetch(MRM_FILES[1])))
    .then(d => {
      if (d && Array.isArray(d.models)) {
        d.rows = Array.isArray(d.rows) ? d.rows : [];   // envelope shape the shell expects
        MRM.env = d;
        try { mrmInjectWatchlists(); } catch (e) { /* the picker must never depend on this */ }
      } else {
        MRM.env = 'error';
      }
      if (state.tab === 'mrm') render();
    });
  return MRM.loading;
}
function mrmBuildEnv() {
  if (MRM.env === undefined) { mrmLoad(); return { rows: [], _mrm: 'loading' }; }
  if (MRM.env === 'error') return { rows: [], _mrm: 'error' };
  /* ages this tab like every other — but only once it is LOOKED AT, as before the feed
     moved to a boot-time fetch: the engine's run date must not re-date every other tab's
     freshness read on a page that never opens Models */
  if (!MRM._noted) { MRM._noted = true; noteSession(MRM.env.as_of); }
  return MRM.env;
}

/* ---------------- virtual watchlists (see the block comment) ---------------- */
function mrmWlName(m, kind) {
  const o = (m && m.outputs) || {};
  return kind === 'basket' ? `${m.id} · core basket`
    : `${m.id} · picks${dayOf(o.as_of) ? ' ' + dayOf(o.as_of) : ''}`;
}
function mrmVirtualLists() {
  const out = {};
  for (const m of mrmModels()) {
    const recs = mrmOutRecs(m.outputs || {}) || [];
    const syms = [...new Set(recs.filter(r => r && r.symbol).map(r => String(r.symbol)))];
    if (!syms.length) continue;
    out[mrmWlName(m, 'picks')] = syms;
    const basket = [...new Set(recs.filter(r => r && r.symbol && r.basket === true).map(r => String(r.symbol)))];
    if (basket.length) out[mrmWlName(m, 'basket')] = basket;
  }
  return out;
}
/* idempotent: the lists this block put in last time are removed before the new ones go
   in, so a re-run of either loader can never leave a stale list behind */
function mrmInjectWatchlists() {
  if (!WL || !WL.lists) return;
  for (const k of MRM._wlKeys) delete WL.lists[k];
  const lists = mrmVirtualLists();
  MRM._wlKeys = Object.keys(lists);
  Object.assign(WL.lists, lists);
}
/* called from the watchlists.json loader (MRM hook): settle this feed, inject, then the
   caller paints — so the picker's first paint already knows the model lists */
function mrmWlHook() {
  return mrmLoad().then(() => { try { mrmInjectWatchlists(); } catch (e) { /* never block the picker */ } });
}
function mrmModels() { return (MRM.env && MRM.env !== 'error' && MRM.env.models) || []; }
function mrmModel(id) { return mrmModels().find(m => m.id === id); }
function mrmPolicy() { return (MRM.env && MRM.env !== 'error' && MRM.env.policy) || {}; }

/* ---------------- routing ---------------- */
function mrmParseHash(h) {
  const m = /^#mrm(?:\/([^/]*))?(?:\/([^/]*))?$/.exec(h || '');
  if (!m) return null;
  let a = '', b = '';
  try { a = decodeURIComponent(m[1] || ''); b = decodeURIComponent(m[2] || ''); } catch (e) { /* bad escape */ }
  if (!a || a === 'inventory') return { view: 'inventory', cols: b };
  if (a === 'compare' || a === 'policy') return { view: a };
  return { view: 'model', modelId: a, sub: b || MRM_DEFAULT_SUB };
}
function mrmApplyRoute(r) {
  MRM.view = r.view;
  if (r.view === 'inventory' && r.cols && MRM_COL_SETS.some(c => c[0] === r.cols)) MRM.cols = r.cols;
  if (r.view === 'model') {
    MRM.modelId = r.modelId;
    MRM.sub = MRM_SUBS.some(s => s[0] === r.sub) ? r.sub : MRM_DEFAULT_SUB;
  }
}
function mrmHash() {
  return MRM.view === 'model' ? `#mrm/${encodeURIComponent(MRM.modelId || '')}/${MRM.sub}`
    : MRM.view === 'inventory' ? `#mrm/inventory/${MRM.cols}`
    : `#mrm/${MRM.view}`;
}
function mrmGo(view, modelId, sub) {
  MRM.view = view;
  if (modelId) MRM.modelId = modelId;
  if (sub) MRM.sub = sub;
  if (view === 'model' && !sub && !MRM_SUBS.some(s => s[0] === MRM.sub)) MRM.sub = MRM_DEFAULT_SUB;
  const h = mrmHash();
  if (location.hash === h) render();
  else location.hash = h;                // hashchange → mrm listener → render
}

/* ---------------- small formatters ---------------- */
function mrmLabel(k) {
  return String(k || '').replace(/_/g, ' ').replace(/\b(oot|auc|ks|psi|pr|cv|ew|spy|roc|shap|oof|cagr|dd)\b/gi, s => s.toUpperCase())
    .replace(/^./, c => c.toUpperCase());
}
function mrmStatusChip(s) {
  const k = String(s || '').toLowerCase();
  return `<span class="chip ${MRM_STATUS_CLS[k] || 'chip-grey'}">${esc(s || '—')}</span>`;
}
function mrmTierBadge(t, extra = '') {
  return isNil(t) ? '<span class="muted">—</span>'
    : `<span class="mrm-tier mrm-tier-${esc(t)}${extra}" title="Tier ${esc(t)} — see Policy">T${esc(t)}</span>`;
}
function mrmSevChip(sev) {
  const s = String(sev || '').toLowerCase();
  const cls = s === 'high' ? 'chip-red' : s === 'medium' || s === 'med' ? 'chip-amber' : 'chip-grey';
  return `<span class="chip ${cls}">${esc(sev || '—')}</span>`;
}
function mrmStateChip(st) {
  const s = String(st || '').toLowerCase();
  const cls = /closed|done|resolved|complete/.test(s) ? 'chip-green'
    : /progress|partial/.test(s) ? 'chip-blue'
    : /open|pending|todo/.test(s) ? 'chip-amber' : 'chip-grey';
  return `<span class="chip ${cls}">${esc(st || '—')}</span>`;
}
function mrmRatingCls(r) {
  const s = String(r || '').toUpperCase();
  if (!s) return 'grey';
  if (/NOT (RELIABLE|FIT)|UNRELIABLE|REJECT/.test(s)) return 'red';
  if (/LIMITED|CONDITION|CAVEAT|RESTRICT/.test(s)) return 'amber';
  if (/FIT|RELIABLE|APPROVED|PASS/.test(s)) return 'green';
  return 'grey';
}
function mrmRatingChip(r) {
  if (!r) return '<span class="muted">not validated</span>';
  const short = String(r).split(/\s+[—–-]+\s+|\s*\/\s*/)[0].trim();
  const cls = { green: 'chip-green', amber: 'chip-amber', red: 'chip-red', grey: 'chip-grey' }[mrmRatingCls(r)];
  return `<span class="chip ${cls}" title="${esc(r)}">${esc(short)}</span>`;
}
function mrmDateCell(d, overdue) {
  const day = dayOf(d) || (d ? String(d) : '');
  if (!day) return '<span class="muted">—</span>';
  return overdue ? `<span class="mrm-overdue" title="Past due">${esc(day)} ⚠</span>` : esc(day);
}
function mrmIsPast(d) { const day = dayOf(d); return !!day && day < sgtDayStamp(); }
function mrmCad(m) { return (m && m.cadence) || {}; }
function mrmRetrainOverdue(m) {
  const c = mrmCad(m);
  return c.overdue_retrain === true || (c.overdue === true && !c.next_validation) || mrmIsPast(c.next_retrain);
}
function mrmValOverdue(m) {
  const c = mrmCad(m);
  return c.overdue_validation === true || mrmIsPast(c.next_validation);
}
function mrmObs(m) { return (m && m.validation && Array.isArray(m.validation.observations)) ? m.validation.observations : []; }
function mrmOpenCount(m, sev) {
  const obs = mrmObs(m);
  if (obs.length) return obs.filter(o => String(o.severity || '').toLowerCase() === sev && !/closed|done|resolved/.test(String(o.status || '').toLowerCase())).length;
  const v = m && m.validation;
  if (!v) return null;
  if (sev === 'high' && !isNil(v.open_high)) return v.open_high;
  return (v.counts && !isNil(v.counts[sev === 'high' ? 'High' : sev === 'medium' ? 'Medium' : 'Low'])) ? v.counts[sev === 'high' ? 'High' : sev === 'medium' ? 'Medium' : 'Low'] : null;
}
function mrmHeadline(m) {
  const h = m && m.development && m.development.performance && m.development.performance.headline;
  return (Array.isArray(h) && h.length && Array.isArray(h[0])) ? h[0] : null;
}
function mrmNum(v, d) {
  if (isNil(v)) return '—';
  if (typeof v !== 'number') return String(v);
  if (d !== undefined) return fmtNum(v, d);
  if (Number.isInteger(v)) return fmtInt(v);
  return fmtNum(v, Math.abs(v) < 1 ? 3 : 2);
}
/* forward returns / hit rates arrive as FRACTIONS (engine_models.forward_perf) */
function mrmFracPct(v, signed = true) {
  if (isNil(v)) return '<span class="muted">—</span>';
  const p = v * 100;
  const cls = signed ? (p > 0 ? 'bull' : p < 0 ? 'bear' : '') : '';
  return `<span class="${cls}">${signed ? fmtSignedPct(p) : fmtPct(p)}</span>`;
}
function mrmText(v) {
  if (isNil(v) || v === '') return '<span class="muted">not provided</span>';
  if (Array.isArray(v)) return `<ul class="mrm-ul">${v.map(x => `<li>${mrmText(x)}</li>`).join('')}</ul>`;
  if (typeof v === 'object') {
    return `<dl class="mrm-dl">${Object.entries(v).map(([k, x]) =>
      `<dt>${esc(mrmLabel(k))}</dt><dd>${mrmText(x)}</dd>`).join('')}</dl>`;
  }
  return String(v).split(/\n\s*\n/).map(p => `<p>${esc(p)}</p>`).join('');
}
function mrmBlock(title, body, cls = '') {
  return `<section class="mrm-block${cls ? ' ' + cls : ''}"><div class="mrm-block-h">${esc(title)}</div><div class="mrm-block-b">${body}</div></section>`;
}
function mrmKv(obj) {
  return `<div class="mrm-kv">${Object.entries(obj).map(([k, v]) =>
    `<span class="mrm-kv-i"><span class="mrm-kv-k">${esc(mrmLabel(k))}</span><b>${esc(typeof v === 'number' ? mrmNum(v) : String(v))}</b></span>`).join('')}</div>`;
}
function mrmLinkBtns(links) {
  const out = [];
  const seen = new Set();
  for (const [k, label] of MRM_LINKS) {
    if (links && links[k]) { out.push([label, links[k]]); seen.add(k); }
  }
  for (const [k, v] of Object.entries(links || {})) if (!seen.has(k) && v) out.push([mrmLabel(k), v]);
  return out.map(([label, href]) =>
    `<a class="mrm-lnk" href="${esc(href)}" target="_blank" rel="noopener">${esc(label)} ↗</a>`).join('');
}
function mrmSymCell(sym) {
  if (isNil(sym) || sym === '') return '<span class="muted">—</span>';
  return `<a class="sym mrm-sym" href="#" data-mrm-sym="${esc(sym)}" title="Open ${esc(sym)} in Companies (Fundamentals face)">${esc(dispSym(sym))}</a>` +
    `<a class="mrm-tv" href="${tvUrl(sym)}" target="_blank" rel="noopener" title="Open ${esc(sym)} on TradingView">↗</a>`;
}
/* the Symbol cell of a PICK row (recommendations, faces, tracking): the scanners' own
   ＋/✓ shortlist mark — same store, same shared handler, consequence-free — then the
   symbol, the core-basket badge, and the name beneath unless a Name column exists */
function mrmPickCell(r, o, name) {
  const sym = String(r.symbol || '');
  if (!sym) return '<td class="mrm-symtd"><span class="muted">—</span></td>';
  const on = SHORTLIST.has(sym);
  return `<td class="mrm-symtd">` +
    `<span class="sl-mark${on ? ' on' : ''}" data-sym="${esc(sym)}" title="${on ? 'On the shortlist — click to drop it' : 'Shortlist this pick — the ✓ Shortlist filter on every tab reads the same list'}">${on ? '✓' : '＋'}</span>` +
    mrmSymCell(sym) + mrmBasketChip(r, o) +
    (name ? `<span class="hc-name" title="${esc(name)}">${esc(name)}</span>` : '') + `</td>`;
}
function mrmBasketChip(r, o) {
  if (!r || r.basket !== true) return '';
  const k = mrmBasketK(o || {});
  return ` <span class="chip mrm-chip-teal mrm-basket" title="Core basket — the first ${isNil(k) ? 'K' : fmtInt(k)} names by score on the snapshot date, the basket size the validation tested">basket</span>`;
}
/* ---- inventory summary cells (feed block `summary`, MODELS_SCHEMA.md v2) ---- */
function mrmRegionChips(regions, scope) {
  const rs = Array.isArray(regions) ? regions.filter(Boolean) : (regions ? [regions] : []);
  if (!rs.length) return '<span class="muted">—</span>';
  return rs.map(code => {
    const meta = MRM_REGION_META[code] || ['🏳', String(code)];
    return `<span class="chip chip-grey mrm-rgn" title="${esc(code + (scope ? ' · ' + scope : ''))}">${meta[0]} ${esc(meta[1])}</span>`;
  }).join(' ');
}
/* two-line clamp with the whole string on hover — the feed caps these at 60-110 chars,
   this is the guard for a card that ignores the cap. */
function mrmClamp(text, lines) {
  const s = String(isNil(text) ? '' : text).trim();
  if (!s) return '<span class="muted">—</span>';
  return `<span class="mrm-clamp${lines === 1 ? ' mrm-clamp1' : ''}" title="${esc(s)}">${esc(s)}</span>`;
}
/* output + horizon: the chip goes INSIDE the clamp so it flows with the text — as a
   sibling it took a third line of its own and pushed every row to 62px. */
function mrmOutputCell(r) {
  const txt = String(r._output || '').trim(), hz = String(r._horizon || '').trim();
  if (!txt && !hz) return '<span class="muted">—</span>';
  return `<span class="mrm-clamp" title="${esc(txt + (hz ? (txt ? ' — ' : '') + 'horizon ' + hz : ''))}">` +
    `${txt ? esc(txt) : ''}${hz ? ` <span class="chip chip-grey mrm-hz">${esc(hz)}</span>` : ''}</span>`;
}
function mrmPickChips(picks, asOf) {
  const ps = (picks || []).filter(p => p && p.symbol);
  if (!ps.length) return '<span class="muted">—</span>';
  return ps.slice(0, 3).map(p => {
    const head = p.symbol + (isNil(p.rank) ? '' : ` · rank ${p.rank}`) + (asOf ? ` · ${asOf}` : '');
    return `<a class="sym mrm-sym mrm-pick" href="#" data-mrm-sym="${esc(p.symbol)}" ` +
      `title="${esc(p.thesis ? head + ' — ' + p.thesis : head)}">${esc(dispSym(p.symbol))}</a>`;
  }).join(' ');
}
/* two metric LINES, not chips: two chips never sit side by side in a 140px column, and a
   third line for the "+N" broke the two-line row. The rest are on the hover. */
function mrmPerfChips(perf, n) {
  const ps = (perf || []).filter(p => Array.isArray(p) && p.length >= 2 && !isNil(p[1]));
  if (!ps.length) return '<span class="muted">—</span>';
  const keep = n || 2;
  const all = ps.map(p => `${p[0]}: ${p[1]}`).join(' · ');
  const shown = ps.slice(0, keep);
  return shown.map((p, i) =>
    `<span class="mrm-perf" title="${esc(all)}"><span class="mrm-perf-k">${esc(p[0])}</span> <b>${esc(p[1])}</b>` +
    (i === shown.length - 1 && ps.length > keep ? ` <span class="mrm-perf-more">+${ps.length - keep}</span>` : '') +
    `</span>`).join('');
}

/* simple SVG bar series — monitoring points are [label, value] pairs */
function mrmSvgBars(points) {
  const pts = (points || []).filter(p => Array.isArray(p) && !isNil(p[1]) && isFinite(Number(p[1])));
  if (!pts.length) return '<div class="hc-empty">No points.</div>';
  const W = Math.max(280, pts.length * 46), H = 130, padL = 8, padB = 22, padT = 16;
  const vals = pts.map(p => Number(p[1]));
  const max = Math.max(...vals, 0), min = Math.min(...vals, 0), span = (max - min) || 1;
  const bw = (W - padL * 2) / pts.length;
  const y = v => padT + (max - v) / span * (H - padT - padB);
  const y0 = y(0);
  const bars = pts.map((p, i) => {
    const v = vals[i], x = padL + i * bw + bw * 0.15, w = bw * 0.7;
    const top = Math.min(y(v), y0), h = Math.max(1, Math.abs(y(v) - y0));
    return `<rect x="${x.toFixed(1)}" y="${top.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" rx="2" class="${v >= 0 ? 'p' : 'n'}"><title>${esc(p[0])}: ${esc(mrmNum(v))}</title></rect>` +
      `<text x="${(x + w / 2).toFixed(1)}" y="${(top - 3).toFixed(1)}" class="v">${esc(mrmNum(v))}</text>` +
      `<text x="${(x + w / 2).toFixed(1)}" y="${H - 6}" class="l">${esc(p[0])}</text>`;
  }).join('');
  return `<svg class="mrm-svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img">` +
    `<line x1="${padL}" x2="${W - padL}" y1="${y0.toFixed(1)}" y2="${y0.toFixed(1)}" class="z"/>${bars}</svg>`;
}

/* ---------------- page shell ---------------- */
function mrmHtml(env) {
  /* bleed guard — see the block comment: nothing another tab left pending may stream
     into this DOM on scroll. Companies rebuilds its own queue on its next render. */
  pendingRows = []; pendingRenderRow = null; chunkTotal = 0;
  if (env && env._mrm === 'loading') return '<div class="placeholder">Loading models…</div>';
  if (!env || env._mrm === 'error' || !Array.isArray(env.models)) {
    return `<div class="placeholder"><b>Models engine not run yet.</b><br><br>` +
      `Neither ${esc(DATA_DIR + MRM_FILES[0])} nor ${esc(DATA_DIR + MRM_FILES[1])} carries a <b>models</b> array. ` +
      `Run <b>pipeline/engine_models.py</b> to generate the feed (contract: pipeline/MODELS_SCHEMA.md).</div>`;
  }
  if (MRM.view === 'model' && !mrmModel(MRM.modelId)) MRM.view = 'inventory';
  const body = MRM.view === 'model' ? mrmModelHtml(mrmModel(MRM.modelId))
    : MRM.view === 'compare' ? mrmCompareHtml()
    : MRM.view === 'policy' ? mrmPolicyHtml()
    : mrmInventoryHtml();
  setTimeout(mrmAfterRender, 0);
  return `<div class="mrm">${mrmTopHtml(env)}${body}</div>`;
}
function mrmTopHtml(env) {
  const n = env.models.length;
  const pill = (v, label, extra = '') =>
    `<button type="button" class="mrm-pill${MRM.view === v ? ' active' : ''}" data-mrm-view="${v}">${esc(label)}${extra}</button>`;
  const cmpN = MRM.compare.length;
  return `<div class="mrm-top">` +
    `<span class="mrm-title">Models <span class="muted">· model risk management</span></span>` +
    `<span class="mrm-nav">${pill('inventory', 'Inventory', ` <b>${fmtInt(n)}</b>`)}` +
    pill('compare', 'Compare', cmpN ? ` <b>${cmpN}</b>` : '') + pill('policy', 'Policy') + `</span>` +
    `<span class="mrm-fresh scan-line">${freshHtml(env.as_of, env.as_of)}` +
    (env._stub ? ` · <span class="chip chip-amber" title="${esc(env._stub)}">STUB DATA</span>` : '') + `</span>` +
    `</div>`;
}
function mrmAfterRender() {
  if (state.tab !== 'mrm') return;
  // keep the URL truthful: the router scrubs deep links to "#mrm", this writes them back
  if (MRM.env && MRM.env !== 'error' && location.hash !== mrmHash()) {
    try { history.replaceState(null, '', mrmHash()); } catch (e) { /* file:// */ }
  }
  if (typeof sizeTable === 'function') sizeTable();
  const q = document.getElementById('mrm-q');
  if (q && MRM._focusQ) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); MRM._focusQ = false; }
}

/* ---------------- inventory ---------------- */
function mrmInvRow(m) {
  const h = mrmHeadline(m);
  const c = mrmCad(m);
  const s = (m && m.summary) || {};       // schema v2 — absent on a pre-v2 feed, cells then read "—"
  const arr = v => Array.isArray(v) ? v.filter(x => !isNil(x) && x !== '') : (isNil(v) || v === '' ? [] : [v]);
  const gh = m.links && m.links.github;
  return {
    m, id: m.id || '', name: m.name || '', category: m.category || '', asset_class: m.asset_class || '',
    status: m.status || '', version: m.version || '', tier: isNil(m.tier) ? 99 : Number(m.tier),
    _region: arr(s.region), _scope: s.scope || '', _problem: s.problem || '', _method: s.method || '',
    _inputs: s.inputs || '', _output: s.output || '', _horizon: s.horizon || '', _universe: s.universe || '',
    _used: arr(s.used_for), _picks: Array.isArray(s.top_picks) ? s.top_picks : [],
    _picksAsOf: s.as_of_picks || '', _perf: Array.isArray(s.perf) ? s.perf : [],
    _headline: h ? `${h[0]} ${h[1]}` : '',
    _lr: dayOf(c.last_retrain) || '', _nr: dayOf(c.next_retrain) || '',
    _lv: dayOf(c.last_validation) || '', _nv: dayOf(c.next_validation) || '',
    _rating: (m.validation && m.validation.rating) || '',
    _high: mrmOpenCount(m, 'high'), _med: mrmOpenCount(m, 'medium'),
    _gh: gh || '', _cmp: MRM.compare.indexOf(m.id),
    _ro: mrmRetrainOverdue(m), _vo: mrmValOverdue(m),
  };
}
function mrmInvRows() {
  const q = MRM.q.trim().toLowerCase();
  let rows = mrmModels().map(mrmInvRow);
  if (q) rows = rows.filter(r => [r.id, r.name, r.category, r.asset_class, r.m.slug || '', r.m.owner || '',
    r._problem, r._method, r._inputs, r._output, r._universe, r._used.join(' '), r._region.join(' ')]
    .some(s => String(s).toLowerCase().includes(q)));
  if (MRM.fCat) rows = rows.filter(r => r.category === MRM.fCat);
  if (MRM.fStatus) rows = rows.filter(r => String(r.status).toLowerCase() === MRM.fStatus);
  if (MRM.fTier) rows = rows.filter(r => String(r.tier) === MRM.fTier);
  if (MRM.fRegion) rows = rows.filter(r => r._region.includes(MRM.fRegion));
  if (MRM.fUsed) rows = rows.filter(r => r._used.includes(MRM.fUsed));
  const { key, dir } = MRM.sort;
  const sgn = dir === 'desc' ? -1 : 1;
  rows.sort((a, b) => {
    let x = a[key], y = b[key];
    if (key === '_cmp') { x = x < 0 ? 99 : x; y = y < 0 ? 99 : y; }
    if (Array.isArray(x)) x = x.join(' ');          // region / used-for sort alphabetically
    if (Array.isArray(y)) y = y.join(' ');
    if (isNil(x) || x === '') return 1;
    if (isNil(y) || y === '') return -1;
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * sgn;
    return String(x).localeCompare(String(y), undefined, { numeric: true }) * sgn;
  });
  return rows;
}
function mrmTilesHtml(models) {
  const byStatus = {}, byTier = {}, byRegion = {}, byScope = {};
  let ro = 0, vo = 0, high = 0, med = 0, rated = 0;
  for (const m of models) {
    const s = String(m.status || 'unknown').toLowerCase();
    byStatus[s] = (byStatus[s] || 0) + 1;
    const t = isNil(m.tier) ? '?' : String(m.tier);
    byTier[t] = (byTier[t] || 0) + 1;
    const sum = m.summary || {};
    for (const rg of (Array.isArray(sum.region) ? sum.region : sum.region ? [sum.region] : ['?'])) byRegion[rg] = (byRegion[rg] || 0) + 1;
    if (sum.scope) byScope[sum.scope] = (byScope[sum.scope] || 0) + 1;
    if (mrmRetrainOverdue(m)) ro++;
    if (mrmValOverdue(m)) vo++;
    high += mrmOpenCount(m, 'high') || 0;
    med += mrmOpenCount(m, 'medium') || 0;
    if (m.validation && m.validation.rating) rated++;
  }
  const tile = (n, label, sub, cls = '') =>
    `<div class="mrm-tile${cls ? ' ' + cls : ''}"><div class="mrm-tile-n">${n}</div><div class="mrm-tile-l">${esc(label)}</div><div class="mrm-tile-s">${sub}</div></div>`;
  const statusSub = Object.entries(byStatus).sort((a, b) => b[1] - a[1])
    .map(([s, n]) => `<span class="chip ${MRM_STATUS_CLS[s] || 'chip-grey'}">${esc(s)} ${n}</span>`).join(' ');
  const tierSub = ['1', '2', '3', '4', '?'].filter(t => byTier[t])
    .map(t => `${mrmTierBadge(t)} <b>${byTier[t]}</b>`).join(' <span class="muted">·</span> ');
  /* regions in the order of the chip map, anything unmapped after it */
  const rgOrder = [...Object.keys(MRM_REGION_META), ...Object.keys(byRegion).filter(r => !MRM_REGION_META[r])];
  const regionSub = rgOrder.filter(r => byRegion[r])
    .map(r => `${r === '?' ? '<span class="muted">unstated</span>' : mrmRegionChips([r])} <b>${byRegion[r]}</b>`)
    .join(' <span class="muted">·</span> ');
  const scopeSub = Object.entries(byScope).sort((a, b) => b[1] - a[1])
    .map(([s, n]) => `<span class="chip chip-grey">${esc(s)} ${n}</span>`).join(' ');
  return `<div class="mrm-tiles">` +
    tile(fmtInt(models.length), 'Models in inventory', statusSub || '<span class="muted">—</span>') +
    tile(Object.keys(byTier).length ? tierSub : '—', 'By tier', '<span class="muted">1 = highest risk</span>', 'mrm-tile-wide') +
    tile(regionSub || '—', 'By region', scopeSub || '<span class="muted">scope not stated</span>', 'mrm-tile-wide') +
    tile(`<span class="${ro ? 'bear' : ''}">${ro}</span> <span class="mrm-tile-sep">/</span> <span class="${vo ? 'bear' : ''}">${vo}</span>`, 'Overdue retrains / validations',
         (ro || vo) ? '<span class="bear">action needed</span>' : '<span class="muted">all within cadence</span>') +
    tile(`<span class="${high ? 'bear' : ''}">${high}</span>`, 'Open High observations',
         `<span class="chip chip-amber">Medium ${med}</span>`) +
    tile(`${rated}<span class="mrm-tile-of">/${models.length}</span>`, 'Independently validated',
         rated < models.length ? `<span class="chip chip-amber">${models.length - rated} unrated</span>` : '<span class="muted">all rated</span>') +
    `</div>`;
}
function mrmMatrixHtml(models, opts = {}) {
  const pol = mrmPolicy();
  const mats = Array.isArray(pol.materiality_levels) && pol.materiality_levels.length ? pol.materiality_levels : ['High', 'Medium', 'Low'];
  const cxs = Array.isArray(pol.complexity_levels) && pol.complexity_levels.length ? pol.complexity_levels : ['High', 'Medium', 'Low'];
  const tm = pol.tier_matrix || {};
  let html = `<table class="mrm-matrix"><tr><th class="mrm-mx-corner"><span>Materiality ↓</span><span>Complexity →</span></th>` +
    cxs.map(c => `<th>${esc(c)}</th>`).join('') + `</tr>`;
  for (const mat of mats) {
    html += `<tr><th>${esc(mat)}</th>`;
    for (const cx of cxs) {
      const t = tm[`${mat}|${cx}`];
      const here = opts.policyOnly ? [] : models.filter(m =>
        m.materiality && m.complexity && m.materiality.rating === mat && m.complexity.rating === cx);
      html += `<td class="mrm-mx mrm-mx-${isNil(t) ? 'x' : esc(t)}">` +
        `<span class="mrm-mx-t">${isNil(t) ? '—' : 'Tier ' + esc(t)}</span>` +
        (here.length ? `<span class="mrm-mx-ids">${here.map(m =>
          `<button type="button" class="mrm-mx-id" data-mrm-open="${esc(m.id)}" title="${esc(m.name || m.id)}">${esc(m.id)}</button>`).join('')}</span>` : '') +
        `</td>`;
    }
    html += `</tr>`;
  }
  return html + `</table>`;
}
function mrmInvTableHtml() {
  const rows = mrmInvRows();
  const keys = mrmColKeys().filter(k => MRM_INV_DEFS[k]);
  const th = keys.map(k => {
    const d = MRM_INV_DEFS[k];
    const sortable = d.sort !== false;
    const on = sortable && MRM.sort.key === k;
    const cls = [on ? 'sorted' : '', d.num ? 'num' : '', sortable ? '' : 'mrm-nosort',
                 'mrm-th-' + k.replace(/^_/, '')].filter(Boolean).join(' ');
    return `<th${sortable ? ` data-mrm-sort="${esc(k)}"` : ''} class="${cls}" title="${esc(d.tip || d.label)}">` +
      `${esc(d.label)}${on ? `<span class="arrow">${MRM.sort.dir === 'asc' ? '▲' : '▼'}</span>` : ''}</th>`;
  }).join('');
  const trs = rows.map(r =>
    `<tr data-mrm-row="${esc(r.id)}" class="${r._cmp >= 0 ? 'row-marked' : ''}">` +
    keys.map(k => MRM_INV_DEFS[k].cell(r)).join('') + `</tr>`).join('');
  const pills = MRM_COL_SETS.map(([k, label]) =>
    `<button type="button" class="mrm-pill mrm-pill-sm${MRM.cols === k ? ' active' : ''}" data-mrm-cols="${k}" ` +
    `title="${esc(MRM_COL_SET_TIPS[k] || '')}">${esc(label)}</button>`).join('');
  const total = mrmModels().length;
  return `<div class="mrm-invbar"><span class="mrm-colsets">${pills}</span>` +
    `<span class="mrm-count" id="mrm-inv-count"><b>${fmtInt(rows.length)}</b> of ${fmtInt(total)} models` +
    `<span class="muted"> · click a row for the model page · tick boxes to compare</span></span></div>` +
    `<div class="mrm-tw mrm-tw-inv"><table class="scanner mrm-t mrm-cols-${esc(MRM.cols)}"><thead><tr>${th}</tr></thead><tbody>` +
    (trs || `<tr><td colspan="${keys.length}" class="placeholder">No models match.</td></tr>`) +
    `</tbody></table></div>`;
}
function mrmCmpBarHtml() {
  const ids = MRM.compare;
  return `<div class="mrm-cmpbar" id="mrm-cmpbar"${ids.length ? '' : ' hidden'}>` +
    `<span class="muted">Compare:</span> ${ids.map(id => `<span class="chip chip-blue">${esc(id)} <button type="button" class="mrm-x" data-mrm-cmprm="${esc(id)}" title="Remove">✕</button></span>`).join(' ')}` +
    ` <button type="button" class="mrm-btn" data-mrm-view="compare"${ids.length < 2 ? ' disabled' : ''}>Compare ${ids.length} →</button>` +
    ` <button type="button" class="mrm-btn mrm-btn-ghost" data-mrm-cmpclear="1">clear</button>` +
    (ids.length < 2 ? ' <span class="muted">tick at least two</span>' : '') + `</div>`;
}
function mrmInventoryHtml() {
  const models = mrmModels();
  const cats = [...new Set(models.map(m => m.category).filter(Boolean))].sort();
  const stats = [...new Set(models.map(m => String(m.status || '').toLowerCase()).filter(Boolean))];
  const tiers = [...new Set(models.map(m => isNil(m.tier) ? '' : String(m.tier)).filter(Boolean))].sort();
  /* region / used-for come from the feed's `summary` block; a pre-v2 feed carries neither,
     so those two selects are simply not drawn rather than offered empty. */
  const sums = models.map(m => m.summary || {});
  const listOf = k => sums.flatMap(s => Array.isArray(s[k]) ? s[k] : (s[k] ? [s[k]] : []));
  const rgSet = new Set(listOf('region'));
  const regions = [...Object.keys(MRM_REGION_META).filter(r => rgSet.has(r)),
                   ...[...rgSet].filter(r => !MRM_REGION_META[r]).sort()];
  const useds = [...new Set(listOf('used_for'))].sort();
  const opt = (v, label, cur) => `<option value="${esc(v)}"${v === cur ? ' selected' : ''}>${esc(label)}</option>`;
  const controls = `<div class="mrm-controls">` +
    `<input type="search" id="mrm-q" placeholder="Search id / name / problem / method…" value="${esc(MRM.q)}" autocomplete="off">` +
    `<select id="mrm-f-cat">${opt('', 'Category: all', MRM.fCat)}${cats.map(c => opt(c, c, MRM.fCat)).join('')}</select>` +
    (regions.length ? `<select id="mrm-f-region">${opt('', 'Region: all', MRM.fRegion)}` +
      regions.map(r => opt(r, `${(MRM_REGION_META[r] || ['', r])[0]} ${r}`, MRM.fRegion)).join('') + `</select>` : '') +
    (useds.length ? `<select id="mrm-f-used">${opt('', 'Used for: all', MRM.fUsed)}` +
      useds.map(u => opt(u, u, MRM.fUsed)).join('') + `</select>` : '') +
    `<select id="mrm-f-status">${opt('', 'Status: all', MRM.fStatus)}${stats.map(s => opt(s, s, MRM.fStatus)).join('')}</select>` +
    `<select id="mrm-f-tier">${opt('', 'Tier: all', MRM.fTier)}${tiers.map(t => opt(t, 'Tier ' + t, MRM.fTier)).join('')}</select>` +
    `</div>`;
  const summary = MRM.ui.invSum
    ? mrmTilesHtml(models) +
      `<div class="mrm-inv-grid">` +
      `<section class="mrm-card mrm-card-matrix"><div class="hc-head">Tier matrix <span class="info" data-tip="Materiality × complexity → tier, from the tiering policy. Each model is plotted in the cell its two ratings put it in; click an ID to open it.">ⓘ</span></div>${mrmMatrixHtml(models)}</section>` +
      `</div>`
    : '';
  return `<div class="mrm-sumbar">` +
    (MRM.ui.invSum ? '' : `<span class="muted">Summary folded — <b>${fmtInt(models.length)}</b> model${models.length === 1 ? '' : 's'}, tiles and tier matrix hidden</span>`) +
    mrmSumToggleHtml('invSum') + `</div>` + summary +
    controls + mrmCmpBarHtml() +
    `<div id="mrm-inv">${mrmInvTableHtml()}</div>`;
}
function mrmSetCols(k) {
  if (!MRM_COL_SETS.some(c => c[0] === k) || MRM.cols === k) return;
  MRM.cols = k;
  // sorting by a column the new set hides reads as a bug — fall back to the id column
  if (!mrmColKeys().includes(MRM.sort.key)) MRM.sort = { key: 'id', dir: 'asc' };
  mrmRefreshInventory();
  mrmAfterRender();                       // keeps #mrm/inventory/<set> truthful
}
function mrmRefreshInventory() {
  const el = document.getElementById('mrm-inv');
  if (!el) return;
  el.innerHTML = mrmInvTableHtml();
  const bar = document.getElementById('mrm-cmpbar');
  if (bar) bar.outerHTML = mrmCmpBarHtml();
  const cmpPill = document.querySelector('.mrm-nav [data-mrm-view="compare"]');
  if (cmpPill) cmpPill.innerHTML = 'Compare' + (MRM.compare.length ? ` <b>${MRM.compare.length}</b>` : '');
}

/* ---------------- model page ---------------- */
function mrmModelHtml(m) {
  const c = mrmCad(m);
  const pol = mrmPolicy();
  const polCad = (pol.cadence && !isNil(m.tier) && pol.cadence[String(m.tier)]) || {};
  const rm = isNil(c.retrain_months) ? polCad.retrain_months : c.retrain_months;
  const vm = isNil(c.revalidate_months) ? polCad.revalidate_months : c.revalidate_months;
  const monitor = c.monitor || polCad.monitor || '';
  const pills = MRM_SUBS.map(([k, label]) => {
    const has = k === 'development' ? !!m.development : k === 'validation' ? !!m.validation
      : k === 'outputs' ? !!(m.outputs || (m.outputs_history && m.outputs_history.length))
      : k === 'versions' ? !!(m.versions && m.versions.length) : !!m.monitoring;
    return `<button type="button" class="mrm-pill${MRM.sub === k ? ' active' : ''}${has ? '' : ' mrm-pill-empty'}" data-mrm-sub="${k}"${has ? '' : ' title="Section not provided by the engine"'}>${esc(label)}</button>`;
  }).join('');
  /* folded (persisted): one line — ID · name · tier · version · latest outputs — and the
     sub-view pills, so the page opens on the picks with no scrolling past the paperwork */
  const o = m.outputs || {};
  const nRecs = (mrmOutRecs(o) || []).length;
  const back = `<button type="button" class="hc-go mrm-back" data-mrm-view="inventory">← Inventory</button>`;
  if (!MRM.ui.mhead) {
    const head = `<div class="mrm-mhead mrm-mhead-compact"><div class="mrm-mhead-row">${back}` +
      `<span class="mrm-mid">${esc(m.id)}</span><span class="mrm-mname mrm-mname-sm">${esc(m.name || '')}</span>` +
      `${mrmTierBadge(m.tier)} <span class="chip chip-grey">${esc(m.version || '—')}</span>` +
      (m.outputs ? ` <span class="muted mrm-mhead-out">Outputs <b>${esc(dayOf(o.as_of) || o.as_of || '—')}</b>${nRecs ? ` · ${fmtInt(nRecs)} picks` : ''}</span>` : '') +
      mrmSumToggleHtml('mhead') + `</div><div class="mrm-subnav">${pills}</div></div>`;
    const body = MRM.sub === 'validation' ? mrmValidationHtml(m)
      : MRM.sub === 'outputs' ? mrmOutputsHtml(m)
      : MRM.sub === 'versions' ? mrmVersionsHtml(m)
      : MRM.sub === 'monitoring' ? mrmMonitoringHtml(m)
      : mrmDevelopmentHtml(m);
    return head + `<div class="mrm-body">${body}</div>`;
  }
  const head = `<div class="mrm-mhead">` +
    `<div class="mrm-mhead-row">${back}` +
    `<span class="mrm-mid">${esc(m.id)}</span><span class="mrm-mname">${esc(m.name || '')}</span>` +
    `${mrmTierBadge(m.tier, ' mrm-tier-lg')} ${mrmStatusChip(m.status)} <span class="chip chip-grey">${esc(m.version || '—')}</span>` +
    mrmSumToggleHtml('mhead') +
    `</div>` +
    `<div class="mrm-mhead-meta muted">` +
    (m.owner ? `owner <b>${esc(m.owner)}</b> · ` : '') + (m.category ? `${esc(m.category)} · ` : '') +
    (m.asset_class ? `${esc(m.asset_class)} · ` : '') + (m.created ? `created ${esc(dayOf(m.created) || m.created)} · ` : '') +
    (m.slug ? `slug <code>${esc(m.slug)}</code>` : '') + `</div>` +
    `<div class="mrm-links">${mrmLinkBtns(m.links) || '<span class="muted">no links</span>'}</div>` +
    `<div class="mrm-cadence">` +
    `<span data-tip="${esc((m.materiality && m.materiality.rationale) || 'no rationale given')}">Materiality <b>${esc((m.materiality && m.materiality.rating) || '—')}</b></span>` +
    `<span data-tip="${esc((m.complexity && m.complexity.rationale) || 'no rationale given')}">Complexity <b>${esc((m.complexity && m.complexity.rating) || '—')}</b></span>` +
    `<span>Retrain${isNil(rm) ? '' : ` every <b>${esc(rm)}m</b>`}: last ${mrmDateCell(c.last_retrain)} → next ${mrmDateCell(c.next_retrain, mrmRetrainOverdue(m))}</span>` +
    `<span>Validation${isNil(vm) ? '' : ` every <b>${esc(vm)}m</b>`}: last ${mrmDateCell(c.last_validation)} → next ${mrmDateCell(c.next_validation, mrmValOverdue(m))}</span>` +
    (monitor ? `<span>Monitoring <b>${esc(monitor)}</b></span>` : '') +
    `</div>` +
    `<div class="mrm-subnav">${pills}</div></div>`;
  const body = MRM.sub === 'validation' ? mrmValidationHtml(m)
    : MRM.sub === 'outputs' ? mrmOutputsHtml(m)
    : MRM.sub === 'versions' ? mrmVersionsHtml(m)
    : MRM.sub === 'monitoring' ? mrmMonitoringHtml(m)
    : mrmDevelopmentHtml(m);
  return head + `<div class="mrm-body">${body}</div>`;
}
function mrmEmpty(what) { return `<div class="placeholder">${esc(what)} not provided for this model.</div>`; }

function mrmDevelopmentHtml(m) {
  const d = m.development;
  if (!d) return mrmEmpty('Development documentation');
  const blocks = MRM_DEV_SECTIONS.filter(([k]) => !isNil(d[k]) && d[k] !== '')
    .map(([k, label]) => mrmBlock(label, mrmText(d[k]), Array.isArray(d[k]) ? 'mrm-block-list' : ''));
  const known = new Set(MRM_DEV_SECTIONS.map(s => s[0]).concat(['performance', 'features']));
  const extra = Object.keys(d).filter(k => !known.has(k) && !isNil(d[k]) && d[k] !== '')
    .map(k => mrmBlock(mrmLabel(k), mrmText(d[k])));
  let html = `<div class="mrm-blocks">${blocks.concat(extra).join('') || '<div class="hc-empty">No narrative sections.</div>'}</div>`;

  if (Array.isArray(m.data_sources) && m.data_sources.length) {
    html += `<section class="mrm-card"><div class="hc-head">Data sources <span class="hc-count">${m.data_sources.length}</span></div>` +
      `<table class="scanner mrm-t mrm-t-auto"><thead><tr><th>Source</th><th>Use</th><th>Point-in-time</th><th>Caveat</th></tr></thead><tbody>` +
      m.data_sources.map(s => `<tr><td><b>${esc(s.name || '—')}</b></td><td class="mrm-wrap">${esc(s.use || '—')}</td>` +
        `<td>${s.pit === true ? '<span class="chip chip-green">PIT</span>' : s.pit === false ? '<span class="chip chip-amber">not PIT</span>' : '<span class="muted">—</span>'}</td>` +
        `<td class="mrm-wrap muted">${esc(s.caveat || '')}</td></tr>`).join('') + `</tbody></table></section>`;
  }

  const p = d.performance || {};
  const headline = Array.isArray(p.headline) ? p.headline.filter(h => Array.isArray(h)) : [];
  const table = Array.isArray(p.table) ? p.table : [];
  const extraPerf = Object.entries(p).filter(([k, v]) => k !== 'headline' && k !== 'table' && v && typeof v === 'object' && !Array.isArray(v));
  if (headline.length || table.length || extraPerf.length) {
    html += `<section class="mrm-card"><div class="hc-head">Performance</div>`;
    if (headline.length) html += `<div class="mrm-tiles mrm-tiles-sm">${headline.map(([l, v]) =>
      `<div class="mrm-tile"><div class="mrm-tile-n">${esc(String(v))}</div><div class="mrm-tile-l">${esc(String(l))}</div></div>`).join('')}</div>`;
    if (table.length) {
      const keys = []; for (const r of table) for (const k of Object.keys(r)) if (!keys.includes(k)) keys.push(k);
      if (keys.includes('metric')) keys.splice(keys.indexOf('metric'), 1), keys.unshift('metric');
      html += `<table class="scanner mrm-t mrm-t-auto"><thead><tr>${keys.map(k => `<th${k === 'metric' ? '' : ' class="num"'}>${esc(mrmLabel(k))}</th>`).join('')}</tr></thead><tbody>` +
        table.map(r => `<tr>${keys.map(k => `<td${k === 'metric' ? '' : ' class="num"'}>${isNil(r[k]) ? '<span class="muted">—</span>' : esc(typeof r[k] === 'number' ? mrmNum(r[k]) : String(r[k]))}</td>`).join('')}</tr>`).join('') +
        `</tbody></table>`;
    }
    for (const [k, v] of extraPerf) html += mrmBlock(mrmLabel(k), mrmKv(v), 'mrm-block-kv');
    html += `</section>`;
  }

  const f = d.features;
  if (f && (f.blocks || f.top || !isNil(f.n))) {
    const blocksArr = Array.isArray(f.blocks) ? f.blocks : [];
    const top = Array.isArray(f.top) ? f.top : [];
    const maxShare = Math.max(...blocksArr.map(b => Number(b.share_pct) || 0), 1);
    html += `<section class="mrm-card"><div class="hc-head">Features${isNil(f.n) ? '' : ` <span class="hc-count">${fmtInt(f.n)} features</span>`}</div><div class="mrm-2col">`;
    if (blocksArr.length) {
      html += `<div><div class="mrm-block-h">Importance by block <span class="muted">(share of SHAP, %)</span></div><table class="mrm-bars">` +
        blocksArr.map(b => `<tr><td class="mrm-bar-l">${esc(b.name || '—')}${isNil(b.n) ? '' : ` <span class="muted">${fmtInt(b.n)}</span>`}</td>` +
          `<td class="mrm-bar-c">${barCell((Number(b.share_pct) || 0) / maxShare * 100, fmtPct(b.share_pct))}</td></tr>`).join('') + `</table></div>`;
    }
    if (top.length) {
      const maxTop = Math.max(...top.map(t => Number(t.share_pct) || 0), 1);
      const dirChip = dd => {
        const s = String(dd || '~');
        return s === '+' ? '<span class="chip chip-green">+ higher → more likely</span>'
          : (s === '-' || s === '−' || s === '–') ? '<span class="chip chip-red">− higher → less likely</span>'
          : `<span class="chip chip-grey">${esc(s)} non-monotonic</span>`;
      };
      html += `<div><div class="mrm-block-h">Top features</div><table class="scanner mrm-t mrm-t-auto"><thead><tr><th>#</th><th>Feature</th><th>Share</th><th>Direction</th></tr></thead><tbody>` +
        top.map((t, i) => `<tr><td class="num muted">${i + 1}</td><td><code>${esc(t.feature || '—')}</code></td>` +
          `<td class="mrm-bar-c">${barCell((Number(t.share_pct) || 0) / maxTop * 100, fmtPct(t.share_pct))}</td><td>${dirChip(t.direction)}</td></tr>`).join('') +
        `</tbody></table></div>`;
    }
    html += `</div></section>`;
  }
  return html;
}

function mrmValidationHtml(m) {
  const v = m.validation;
  if (!v) return mrmEmpty('Validation report');
  const cls = mrmRatingCls(v.rating);
  let html = `<div class="mrm-rating mrm-rating-${cls}"><div class="mrm-rating-t">${esc(v.rating || 'No rating recorded')}</div>` +
    `<div class="mrm-rating-m muted">${v.date ? `validated ${esc(dayOf(v.date) || v.date)}` : ''}${v.validator ? ` · ${esc(v.validator)}` : ''}</div>` +
    (v.reliance ? `<div class="mrm-rating-r">${mrmText(v.reliance)}</div>` : '') + `</div>`;

  const conds = Array.isArray(v.conditions) ? v.conditions : [];
  if (conds.length) {
    html += `<section class="mrm-card"><div class="hc-head">Conditions of use <span class="hc-count">${conds.length}</span></div><table class="scanner mrm-t mrm-t-auto"><tbody>` +
      conds.map(c => `<tr><td><b>${esc(c.id || '')}</b></td><td class="mrm-wrap">${esc(c.text || '')}</td><td>${mrmStateChip(c.status)}</td></tr>`).join('') +
      `</tbody></table></section>`;
  }

  const secs = v.sections && typeof v.sections === 'object' ? v.sections : {};
  const order = MRM_VAL_SECTIONS.filter(([k]) => !isNil(secs[k]) && secs[k] !== '');
  const known = new Set(MRM_VAL_SECTIONS.map(s => s[0]));
  const extra = Object.keys(secs).filter(k => !known.has(k) && !isNil(secs[k]) && secs[k] !== '').map(k => [k, mrmLabel(k)]);
  const blocks = order.concat(extra).map(([k, label]) => mrmBlock(label, mrmText(secs[k])));
  if (blocks.length) html += `<div class="mrm-blocks">${blocks.join('')}</div>`;

  const obs = mrmObs(m);
  const counts = v.counts && typeof v.counts === 'object' ? v.counts : null;
  const cnt = sev => obs.length ? obs.filter(o => String(o.severity || '').toLowerCase() === sev).length
    : (counts ? counts[sev === 'high' ? 'High' : sev === 'medium' ? 'Medium' : 'Low'] : null);
  const sevPill = (k, label) => `<button type="button" class="mrm-pill mrm-pill-sm${MRM.sev === k ? ' active' : ''}" data-mrm-sev="${k}">${esc(label)}${k ? ` <b>${isNil(cnt(k)) ? '—' : cnt(k)}</b>` : ` <b>${obs.length || (counts ? (counts.High || 0) + (counts.Medium || 0) + (counts.Low || 0) : 0)}</b>`}</button>`;
  html += `<section class="mrm-card"><div class="hc-head">Observations` +
    `<span class="mrm-sevbar">${sevPill('', 'All')}${sevPill('high', 'High')}${sevPill('medium', 'Medium')}${sevPill('low', 'Low')}</span></div>`;
  if (obs.length) {
    const shown = MRM.sev ? obs.filter(o => String(o.severity || '').toLowerCase() === MRM.sev) : obs;
    html += `<table class="scanner mrm-t mrm-t-auto"><thead><tr><th>ID</th><th>Severity</th><th>Observation</th><th>Remediation</th><th>Status</th></tr></thead><tbody>` +
      (shown.map(o => `<tr><td><b>${esc(o.id || '')}</b></td><td>${mrmSevChip(o.severity)}</td><td class="mrm-wrap">${esc(o.title || '')}</td>` +
        `<td class="mrm-wrap muted">${esc(o.remediation || '')}</td><td>${mrmStateChip(o.status)}</td></tr>`).join('') ||
        `<tr><td colspan="5" class="hc-empty">No ${esc(MRM.sev)} observations.</td></tr>`) + `</tbody></table>`;
  } else if (counts) {
    html += `<div class="hc-empty">Counts only — the engine gave no observation detail: High ${esc(counts.High ?? '—')} · Medium ${esc(counts.Medium ?? '—')} · Low ${esc(counts.Low ?? '—')}.</div>`;
  } else {
    html += `<div class="hc-empty">No observations recorded.</div>`;
  }
  return html + `</section>`;
}

function mrmFmtCol(v, col) {
  if (isNil(v) || v === '') return '<span class="muted">—</span>';
  if (typeof v === 'boolean') return v ? '<span class="chip chip-green">✓</span>' : '<span class="muted">·</span>';
  const f = col.fmt;
  if (f === 'pct') return typeof v === 'number' ? fmtPct(v * 100) : esc(v);          // fraction in, percent out
  if (f === 'pct100') return typeof v === 'number' ? fmtPct(v) : esc(v);
  if (f === 'signed_pct') return typeof v === 'number' ? fmtSignedPct(v * 100) : esc(v);
  if (f === 'int') return typeof v === 'number' ? fmtInt(v) : esc(v);
  if (typeof f === 'string' && /^0(\.0+)?$/.test(f)) return typeof v === 'number' ? fmtNum(v, (f.split('.')[1] || '').length) : esc(v);
  if (typeof v === 'number') return mrmNum(v);
  return esc(String(v));
}
/* ---------------- outputs (rebuilt 2026-09-02; picks-only + faces 2026-09-02) ----------------
   Two sections, recommendations first: the picks that passed the screen — shown with
   the model's own columns, or with Companies' Performance / Fundamentals / Capital
   columns over the same rows (the "faces" below) — then IBD-style tracking of every
   vintage's picks from the snapshot close forward, under a per-vintage scoreboard.
   The WHOLE scored universe is no longer on the site (owner decision 2026-09-02: the
   site carries picks only); one line under the picks links the CSV in the model repo
   (outputs.full_url, else links.github + results/scores_today_v3.csv).

   One toolbar filters both sections. It is built from the scanner toolbar's own
   components — search box, watchlist picker, sector / market selects, the Avg-$-value
   rungs, ✓ Shortlist with its ✕ — plus chips of the model's own: the Top-K core basket
   (the first basket_k names by score, the basket size the validation tested), the
   12m / 6m ranking basis, and Screen passed / ≥$10M/day floor drawn only where a row
   can actually fail them (on a picks-only feed every row passes both).

   SHORTLIST. Every pick row carries the scanners' own ＋/✓ mark and, like a Companies
   row, toggles on a click of inert cell space — the same SHORTLIST store, so a pick
   marked here appears under ✓ Shortlist on every tab. The shared #table-wrap handler
   in initEvents does the toggling for the mark (it fires first, same element); this
   block only keeps its own rows and button in step (mrmShortSync).

   UNITS. Every forward return here (tracking rows, outputs_history.forward) is a
   FRACTION — 0.25 is +25% — and so is any output column whose fmt is "pct".
   KEYS BEYOND MODELS_SCHEMA.md v1, all tolerated when absent: outputs.recommendations
   (falls back to outputs.rows) with row-level basket / name / sector, outputs.basket_k /
   n_basket / full_url, models[].tracking (rows carry name / sector / basket / rank), and
   forward.median_mfe / median_mae / hit150_ever. */
function mrmOutDefaults() {
  return { q: '', wl: '', sector: '', market: '', val: 0, short: false,
           screen: false, basis: '12m', floor: false, basket: false,
           face: 'model', vintage: 'all', verdict: '',
           sortRec: null, sortFace: null, sortTrk: null };
}
function mrmOutRecs(o) {
  return Array.isArray(o.recommendations) ? o.recommendations : Array.isArray(o.rows) ? o.rows : null;
}
function mrmOutCols(cols, rows) {
  return Array.isArray(cols) && cols.length ? cols.filter(c => c && c.key)
    : Object.keys((rows && rows[0]) || {}).map(k => ({ key: k }));
}
/* K of the core basket: the engine's basket_k, else n_basket, else the rows flagged */
function mrmBasketK(o) {
  if (!isNil(o.basket_k)) return o.basket_k;
  if (!isNil(o.n_basket)) return o.n_basket;
  return (mrmOutRecs(o) || []).filter(r => r && r.basket === true).length || null;
}
/* symbol → the richest row known for it: its recommendation, else a tracking row. Both
   carry name / sector at row level (engine 2026-09-02), so the toolbar's sector filter
   and the name under a symbol read straight off them. Cached on the model. */
function mrmSymInfo(m) {
  if (m._symInfo) return m._symInfo;
  const map = new Map();
  for (const rows of [mrmOutRecs(m.outputs || {}), m.tracking]) {
    if (!Array.isArray(rows)) continue;
    for (const r of rows) if (r && r.symbol && !map.has(String(r.symbol))) map.set(String(r.symbol), r);
  }
  m._symInfo = map;
  return map;
}
function mrmOutCtx(m, r) {
  const info = mrmSymInfo(m).get(String(r.symbol)) || {};
  const pick = k => (r[k] !== undefined && r[k] !== null) ? r[k] : info[k];
  return { name: pick('name'), sector: pick('sector'), dvol_m: pick('dvol_m'), liq_ok: pick('liq_ok'),
           screen: pick('screen'), avg_val20: pick('avg_val20') };
}
/* true / false / null (= the row says nothing about liquidity, so it is not filtered) */
function mrmOutFloorOk(c) {
  if (c.liq_ok === true) return true;
  if (typeof c.dvol_m === 'number') return c.dvol_m >= MRM_MODEL_FLOOR_M;
  return c.liq_ok === undefined ? null : false;
}
function mrmOutFilter(m, rows, opts = {}) {
  const f = MRM.out;
  const q = f.q.trim().toLowerCase();
  const wlSet = (f.wl && WL) ? wlFilterSet(f.wl) : null;
  const regions = (WL && WL.regions) || null;
  const shortOn = f.short && SHORTLIST.size > 0;
  return rows.filter(r => {
    if (!r) return false;
    const sym = String(r.symbol || '');
    const c = mrmOutCtx(m, r);
    if (shortOn && !SHORTLIST.has(sym)) return false;
    if (wlSet && !wlSet.has(sym)) return false;
    if (q && !sym.toLowerCase().includes(q) && !String(c.name || '').toLowerCase().includes(q)) return false;
    if (f.sector && c.sector !== f.sector) return false;
    if (f.market && regions && regions[sym] !== f.market) return false;
    if (f.val > 0) {
      const v = typeof c.avg_val20 === 'number' ? c.avg_val20 : typeof c.dvol_m === 'number' ? c.dvol_m * 1e6 : null;
      if (v === null || v < f.val) return false;
    }
    if (f.basket && !opts.skipBasket && r.basket !== true) return false;
    if (f.screen && !opts.skipScreen && c.screen !== undefined && c.screen !== true) return false;
    if (f.floor && !opts.skipFloor && mrmOutFloorOk(c) === false) return false;
    if (opts.vintage && opts.vintage !== 'all' && String(r.vintage || '') !== opts.vintage) return false;
    if (opts.verdict && String(r.verdict || '') !== opts.verdict) return false;
    return true;
  });
}
function mrmOutSorted(rows, sort, natural) {
  const out = rows.slice();
  if (!sort) { if (natural) out.sort(natural); return out; }
  const sgn = sort.dir === 'desc' ? -1 : 1;
  const val = v => typeof v === 'boolean' ? (v ? 1 : 0) : v;
  out.sort((a, b) => {
    const x = val(a[sort.key]), y = val(b[sort.key]);
    const xn = isNil(x) || x === '', yn = isNil(y) || y === '';
    if (xn && yn) return 0;
    if (xn) return 1;                       // blanks last either way
    if (yn) return -1;
    if (typeof x === 'number' && typeof y === 'number') return (x - y) * sgn;
    return String(x).localeCompare(String(y), undefined, { numeric: true }) * sgn;
  });
  return out;
}
function mrmOutNum(v) { return typeof v === 'number' && isFinite(v) ? v : Infinity; }
/* the engine's order under the chosen ranking basis: rank (12m) or rank6 / 6m score */
function mrmOutNatural(hasRank6) {
  if (MRM.out.basis === '6m') {
    return hasRank6 ? (a, b) => mrmOutNum(a.rank6) - mrmOutNum(b.rank6)
      : (a, b) => (typeof b.s50_6m_raw === 'number' ? b.s50_6m_raw : -Infinity) - (typeof a.s50_6m_raw === 'number' ? a.s50_6m_raw : -Infinity);
  }
  return (a, b) => mrmOutNum(a.rank) - mrmOutNum(b.rank);
}
function mrmOutBasisLabel(o) {
  return MRM.out.basis === '6m' ? '<code>s50_6m_raw</code> (6-month)'
    : `<code>${esc(o.ranking_column || 'score')}</code> (12-month)`;
}
function mrmOutChip(id) {
  const f = MRM.out;
  if (id === 'screen') f.screen = !f.screen;
  else if (id === 'floor') f.floor = !f.floor;
  else if (id === 'basket') f.basket = !f.basket;
  else if (id.startsWith('basis:')) f.basis = id.slice(6) === '6m' ? '6m' : '12m';
  mrmRefreshOutputs();
}

/* ---- toolbar ---- */
/* chip counts under every other filter, plus whether the two pass/fail chips can change
   anything: a chip that cannot exclude a single row is noise and is not drawn */
function mrmOutChipCounts(m, o) {
  const base = mrmOutRecs(o) || [];
  let screen = 0, floor = 0, basket = 0, screenFail = false, floorFail = false;
  for (const r of base) {
    const c = mrmOutCtx(m, r);
    if (c.screen === false) screenFail = true;
    if (mrmOutFloorOk(c) === false) floorFail = true;
  }
  for (const r of mrmOutFilter(m, base, { skipScreen: true, skipFloor: true, skipBasket: true })) {
    const c = mrmOutCtx(m, r);
    if (c.screen === true) screen++;
    if (mrmOutFloorOk(c) === true) floor++;
    if (r.basket === true) basket++;
  }
  return { screen, floor, basket, screenFail, floorFail };
}
function mrmOutToolbarHtml(m, o) {
  const f = MRM.out;
  const base = mrmOutRecs(o) || [];
  const sectors = [...new Set(base.map(r => r && r.sector).filter(s => !isNil(s) && s !== ''))].sort();
  const regions = (WL && WL.regions) || {};
  const markets = [...new Set(base.map(r => r && regions[String(r.symbol)]).filter(Boolean))].sort();
  if (f.sector && !sectors.includes(f.sector)) f.sector = '';
  if (f.market && !markets.includes(f.market)) f.market = '';
  const opt = (v, label, cur) => `<option value="${esc(v)}"${String(v) === String(cur) ? ' selected' : ''}>${esc(label)}</option>`;
  const chip = (id, label, n, on, tip) =>
    `<button type="button" class="qchip${on ? ' active' : ''}" data-mrm-ochip="${id}" title="${esc(tip)}">${esc(label)}${isNil(n) ? '' : ` <b>${fmtInt(n)}</b>`}</button>`;
  const cnt = mrmOutChipCounts(m, o);
  const k = mrmBasketK(o);
  const n = SHORTLIST.size;
  return `<div class="controls mrm-otb" id="mrm-otb">` +
    `<input type="search" id="mrm-oq" placeholder="Search symbol / name…" value="${esc(f.q)}" autocomplete="off">` +
    (WL && WL.lists ? `<button type="button" id="mrm-wl" class="wl-pick" title="Filter to a watchlist, index, or country — indices are nested under their country">${esc(wlLabel(wlValidVal(f.wl), 'All watchlists'))}</button>` : '') +
    (sectors.length > 1 ? `<select id="mrm-osector" title="Filter by GICS sector">${opt('', 'All sectors', f.sector)}${sectors.map(s => opt(s, s, f.sector)).join('')}</select>` : '') +
    (markets.length > 1 ? `<select id="mrm-omarket" title="Filter by market">${opt('', 'All markets', f.market)}${markets.map(s => opt(s, s, f.market)).join('')}</select>` : '') +
    `<select id="mrm-oval" title="Minimum average daily dollar value traded — the same rungs as the scanner toolbar. The model's own floor is $10M/day.">${MRM_VAL_OPTS.map(([v, l]) => opt(v, l, f.val)).join('')}</select>` +
    `<button type="button" id="mrm-oshort" class="${f.short && n ? 'active-btn' : ''}${n ? '' : ' mrm-dim'}" title="Show only the names on the shortlist — the same list every tab filters on with ✓ Shortlist. Mark a pick with its ＋ or by clicking its row.">✓ Shortlist${n ? ` (${n})` : ''}</button>` +
    `<button type="button" id="mrm-oshortclear" class="${n ? '' : 'hidden'}" title="Clear the shortlist — on every tab, since they share it">✕</button>` +
    `<div class="qchips">` +
    (k ? chip('basket', `Top-${fmtInt(k)} basket`, cnt.basket, f.basket, `The core basket: the first ${fmtInt(k)} names by score on the snapshot date — the basket size the validation tested, so the out-of-time numbers belong to these rows. Filters the picks and the tracking below.`) : '') +
    (cnt.screenFail ? chip('screen', 'Screen passed', cnt.screen, f.screen, 'Only the names that cleared the model\'s screen on the snapshot date') : '') +
    chip('basis:12m', 'Rank 12m', null, f.basis === '12m', 'Order the picks by the 12-month score — the model\'s primary ranking') +
    chip('basis:6m', 'Rank 6m', null, f.basis === '6m', 'Order the picks by the 6-month score') +
    (cnt.floorFail ? chip('floor', '≥ $10M/day floor', cnt.floor, f.floor, 'The model\'s own liquidity screen: at least $10M traded per day') : '') +
    `</div>` +
    `<button type="button" id="mrm-oreset" title="Clear every filter on this view">Reset</button>` +
    `</div>`;
}
/* the toolbar is never rebuilt on a filter change (the search box would lose focus);
   its chip counts, active states and labels are patched in place instead */
function mrmSyncOutToolbar(m, o) {
  const tb = document.getElementById('mrm-otb');
  if (!tb) return;
  const f = MRM.out, cnt = mrmOutChipCounts(m, o);
  const set = (id, on, n) => {
    const b = tb.querySelector(`[data-mrm-ochip="${id}"]`);
    if (!b) return;
    b.classList.toggle('active', on);
    const bb = b.querySelector('b');
    if (bb && !isNil(n)) bb.textContent = fmtInt(n);
  };
  set('screen', f.screen, cnt.screen); set('floor', f.floor, cnt.floor); set('basket', f.basket, cnt.basket);
  set('basis:12m', f.basis === '12m'); set('basis:6m', f.basis === '6m');
  const wl = tb.querySelector('#mrm-wl');
  if (wl) wl.textContent = wlLabel(wlValidVal(f.wl), 'All watchlists');
  mrmSyncShortBtn(tb);
}
/* ✓ Shortlist and its ✕ follow the shared store — after a mark here or on any other tab */
function mrmSyncShortBtn(tb) {
  tb = tb || document.getElementById('mrm-otb');
  if (!tb) return;
  const n = SHORTLIST.size;
  const sh = tb.querySelector('#mrm-oshort'), x = tb.querySelector('#mrm-oshortclear');
  if (sh) {
    sh.textContent = n ? `✓ Shortlist (${n})` : '✓ Shortlist';
    sh.classList.toggle('mrm-dim', !n);
    sh.classList.toggle('active-btn', MRM.out.short && n > 0);
  }
  if (x) x.classList.toggle('hidden', !n);
}
/* after a mark: every mark and row for that symbol follows the store. The row SET only
   changes while ✓ Shortlist is on, and only then is the section repainted — otherwise
   the row keeps its place and just lights up, exactly as on the scanners. */
function mrmShortSync(sym) {
  const on = SHORTLIST.has(sym);
  const wrap = $('table-wrap');
  wrap.querySelectorAll('.sl-mark').forEach(x => {
    if (x.dataset.sym === sym) { x.classList.toggle('on', on); x.textContent = on ? '✓' : '＋'; }
  });
  wrap.querySelectorAll('tr[data-mrm-pick]').forEach(tr => {
    if (tr.dataset.mrmPick === sym) tr.classList.toggle('row-marked', on);
  });
  if (MRM.out.short) mrmRefreshOutputs(); else mrmSyncShortBtn();
}

/* ---- generic output table (the model's own columns) ---- */
function mrmOutTableHtml(m, o, tab, cols, rows, sort, empty) {
  const numCols = new Set();
  const probe = rows.slice(0, 300);
  for (const c of cols) if (probe.some(r => typeof r[c.key] === 'number')) numCols.add(c.key);
  const th = cols.map(c => {
    const on = sort && sort.key === c.key;
    const label = c.label || (c.key === 'symbol' ? 'Symbol' : c.key === 'rank' ? '#' : mrmLabel(c.key));
    return `<th data-mrm-osort="${esc(c.key)}" data-mrm-otab="${tab}" class="${on ? 'sorted' : ''}${numCols.has(c.key) ? ' num' : ''}${c.key === 'thesis' ? ' mrm-th-wide' : ''}"` +
      ` title="${esc(c.tip || 'Sort by ' + label)}">${esc(label)}${on ? `<span class="arrow">${sort.dir === 'asc' ? '▲' : '▼'}</span>` : ''}</th>`;
  }).join('');
  const hasName = cols.some(c => c.key === 'name');
  const info = mrmSymInfo(m);
  const cell = (r, c) => {
    const v = r[c.key];
    if (c.key === 'symbol') return mrmPickCell(r, o, hasName ? '' : (r.name || (info.get(String(v)) || {}).name || ''));
    if (c.key === 'name') return `<td class="mrm-nm" title="${esc(v || '')}">${isNil(v) || v === '' ? '<span class="muted">—</span>' : esc(v)}</td>`;
    if (c.key === 'tier' && !isNil(v)) {
      const t = String(v).toUpperCase();
      const cls = t === 'A' || t === '1' ? 'chip-green' : t === 'B' || t === '2' ? 'chip-blue' : t === 'C' || t === '3' ? 'chip-amber' : 'chip-grey';
      return `<td><span class="chip ${cls}">${esc(v)}</span></td>`;
    }
    if (c.key === 'thesis' || c.key === 'why' || c.key === 'note') return `<td class="mrm-wrap mrm-thesis">${isNil(v) || v === '' ? '<span class="muted">—</span>' : esc(v)}</td>`;
    if (c.key === 'flags' && v) return `<td>${String(v).split(/[,;|]\s*/).filter(Boolean).map(x => `<span class="chip chip-grey">${esc(x)}</span>`).join(' ')}</td>`;
    return `<td${numCols.has(c.key) ? ' class="num"' : ''}>${mrmFmtCol(v, c)}</td>`;
  };
  return `<div class="mrm-tw"><table class="scanner mrm-t"><thead><tr>${th}</tr></thead><tbody>` +
    (rows.map(r => `<tr data-mrm-pick="${esc(r.symbol || '')}" class="${SHORTLIST.has(String(r.symbol)) ? 'row-marked' : ''}">${cols.map(c => cell(r, c)).join('')}</tr>`).join('') ||
      `<tr><td colspan="${cols.length}" class="hc-empty">${esc(empty || 'No rows match the filters.')}</td></tr>`) +
    `</tbody></table></div>`;
}

/* ---- faces: Companies' column sets over the same pick rows (2026-09-02) ----
   The owner tracks a model's picks the way he tracks any company — momentum,
   fundamentals, capital. Rather than restate those column sets here, the three faces
   reuse Companies' own definitions (TABS.rotation.perfColumns / rotFundCols /
   rotValCols) over Companies' own rows (rotation.json, with fundamentals.json /
   valuation.json folded in by the same mergeFundamentals / mergeValuation the tab
   uses), joined on symbol. The cell loop is the only thing restated — a dozen lines —
   because Companies renders it inside renderTable and does not export it. The files
   load on first use only (7–13MB each) and stay cached for the Companies tab. A pick
   below Companies' $300M floor has no row there and is listed under the table. */
const MRM_FACES = [
  ['model', 'Model', 'The model\'s own columns: rank, scores, probabilities, liquidity, thesis'],
  ['perf', 'Performance', 'Companies ▦ Performance columns — multi-horizon returns, RS, Mom Score — for these picks'],
  ['fund', 'Fundamentals', 'Companies ▦ Fundamentals columns — growth, margins, quality, value, shaded within sector — for these picks'],
  ['cap', 'Capital', 'Companies ◆ Capital columns — what the price assumes, ROIC vs WACC, credit — for these picks'],
];
function mrmFaceCols(face) {
  const all = face === 'cap' ? rotValCols() : face === 'fund' ? rotFundCols() : TABS.rotation.perfColumns;
  return applyTabGates(all, all.filter(c => !c.offByDefault), 'rotation');
}
/* rotation rows by symbol, once per envelope */
function mrmRotIndex(env) {
  if (!env._mrmIdx) {
    env._mrmIdx = new Map();
    for (const r of env.rows || []) if (r && r.symbol) env._mrmIdx.set(String(r.symbol), r);
  }
  return env._mrmIdx;
}
function mrmLater(fn) { return () => { if (state.tab === 'mrm') fn(); }; }
/* the Companies data a face needs: kicks off whatever is not loaded yet and says so */
function mrmFaceData(face) {
  const env = state.data.rotation;
  if (env === 'error') return { error: `${DATA_DIR}rotation.json failed to load — open the Companies tab to retry.` };
  if (env === undefined) { loadTab('rotation').then(mrmLater(mrmRefreshOutputs)); return { loading: 'Loading Companies rows…' }; }
  if (face === 'fund') {
    if (fundData === undefined) { loadFundamentals().then(mrmLater(mrmRefreshOutputs)); return { loading: 'Loading fundamentals…' }; }
    if (!fundData) return { error: 'Fundamentals not built yet — fundamentals.json is missing or invalid.' };
    mergeFundamentals(env);
  } else if (face === 'cap') {
    if (valData === undefined) { loadValuation().then(mrmLater(mrmRefreshOutputs)); return { loading: 'Loading capital metrics…' }; }
    if (!valData) return { error: 'Capital metrics not built yet — valuation.json is missing or invalid.' };
    mergeValuation(env);
  }
  return { env };
}
function mrmFaceTableHtml(m, o, recs) {
  const face = MRM.out.face;
  const d = mrmFaceData(face);
  if (d.loading) return `<div class="placeholder">${esc(d.loading)}</div>`;
  if (d.error) return `<div class="hc-empty">${esc(d.error)}</div>`;
  const idx = mrmRotIndex(d.env);
  const cols = mrmFaceCols(face);
  const hasName = cols.some(c => c.key === 'name');
  const pairs = [], missing = [];
  for (const r of recs) {
    const row = idx.get(String(r.symbol));
    if (row) pairs.push([r, row]); else missing.push(String(r.symbol));
  }
  const sort = MRM.out.sortFace;
  const sortCol = sort && cols.find(c => c.key === sort.key);
  if (sortCol) pairs.sort((a, b) => compareVals(sortValOf(a[1], sortCol), sortValOf(b[1], sortCol), sort.dir));
  const th = cols.map(col => {
    const on = sortCol && sortCol.key === col.key;
    const cls = [col.num ? 'num' : '', on ? 'sorted' : '', col.hideNarrow ? 'col-hide-narrow' : '',
                 col.gate ? `gate-start gate-${col.gate}` : ''].filter(Boolean).join(' ');
    const band = col.gate ? `<span class="gate-tag" data-tip="${esc(GATE_TIP[col.gate] || col.gateLabel || '')}">${esc(col.gateLabel || '')}</span>` : '';
    return `<th data-mrm-osort="${esc(col.key)}" data-mrm-otab="face" class="${cls}" title="${esc(tipShort(col.tip || col.label))}">` +
      `${band}${esc(col.label)}${on ? `<span class="arrow">${sort.dir === 'asc' ? '▲' : '▼'}</span>` : ''}</th>`;
  }).join('');
  const td = (col, r, row) => {
    if (col.key === 'symbol') return mrmPickCell(r, o, hasName ? '' : (row.name || r.name || ''));
    const v = row[col.key];
    let html = col.render ? col.render(v, row) : (isNil(v) ? '—' : esc(v));
    const style = col.heat ? heatStyle(v, col.heat[0], col.heat[1]) : col.heatPct ? heatStyle(row[col.heatPct], 50, 50) : '';
    if (col.clip && html !== '') html = `<span class="clip" title="${esc(isNil(v) ? '' : v)}">${html}</span>`;
    const cls = [col.num ? 'num' : '', col.tdClass || '', col.hideNarrow ? 'col-hide-narrow' : '',
                 col.gate ? `gate-start gate-${col.gate}` : '',
                 col.cellClass ? (col.cellClass(v, row) || '') : ''].filter(Boolean).join(' ');
    return `<td class="${cls}"${style ? ` style="${style}"` : ''}>${html}</td>`;
  };
  const trs = pairs.map(([r, row]) =>
    `<tr data-mrm-pick="${esc(r.symbol)}" class="${SHORTLIST.has(String(r.symbol)) ? 'row-marked' : ''}">${cols.map(col => td(col, r, row)).join('')}</tr>`).join('');
  const note = missing.length
    ? `<div class="mrm-count"><span class="muted">${fmtInt(missing.length)} pick${missing.length === 1 ? '' : 's'} not on the Companies tape (below its $300M floor, or not scanned yet): </span>${missing.map(s => mrmSymCell(s)).join(' ')}</div>` : '';
  return `<div class="mrm-tw"><table class="scanner mrm-t mrm-face"><thead><tr>${th}</tr></thead><tbody>` +
    (trs || `<tr><td colspan="${cols.length}" class="hc-empty">No picks match the filters.</td></tr>`) +
    `</tbody></table></div>` + note;
}
function mrmFaceBarHtml(m, o) {
  const pills = MRM_FACES.map(([k, label, tip]) =>
    `<button type="button" class="mrm-pill mrm-pill-sm${MRM.out.face === k ? ' active' : ''}" data-mrm-face="${k}" title="${esc(tip)}">${esc(label)}</button>`).join('');
  const list = mrmWlName(m, MRM.out.basket ? 'basket' : 'picks');
  const have = !!(WL && WL.lists && WL.lists[list]);
  const go = [['perf', 'Performance'], ['fund', 'Fundamentals'], ['cap', 'Capital']].map(([k, label]) =>
    `<button type="button" class="mrm-btn mrm-btn-ghost mrm-btn-sm" data-mrm-cos="${k}" title="Open the Companies tab on its ${label} face, cut to the watchlist “${esc(list)}” with the $50M/day gate lifted — leaderboard, column filters, chart and all">${esc(label)}</button>`).join('');
  return `<div class="mrm-facebar"><span class="mrm-colsets" title="Columns over these picks">${pills}</span>` +
    `<span class="mrm-open"><span class="muted">in Companies ↗</span>${go}` +
    `<span class="muted mrm-open-list" title="${esc(have ? 'The picks are a watchlist in every tab\'s picker — Companies, Moving Averages, Swing, Highs & Lows, Patterns, Volume Climax, Options' : 'The watchlist appears once watchlists.json has loaded')}">via “${esc(list)}”</span></span></div>`;
}

/* ---- section: top recommendations ---- */
function mrmFullUrl(m, o) {
  if (o.full_url) return o.full_url;
  const gh = m.links && m.links.github;
  return gh ? String(gh).replace(/\/+$/, '') + '/blob/main/results/scores_today_v3.csv' : '';
}
function mrmFullNoteHtml(m, o) {
  const url = mrmFullUrl(m, o);
  const n = isNil(o.universe_scored) ? '' : ` (${fmtInt(o.universe_scored)} names)`;
  return `<div class="mrm-fullnote muted">Picks only on the site · ` +
    (url ? `<a class="mrm-gh" href="${esc(url)}" target="_blank" rel="noopener">Full scored universe${esc(n)} on GitHub ↗</a>`
         : `the full scored universe${esc(n)} stays in the model repo`) + `</div>`;
}
function mrmRecsHtml(m, o) {
  const recs = mrmOutRecs(o);
  if (!recs) return `<section class="mrm-card mrm-out-sec"><div class="hc-head">Top recommendations</div><div class="hc-empty">No recommendation rows in the feed.</div>${mrmFullNoteHtml(m, o)}</section>`;
  const all = mrmOutCols(o.columns, recs);
  /* the badge in the Symbol cell carries `basket`, and on a picks-only page every row
     passed the screen — neither earns a column of its own */
  const cols = all.filter(c => c.key !== 'basket' && !(c.key === 'screen' && recs.every(r => !r || r.screen !== false)));
  const shown = mrmOutSorted(mrmOutFilter(m, recs), MRM.out.sortRec, mrmOutNatural(recs.some(r => r && typeof r.rank6 === 'number')));
  const nPass = isNil(o.n_screened) ? recs.length : o.n_screened;
  const k = mrmBasketK(o);
  const nBasket = isNil(o.n_basket) ? recs.filter(r => r && r.basket === true).length : o.n_basket;
  const table = MRM.out.face === 'model' ? mrmOutTableHtml(m, o, 'rec', cols, shown, MRM.out.sortRec) : mrmFaceTableHtml(m, o, shown);
  return `<section class="mrm-card mrm-out-sec"><div class="hc-head">Top recommendations` +
    ` <span class="hc-count">${fmtInt(shown.length)} of ${fmtInt(recs.length)} shown</span>` +
    `<span class="muted mrm-head-meta"><b>${fmtInt(nPass)}</b> passed screen` +
    (nBasket ? ` · <b>${fmtInt(nBasket)}</b>-name core basket <span title="K = ${fmtInt(k || nBasket)}: the basket size the validation tested — the top ${fmtInt(k || nBasket)} by score held equal-weight is the configuration the out-of-time numbers were measured on">(validated K)</span>` : '') +
    ` · as of <b>${esc(dayOf(o.as_of) || o.as_of || '—')}</b> · ranked by ${mrmOutBasisLabel(o)}` +
    (isNil(o.universe_scored) ? '' : ` · of <b>${fmtInt(o.universe_scored)}</b> scored`) + `</span>` +
    `<span class="info" data-tip="The names that cleared the model's screen on the snapshot date, in the model's own rank order — switch the Rank chip to re-order on the 6-month score, the Top-K chip to keep only the core basket. Model / Performance / Fundamentals / Capital swap the columns for Companies' own; the buttons on the right open Companies itself on these picks. ＋ or a click on the row shortlists a pick; click the symbol to open it in Companies.">ⓘ</span></div>` +
    mrmFaceBarHtml(m, o) + table + mrmFullNoteHtml(m, o) + `</section>`;
}

/* ---- section: tracking (IBD-style) ---- */
function mrmVerdictCls(v) {
  const s = String(v || '').toLowerCase();
  if (/moonshot|150/.test(s)) return 'chip-green';
  if (/hit/.test(s)) return 'mrm-chip-teal';
  if (/underwater|fail|stop/.test(s)) return 'chip-red';
  return 'chip-grey';                       // working, or anything unrecognised
}
function mrmVerdictRank(v) {
  const s = String(v || '').toLowerCase();
  return /moonshot/.test(s) ? 0 : /100/.test(s) ? 1 : /50/.test(s) ? 2 : /working/.test(s) ? 3 : /underwater/.test(s) ? 4 : 5;
}
function mrmStateNowCls(s) {
  const t = String(s || '');
  if (/150/.test(t) || /^\+100/.test(t)) return 'chip-green';
  if (/^\+50/.test(t)) return 'mrm-chip-teal';
  if (/^0/.test(t)) return 'chip-grey';
  if (/^-25/.test(t)) return 'chip-amber';
  if (/^</.test(t)) return 'chip-red';
  return 'chip-grey';
}
function mrmVerdictTip(r) {
  const bits = [];
  if (r.hit150_ever) bits.push('touched +150% (the model\'s target) at some point');
  else if (r.hit50_ever) bits.push('touched +50% at some point');
  if (typeof r.mfe_pct === 'number') bits.push(`best ${fmtSignedPct(r.mfe_pct * 100)}${r.hi_since_date ? ' on ' + r.hi_since_date : ''}`);
  if (typeof r.mae_pct === 'number') bits.push(`worst ${fmtSignedPct(r.mae_pct * 100)}${r.lo_since_date ? ' on ' + r.lo_since_date : ''}`);
  if (typeof r.ret_now === 'number') bits.push(`now ${fmtSignedPct(r.ret_now * 100)}`);
  return bits.join(' · ');
}
function mrmHeatPct(v, span) { return typeof v === 'number' ? heatStyle(v * 100, 0, span) : ''; }

function mrmScoreboardHtml(hist) {
  if (!hist.length) return '<div class="hc-empty">No vintages recorded yet.</div>';
  const fr = h => (h && h.forward) || {};
  const ex = (a, b) => (isNil(a) || isNil(b)) ? '<span class="muted">—</span>' : mrmFracPct(a - b);
  const H = [
    ['Vintage', 'Scoring date — click the row to filter the pick table below to this vintage'],
    ['Ver', 'Model version that produced the list'],
    ['Picks', 'Names published on that date', 1],
    ['Days', 'Calendar days from the snapshot to the latest close', 1],
    ['Mean', 'Mean pick return since the snapshot close', 1],
    ['Median', 'Median pick return', 1],
    ['Med MFE', 'Median of each pick\'s best excursion from entry', 1],
    ['Med MAE', 'Median of each pick\'s worst excursion from entry', 1],
    ['Hit 50%', 'Share of picks up at least 50% now', 1],
    ['Hit 100%', 'Share of picks up at least 100% now', 1],
    ['Hit 150%', 'Share of picks up at least 150% now', 1],
    ['150 ever', 'Share of picks that touched +150% at any point since entry — the model\'s target', 1],
    ['% neg', 'Share of picks below their entry close', 1],
    ['SPY', 'SPY over the identical window', 1],
    ['vs SPY', 'Mean pick return minus SPY', 1],
    ['EW univ', 'Equal-weight return of the whole scored universe over the same window', 1],
    ['vs EW', 'Mean pick return minus the equal-weight universe', 1],
    ['Picks', 'The published list — hover +N for the rest'],
  ];
  const th = H.map(([l, tip, num]) => `<th${num ? ' class="num"' : ''} title="${esc(tip)}">${esc(l)}</th>`).join('');
  const trs = hist.map(h => {
    const f = fr(h);
    const v = dayOf(h.date) || String(h.date || '');
    const picks = Array.isArray(h.picks) ? h.picks : [];
    const bw = (f.best || f.worst) ? ` title="${esc('best: ' + (f.best || []).map(x => `${x[0]} ${fmtSignedPct(x[1] * 100)}`).join(', ') + '\nworst: ' + (f.worst || []).map(x => `${x[0]} ${fmtSignedPct(x[1] * 100)}`).join(', '))}"` : '';
    const young = !isNil(f.days) && f.days < 20
      ? ` <span class="ibd-prov" data-tip="Only ${fmtInt(f.days)} days old — the model's horizon is 6–12 months, so nothing on this row is a finding yet">young</span>` : '';
    return `<tr data-mrm-ovin="${esc(v)}" class="${MRM.out.vintage === v ? 'row-marked' : ''}"${bw}>` +
      `<td><b>${esc(v || '—')}</b>${young}</td><td>${esc(h.version || '—')}</td>` +
      `<td class="num">${fmtInt(isNil(h.n) ? picks.length : h.n)}</td><td class="num">${isNil(f.days) ? '—' : fmtInt(f.days)}</td>` +
      `<td class="num">${mrmFracPct(f.mean_ret)}</td><td class="num">${mrmFracPct(f.median_ret)}</td>` +
      `<td class="num">${mrmFracPct(f.median_mfe)}</td><td class="num">${mrmFracPct(f.median_mae)}</td>` +
      `<td class="num">${mrmFracPct(f.hit50, false)}</td><td class="num">${mrmFracPct(f.hit100, false)}</td><td class="num">${mrmFracPct(f.hit150, false)}</td>` +
      `<td class="num">${mrmFracPct(f.hit150_ever, false)}</td><td class="num">${mrmFracPct(f.pct_negative, false)}</td>` +
      `<td class="num">${mrmFracPct(f.spy_ret)}</td><td class="num">${ex(f.mean_ret, f.spy_ret)}</td>` +
      `<td class="num">${mrmFracPct(f.ew_universe_ret)}</td><td class="num">${ex(f.mean_ret, f.ew_universe_ret)}</td>` +
      `<td class="mrm-picks">${picks.slice(0, 12).map(s => mrmSymCell(s)).join(' ')}${picks.length > 12 ? ` <span class="muted" title="${esc(picks.join(', '))}">+${picks.length - 12}</span>` : ''}</td></tr>`;
  }).join('');
  return `<div class="mrm-block-h">Vintage scoreboard <span class="muted">— one row per scoring date, scored forward to the latest close</span></div>` +
    `<div class="mrm-tw"><table class="scanner mrm-t"><thead><tr>${th}</tr></thead><tbody>${trs}</tbody></table></div>`;
}
function mrmTrkTableHtml(m, o, rows) {
  const sort = MRM.out.sortTrk;
  const info = mrmSymInfo(m);
  const th = MRM_TRK_COLS.map(([k, label, num, tip]) => {
    const on = sort && sort.key === k;
    return `<th data-mrm-osort="${k}" data-mrm-otab="trk" class="${on ? 'sorted' : ''}${num ? ' num' : ''}${k === 'thesis' ? ' mrm-th-wide' : ''}" title="${esc(tip)}">${esc(label)}${on ? `<span class="arrow">${sort.dir === 'asc' ? '▲' : '▼'}</span>` : ''}</th>`;
  }).join('');
  const pctTd = (v, span, title) => `<td class="num" style="${mrmHeatPct(v, span)}"${title ? ` title="${esc(title)}"` : ''}>${mrmFracPct(v)}</td>`;
  const trs = rows.map(r => {
    const sym = String(r.symbol || '');
    return `<tr data-mrm-pick="${esc(sym)}" class="${SHORTLIST.has(sym) ? 'row-marked' : ''}">` +
      mrmPickCell(r, o, r.name || (info.get(sym) || {}).name || '') +
      `<td class="num">${isNil(r.rank) ? '<span class="muted">—</span>' : fmtInt(r.rank)}</td>` +
      `<td class="mrm-symtd"><b>${esc(r.vintage || '—')}</b>${r.version ? ` <span class="chip chip-grey">${esc(r.version)}</span>` : ''}</td>` +
      `<td class="num" title="entry ${esc(r.entry_date || '—')}">${isNil(r.entry_close) ? '—' : fmtNum(r.entry_close, 2)}</td>` +
      `<td class="num" title="last close ${esc(r.last_date || '—')}">${isNil(r.close) ? '—' : fmtNum(r.close, 2)}</td>` +
      pctTd(r.ret_now, 50) +
      pctTd(r.mfe_pct, 50, r.hi_since_date ? `high on ${r.hi_since_date}` : '') +
      pctTd(r.mae_pct, 50, r.lo_since_date ? `low on ${r.lo_since_date}` : '') +
      pctTd(r.alpha_now, 30, `SPY ${isNil(r.spy_ret) ? 'n/a' : fmtSignedPct(r.spy_ret * 100)} over the same window`) +
      `<td class="num"${isNil(r.sessions_since) ? '' : ` title="${fmtInt(r.sessions_since)} trading sessions"`}>${isNil(r.days_since) ? '—' : fmtInt(r.days_since)}</td>` +
      `<td>${isNil(r.state_now) ? '<span class="muted">—</span>' : `<span class="chip ${mrmStateNowCls(r.state_now)}">${esc(r.state_now)}</span>`}</td>` +
      `<td>${isNil(r.verdict) ? '<span class="muted">—</span>' : `<span class="chip ${mrmVerdictCls(r.verdict)}" title="${esc(mrmVerdictTip(r))}">${esc(r.verdict)}</span>`}</td>` +
      `<td class="mrm-wrap mrm-thesis">${r.thesis ? esc(r.thesis) : '<span class="muted">—</span>'}</td>` +
      `</tr>`;
  }).join('');
  return `<div class="mrm-tw"><table class="scanner mrm-t"><thead><tr>${th}</tr></thead><tbody>` +
    (trs || `<tr><td colspan="${MRM_TRK_COLS.length}" class="hc-empty">No picks match the filters.</td></tr>`) + `</tbody></table></div>`;
}
function mrmTrackingHtml(m) {
  const hist = Array.isArray(m.outputs_history)
    ? m.outputs_history.slice().sort((a, b) => String(b.date || '').localeCompare(String(a.date || ''))) : [];
  const trk = Array.isArray(m.tracking) ? m.tracking : [];
  if (!hist.length && !trk.length) return '';
  const vintages = [...new Set(hist.map(h => dayOf(h.date) || String(h.date || ''))
    .concat(trk.map(r => String(r.vintage || ''))).filter(Boolean))].sort().reverse();
  if (MRM.out.vintage !== 'all' && !vintages.includes(MRM.out.vintage)) MRM.out.vintage = 'all';
  let html = `<section class="mrm-card mrm-out-sec mrm-track"><div class="hc-head">Tracking <span class="hc-count">IBD-style</span>` +
    `<span class="muted mrm-head-meta"><b>${fmtInt(vintages.length)}</b> vintage${vintages.length === 1 ? '' : 's'} · <b>${fmtInt(trk.length)}</b> pick rows</span>` +
    `<span class="info" data-tip="Every scoring date's pick list, scored forward from that date's close to the latest close — the treatment the IBD tabs give an external call. Hit 50/100/150 = share of picks up at least that much NOW; 150 ever = share that touched +150% at any point (the model's target). vs SPY / vs EW = mean pick return minus the benchmark over the identical window. Returns are the stock's own, never sign-flipped. Young vintages say nothing yet — the model's horizon is months, not days.">ⓘ</span></div>` +
    mrmScoreboardHtml(hist);
  const inVin = MRM.out.vintage === 'all' ? trk : trk.filter(r => String(r.vintage || '') === MRM.out.vintage);
  const vCounts = {};
  for (const r of inVin) { const k = String(r.verdict || '—'); vCounts[k] = (vCounts[k] || 0) + 1; }
  const pill = (v, label, n) =>
    `<button type="button" class="mrm-pill mrm-pill-sm${MRM.out.vintage === v ? ' active' : ''}" data-mrm-ovin="${esc(v)}">${esc(label)} <b>${fmtInt(n)}</b></button>`;
  html += `<div class="mrm-vinbar"><span class="muted">Vintage:</span>${pill('all', 'All', trk.length)}` +
    vintages.map(v => pill(v, v, trk.filter(r => String(r.vintage || '') === v).length)).join('') +
    `<span class="mrm-vchips">` + Object.keys(vCounts).sort((a, b) => mrmVerdictRank(a) - mrmVerdictRank(b)).map(k =>
      `<button type="button" class="chip ${mrmVerdictCls(k)} mrm-vchip${MRM.out.verdict === k ? ' mrm-vchip-on' : ''}" data-mrm-overdict="${esc(k)}" title="Click to show only these picks">${esc(k)} <b>${fmtInt(vCounts[k])}</b></button>`).join('') +
    `</span></div>`;
  if (!trk.length) {
    return html + `<div class="hc-empty">Per-pick tracking (<code>models[].tracking</code>) not provided by the engine yet — only the vintage scoreboard above.</div></section>`;
  }
  const rows = mrmOutSorted(mrmOutFilter(m, trk, { vintage: MRM.out.vintage, verdict: MRM.out.verdict }), MRM.out.sortTrk, null);
  return html + `<div class="mrm-count"><b>${fmtInt(rows.length)}</b> of ${fmtInt(trk.length)} pick rows` +
    `<span class="muted"> · toolbar filters apply · click a header to sort · ＋ or a row click shortlists</span></div>` + mrmTrkTableHtml(m, m.outputs || {}, rows) + `</section>`;
}

/* ---- page ---- */
function mrmOutBodyHtml(m) {
  const o = m.outputs || {};
  return mrmRecsHtml(m, o) + mrmTrackingHtml(m);
}
function mrmOutputsHtml(m) {
  const hist = Array.isArray(m.outputs_history) ? m.outputs_history : [];
  const trk = Array.isArray(m.tracking) ? m.tracking : [];
  if (!m.outputs && !hist.length && !trk.length) return mrmEmpty('Outputs');
  return mrmOutToolbarHtml(m, m.outputs || {}) + `<div id="mrm-out">${mrmOutBodyHtml(m)}</div>`;
}
/* filter / sort / face changes repaint the two sections only — never the toolbar */
function mrmRefreshOutputs() {
  const m = mrmModel(MRM.modelId);
  const el = document.getElementById('mrm-out');
  if (!m || !el || MRM.sub !== 'outputs') { render(); return; }
  el.innerHTML = mrmOutBodyHtml(m);
  mrmSyncOutToolbar(m, m.outputs || {});
  if (typeof sizeTable === 'function') sizeTable();
}

function mrmVersionsHtml(m) {
  const vs = Array.isArray(m.versions) ? m.versions.slice().reverse() : [];   // newest first
  if (!vs.length) return mrmEmpty('Version lineage');
  return `<section class="mrm-card"><div class="hc-head">Version lineage <span class="hc-count">${vs.length}</span></div><ol class="mrm-vers">` +
    vs.map(v => {
      const cur = v.v && v.v === m.version;
      const metrics = v.metrics && typeof v.metrics === 'object' && Object.keys(v.metrics).length ? mrmKv(v.metrics) : '<span class="muted">no metrics recorded</span>';
      return `<li class="mrm-ver${cur ? ' mrm-ver-cur' : ''}"><div class="mrm-ver-h"><span class="chip ${cur ? 'chip-green' : 'chip-grey'}">${esc(v.v || '?')}</span>` +
        `${cur ? '<span class="muted">current</span> · ' : ''}<span class="muted">${esc(dayOf(v.date) || v.date || '')}</span></div>` +
        `<div class="mrm-ver-s">${esc(v.summary || '')}</div>${metrics}</li>`;
    }).join('') + `</ol></section>`;
}

function mrmMonitoringHtml(m) {
  const mon = m.monitoring;
  if (!mon) return mrmEmpty('Monitoring');
  const series = Array.isArray(mon.series) ? mon.series : [];
  const psi = Array.isArray(mon.psi_alerts) ? mon.psi_alerts : [];
  let html = '';
  if (!isNil(mon.regime) && mon.regime !== '') {
    html += `<div class="mrm-regime">Regime gate: ${typeof mon.regime === 'object' ? mrmKv(mon.regime) : `<b>${esc(String(mon.regime))}</b>`}</div>`;
  }
  html += `<div class="mrm-charts">` + (series.length ? series.map(s =>
    `<section class="mrm-card"><div class="hc-head">${esc(s.name || 'series')}</div><div class="mrm-tw">${mrmSvgBars(s.points)}</div></section>`).join('')
    : '<div class="hc-empty">No monitoring series yet — they accrue as cohorts mature.</div>') + `</div>`;
  const psiChip = p => isNil(p) ? '<span class="muted">—</span>'
    : `<span class="chip ${p > 0.25 ? 'chip-red' : p > 0.1 ? 'chip-amber' : 'chip-green'}">${fmtNum(p, 2)}</span>`;
  html += `<section class="mrm-card"><div class="hc-head">PSI alerts <span class="hc-count">${psi.length}</span>` +
    `<span class="info" data-tip="Population Stability Index of today's scoring population against the development sample. Under 0.10 stable, 0.10–0.25 watch, over 0.25 the feature's distribution has shifted and the score should not be read at face value.">ⓘ</span></div>` +
    (psi.length ? `<table class="scanner mrm-t mrm-t-auto"><thead><tr><th>Feature</th><th class="num">PSI</th><th>Read</th></tr></thead><tbody>` +
      psi.slice().sort((a, b) => (Number(b.psi) || 0) - (Number(a.psi) || 0)).map(a =>
        `<tr><td><code>${esc(a.feature || '—')}</code></td><td class="num">${psiChip(Number(a.psi))}</td>` +
        `<td class="muted">${Number(a.psi) > 0.25 ? 'shifted — trigger' : Number(a.psi) > 0.1 ? 'watch' : 'stable'}${a.note ? ` · ${esc(a.note)}` : ''}</td></tr>`).join('') +
      `</tbody></table>` : '<div class="hc-empty">No PSI alerts.</div>') + `</section>`;
  return html;
}

/* ---------------- compare ---------------- */
function mrmCompareHtml() {
  const ms = MRM.compare.map(mrmModel).filter(Boolean);
  if (ms.length < 2) {
    return `<div class="placeholder"><b>Pick two to four models to compare.</b><br><br>Tick the boxes in the inventory table, then press Compare.` +
      (ms.length ? `<br><br>Ticked so far: ${ms.map(m => esc(m.id)).join(', ')}` : '') +
      `<br><br><button type="button" class="hc-go" data-mrm-view="inventory">← Inventory</button></div>`;
  }
  const row = (label, fn) => `<tr><th>${esc(label)}</th>${ms.map(m => `<td>${fn(m)}</td>`).join('')}</tr>`;
  const txt = v => isNil(v) || v === '' ? '<span class="muted">—</span>' : esc(String(v));
  const clip = (v, n = 260) => isNil(v) || v === '' ? '<span class="muted">—</span>'
    : `<span class="mrm-clip" title="${esc(String(v))}">${esc(String(v).length > n ? String(v).slice(0, n) + '…' : String(v))}</span>`;
  const heads = new Set();
  for (const m of ms) for (const h of ((m.development && m.development.performance && m.development.performance.headline) || [])) if (Array.isArray(h)) heads.add(String(h[0]));
  const headVal = (m, label) => {
    const h = ((m.development && m.development.performance && m.development.performance.headline) || []).find(x => Array.isArray(x) && String(x[0]) === label);
    return h ? `<b>${esc(String(h[1]))}</b>` : '<span class="muted">—</span>';
  };
  return `<div class="mrm-cmp-top"><button type="button" class="hc-go mrm-back" data-mrm-view="inventory">← Inventory</button>` +
    `<span class="muted">Side by side · ${ms.length} models</span> <button type="button" class="mrm-btn mrm-btn-ghost" data-mrm-cmpclear="1">clear selection</button></div>` +
    `<div class="mrm-tw"><table class="scanner mrm-t mrm-cmp"><thead><tr><th></th>${ms.map(m =>
      `<th><button type="button" class="mrm-cmp-h" data-mrm-open="${esc(m.id)}"><b>${esc(m.id)}</b> ${esc(m.name || '')}</button></th>`).join('')}</tr></thead><tbody>` +
    row('Tier', m => mrmTierBadge(m.tier)) +
    row('Materiality', m => `${txt(m.materiality && m.materiality.rating)}${m.materiality && m.materiality.rationale ? ` <span class="info" data-tip="${esc(m.materiality.rationale)}">ⓘ</span>` : ''}`) +
    row('Complexity', m => `${txt(m.complexity && m.complexity.rating)}${m.complexity && m.complexity.rationale ? ` <span class="info" data-tip="${esc(m.complexity.rationale)}">ⓘ</span>` : ''}`) +
    row('Status', m => mrmStatusChip(m.status)) +
    row('Version', m => `${txt(m.version)}${Array.isArray(m.versions) ? ` <span class="muted">(${m.versions.length} in lineage)</span>` : ''}`) +
    row('Category', m => txt(m.category)) +
    row('Asset class', m => txt(m.asset_class)) +
    row('Owner', m => txt(m.owner)) +
    row('Purpose', m => clip(m.development && m.development.purpose)) +
    row('Methodology', m => clip(m.development && m.development.methodology)) +
    row('Data sources', m => Array.isArray(m.data_sources) && m.data_sources.length
      ? `<ul class="mrm-ul">${m.data_sources.map(s => `<li>${esc(s.name || '')}${s.pit === true ? ' <span class="chip chip-green">PIT</span>' : s.pit === false ? ' <span class="chip chip-amber">not PIT</span>' : ''}</li>`).join('')}</ul>` : '<span class="muted">—</span>') +
    row('Feature count', m => txt(m.development && m.development.features && m.development.features.n)) +
    [...heads].map(label => row(label, m => headVal(m, label))).join('') +
    row('Validation rating', m => mrmRatingChip(m.validation && m.validation.rating)) +
    row('Validated', m => txt(m.validation && (dayOf(m.validation.date) || m.validation.date))) +
    row('Open observations', m => {
      const h = mrmOpenCount(m, 'high'), md = mrmOpenCount(m, 'medium'), l = mrmOpenCount(m, 'low');
      if (isNil(h) && isNil(md) && isNil(l)) return '<span class="muted">—</span>';
      return `<span class="chip ${h ? 'chip-red' : 'chip-grey'}">High ${isNil(h) ? '—' : h}</span> <span class="chip ${md ? 'chip-amber' : 'chip-grey'}">Med ${isNil(md) ? '—' : md}</span> <span class="chip chip-grey">Low ${isNil(l) ? '—' : l}</span>`;
    }) +
    row('Conditions', m => txt(m.validation && Array.isArray(m.validation.conditions) ? m.validation.conditions.length : null)) +
    row('Retrain cadence', m => { const c = mrmCad(m); return `${isNil(c.retrain_months) ? '—' : `every ${esc(c.retrain_months)}m`} · next ${mrmDateCell(c.next_retrain, mrmRetrainOverdue(m))}`; }) +
    row('Validation cadence', m => { const c = mrmCad(m); return `${isNil(c.revalidate_months) ? '—' : `every ${esc(c.revalidate_months)}m`} · next ${mrmDateCell(c.next_validation, mrmValOverdue(m))}`; }) +
    row('Monitoring', m => txt(mrmCad(m).monitor)) +
    row('PSI alerts', m => txt(m.monitoring && Array.isArray(m.monitoring.psi_alerts) ? m.monitoring.psi_alerts.length : null)) +
    row('Latest outputs', m => m.outputs ? `${esc(dayOf(m.outputs.as_of) || m.outputs.as_of || '—')} · ${fmtInt((mrmOutRecs(m.outputs) || []).length)} picks` +
      (isNil(m.outputs.universe_scored) ? '' : ` of ${fmtInt(m.outputs.universe_scored)} scored`) : '<span class="muted">—</span>') +
    row('Vintages tracked', m => txt(Array.isArray(m.outputs_history) ? m.outputs_history.length : null)) +
    row('Links', m => mrmLinkBtns(m.links) || '<span class="muted">—</span>') +
    `</tbody></table></div>`;
}

/* ---------------- policy ---------------- */
function mrmPolicyHtml() {
  const pol = mrmPolicy();
  const defs = pol.definitions || {};
  if (!Object.keys(pol).length) return mrmEmpty('Tiering policy');
  let html = `<div class="mrm-blocks">`;
  for (const [k, v] of Object.entries(defs)) {
    if (k === 'tiers') continue;
    html += mrmBlock(mrmLabel(k), mrmText(v));
  }
  html += `</div>`;
  const tiers = defs.tiers && typeof defs.tiers === 'object' ? defs.tiers : {};
  const cad = pol.cadence && typeof pol.cadence === 'object' ? pol.cadence : {};
  const tierKeys = [...new Set(Object.keys(tiers).concat(Object.keys(cad)))].sort();
  html += `<div class="mrm-2col">` +
    `<section class="mrm-card"><div class="hc-head">Tier matrix <span class="info" data-tip="Materiality (rows) × complexity (columns) → tier. 1 is the highest-risk tier.">ⓘ</span></div>${mrmMatrixHtml([], { policyOnly: true })}</section>` +
    `<section class="mrm-card"><div class="hc-head">Cadence by tier</div>` +
    (tierKeys.length ? `<table class="scanner mrm-t mrm-t-auto"><thead><tr><th>Tier</th><th class="num">Retrain</th><th class="num">Re-validate</th><th>Monitoring</th><th>Definition</th></tr></thead><tbody>` +
      tierKeys.map(t => { const c = cad[t] || {}; return `<tr><td>${mrmTierBadge(t)}</td><td class="num">${isNil(c.retrain_months) ? '—' : `every ${esc(c.retrain_months)}m`}</td>` +
        `<td class="num">${isNil(c.revalidate_months) ? '—' : `every ${esc(c.revalidate_months)}m`}</td><td class="mrm-wrap">${esc(c.monitor || '—')}</td><td class="mrm-wrap muted">${esc(tiers[t] || '')}</td></tr>`; }).join('') +
      `</tbody></table>` : '<div class="hc-empty">No cadence table.</div>') + `</section></div>`;
  const docs = [['source_doc', 'Tiering policy (source)'], ['guidance_doc', 'MRM guidance']].filter(([k]) => pol[k]);
  if (docs.length) html += `<div class="mrm-links">${docs.map(([k, l]) => `<a class="mrm-lnk" href="${esc(pol[k])}" target="_blank" rel="noopener">${esc(l)} ↗</a>`).join('')}</div>`;
  return html;
}

/* ---------------- → Companies ---------------- */
/* No shared "open in Companies" helper existed: every symbol cell on the platform links
   out to TradingView and a row click marks the shortlist. These are that helper. Both
   land on Companies with the watchlist and liquidity gates lifted (a model pick need
   not be in the S&P 500 or clear $50M/day) and the country board off, on a chosen face
   — set the way setFace sets it, persisted, sort reset — then switch tab. */
function mrmSetRotFace(face) {
  state.rotCountry = false;              // the country board would hide the stock list
  state.rotVal = face === 'cap';
  state.rotFund = face === 'fund';
  try {
    localStorage.setItem('dash-rotval', state.rotVal ? '1' : '0');
    localStorage.setItem('dash-rotfund', state.rotFund ? '1' : '0');
  } catch (e) { /* ignore */ }
  state.sort.rotation = { key: '_ord', dir: 'asc' };
}
/* one symbol: a search for it, on the ▦ Fundamentals face */
function mrmOpenCompany(sym) {
  if (!sym || !TABS.rotation) return;
  state.tabFilters.rotation = Object.assign(defaultFilters('rotation'), { search: String(sym), wl: '', val: 0, sector: '', signal: '' });
  mrmSetRotFace('fund');
  switchTab('rotation');
}
/* the model's picks (or its core basket while the Top-K chip is on) on any face — through
   the virtual watchlist, so the tab is in exactly the state its own picker would put it in */
function mrmOpenCompanies(m, face) {
  if (!m || !TABS.rotation) return;
  const list = mrmWlName(m, MRM.out.basket ? 'basket' : 'picks');
  state.tabFilters.rotation = Object.assign(defaultFilters('rotation'),
    { wl: wlValidVal(list), val: 0, sector: '', search: '', signal: '' });
  mrmSetRotFace(face === 'cap' || face === 'fund' ? face : 'perf');
  switchTab('rotation');
}

/* ---------------- wiring ---------------- */
TABS.mrm = {
  virtual: true, sources: [], build: mrmBuildEnv, custom: mrmHtml,
  file: 'models.json',
  title: 'Models',
  desc: 'MODEL RISK MANAGEMENT — the inventory of every quantitative model on the platform, each with its development record, independent validation, the outputs it produced and how those did, its version lineage and its monitoring series. Tiered by materiality × complexity under the tiering policy; overdue retrains and re-validations show in red.',
  group: false, hasRvol: false, hasVal: false, hasWatchlist: false, noSector: true,
};

(function mrmInit() {
  // deep link: parse before the router boots, scrub to the bare tab so it lands here
  const r0 = mrmParseHash(location.hash);
  if (r0) {
    mrmApplyRoute(r0);
    try { history.replaceState(null, '', '#mrm'); } catch (e) { /* file:// */ }
  }
  // fetched at boot: the virtual watchlists must exist before any tab's picker opens
  mrmLoad();
  /* Companies gained its watchlist picker with this block (TABS.rotation hook). Its
     stored `wl` was never a choice — defaultWl() written blind while the control was
     hidden — so it is cleared ONCE; from then on a stored value is a real selection. */
  try {
    if (!localStorage.getItem('dash-mrm-rotwl')) {
      const rf = state.tabFilters && state.tabFilters.rotation;
      if (rf) rf.wl = '';
      localStorage.setItem('dash-mrm-rotwl', '1');
    }
  } catch (e) { /* ignore */ }
  // back/forward and in-page navigation (mrmGo sets the hash)
  window.addEventListener('hashchange', () => {
    const r = mrmParseHash(location.hash);
    if (!r) return;
    mrmApplyRoute(r);
    if (state.tab !== 'mrm') switchTab('mrm'); else render();
  });
  // the nav button always returns to the inventory; capture runs before switchTab
  document.querySelectorAll('.nav-item[data-tab="mrm"]').forEach(b =>
    b.addEventListener('click', () => { MRM.view = 'inventory'; }, true));

  const wrap = $('table-wrap');
  wrap.addEventListener('click', e => {
    if (state.tab !== 'mrm') return;
    const t = e.target;
    let el;
    if ((el = t.closest('[data-mrm-sym]'))) { e.preventDefault(); mrmOpenCompany(el.dataset.mrmSym); return; }
    if ((el = t.closest('[data-mrm-open]'))) { e.preventDefault(); mrmGo('model', el.dataset.mrmOpen, MRM_DEFAULT_SUB); return; }
    if ((el = t.closest('[data-mrm-view]'))) { e.preventDefault(); if (!el.disabled) mrmGo(el.dataset.mrmView); return; }
    if ((el = t.closest('[data-mrm-cols]'))) { e.preventDefault(); mrmSetCols(el.dataset.mrmCols); return; }
    if ((el = t.closest('[data-mrm-sub]'))) { e.preventDefault(); mrmGo('model', MRM.modelId, el.dataset.mrmSub); return; }
    if ((el = t.closest('[data-mrm-sev]'))) { MRM.sev = el.dataset.mrmSev; render(); return; }
    // outputs view — toolbar chips, faces, Companies hand-offs, vintage / verdict chips, picker
    if ((el = t.closest('[data-mrm-ochip]'))) { mrmOutChip(el.dataset.mrmOchip); return; }
    if ((el = t.closest('[data-mrm-face]'))) { MRM.out.face = el.dataset.mrmFace; MRM.out.sortFace = null; mrmRefreshOutputs(); return; }
    if ((el = t.closest('[data-mrm-cos]'))) { mrmOpenCompanies(mrmModel(MRM.modelId), el.dataset.mrmCos); return; }
    if ((el = t.closest('[data-mrm-toggle]'))) { mrmUiSet(el.dataset.mrmToggle, !MRM.ui[el.dataset.mrmToggle]); render(); return; }
    // ＋/✓: the shared #table-wrap handler in initEvents (registered first, same element)
    // has already toggled the store — only this view's rows and button need syncing
    if ((el = t.closest('.sl-mark[data-sym]'))) { mrmShortSync(el.dataset.sym); return; }
    if ((el = t.closest('[data-mrm-overdict]'))) { const v = el.dataset.mrmOverdict; MRM.out.verdict = MRM.out.verdict === v ? '' : v; mrmRefreshOutputs(); return; }
    if ((el = t.closest('button[data-mrm-ovin]'))) { MRM.out.vintage = el.dataset.mrmOvin; MRM.out.verdict = ''; mrmRefreshOutputs(); return; }
    if ((el = t.closest('#mrm-wl'))) {
      e.stopPropagation();               // the document-level close-outside handler would shut it at once
      openWlPicker(el, MRM.out.wl, 'All watchlists', v => { MRM.out.wl = v; mrmRefreshOutputs(); });
      return;
    }
    if (t.closest('#mrm-oshort')) { if (!SHORTLIST.size) return; MRM.out.short = !MRM.out.short; mrmRefreshOutputs(); return; }
    if (t.closest('#mrm-oshortclear')) {   // one click, no prompt — the same ✕ as the scanner toolbar
      if (!SHORTLIST.size) return;
      SHORTLIST.clear(); shortSave();
      MRM.out.short = false; state.shortOnly = false;
      try { localStorage.setItem('dash-shortonly', '0'); } catch (err) { /* ignore */ }
      syncShortBtns(); mrmRefreshOutputs(); return;
    }
    if (t.closest('#mrm-oreset')) { MRM.out = mrmOutDefaults(); render(); return; }
    if ((el = t.closest('[data-mrm-cmprm]'))) { MRM.compare = MRM.compare.filter(x => x !== el.dataset.mrmCmprm); MRM.view === 'inventory' ? mrmRefreshInventory() : render(); return; }
    if ((el = t.closest('[data-mrm-cmpclear]'))) { MRM.compare = []; MRM.view === 'inventory' ? mrmRefreshInventory() : render(); return; }
    if ((el = t.closest('th[data-mrm-sort]'))) {
      const k = el.dataset.mrmSort;
      MRM.sort = { key: k, dir: MRM.sort.key === k && MRM.sort.dir === 'asc' ? 'desc' : 'asc' };
      mrmRefreshInventory(); return;
    }
    if ((el = t.closest('th[data-mrm-osort]'))) {
      // one sort per table (recommendations / a Companies face / tracking); numeric
      // columns open biggest-first, text ones A→Z; a third click restores the engine's order
      const k = el.dataset.mrmOsort;
      const skey = { face: 'sortFace', trk: 'sortTrk' }[el.dataset.mrmOtab] || 'sortRec';
      const cur = MRM.out[skey];
      const first = el.classList.contains('num') ? 'desc' : 'asc', second = first === 'desc' ? 'asc' : 'desc';
      MRM.out[skey] = !cur || cur.key !== k ? { key: k, dir: first } : cur.dir === first ? { key: k, dir: second } : null;
      mrmRefreshOutputs(); return;
    }
    if (t.closest('a, input, button, label, select, [data-tip], .sl-mark')) return;
    if ((el = t.closest('tr[data-mrm-ovin]'))) { const v = el.dataset.mrmOvin; MRM.out.vintage = MRM.out.vintage === v ? 'all' : v; MRM.out.verdict = ''; mrmRefreshOutputs(); return; }
    // a pick row is its own shortlist mark, as on Companies: inert cell space toggles it
    if ((el = t.closest('tr[data-mrm-pick]'))) { const s = el.dataset.mrmPick; if (!s) return; shortToggle(s); syncShortBtns(); mrmShortSync(s); return; }
    if ((el = t.closest('tr[data-mrm-row]'))) mrmGo('model', el.dataset.mrmRow, MRM_DEFAULT_SUB);
  });
  wrap.addEventListener('change', e => {
    if (state.tab !== 'mrm') return;
    const el = e.target;
    if (el.matches && el.matches('input[data-mrm-cmp]')) {
      const id = el.dataset.mrmCmp;
      if (el.checked) {
        if (MRM.compare.length >= 4) { el.checked = false; return; }   // four columns is the ceiling
        if (!MRM.compare.includes(id)) MRM.compare.push(id);
      } else {
        MRM.compare = MRM.compare.filter(x => x !== id);
      }
      mrmRefreshInventory(); return;
    }
    if (el.id === 'mrm-f-cat') { MRM.fCat = el.value; mrmRefreshInventory(); }
    else if (el.id === 'mrm-f-region') { MRM.fRegion = el.value; mrmRefreshInventory(); }
    else if (el.id === 'mrm-f-used') { MRM.fUsed = el.value; mrmRefreshInventory(); }
    else if (el.id === 'mrm-f-status') { MRM.fStatus = el.value; mrmRefreshInventory(); }
    else if (el.id === 'mrm-f-tier') { MRM.fTier = el.value; mrmRefreshInventory(); }
    else if (el.id === 'mrm-osector') { MRM.out.sector = el.value; mrmRefreshOutputs(); }
    else if (el.id === 'mrm-omarket') { MRM.out.market = el.value; mrmRefreshOutputs(); }
    else if (el.id === 'mrm-oval') { MRM.out.val = Number(el.value) || 0; mrmRefreshOutputs(); }
  });
  wrap.addEventListener('input', e => {
    if (state.tab !== 'mrm') return;
    if (e.target.id === 'mrm-q') { MRM.q = e.target.value; mrmRefreshInventory(); }
    else if (e.target.id === 'mrm-oq') { MRM.out.q = e.target.value; mrmRefreshOutputs(); }
  });
})();
// ===== END MODELS TAB =====
