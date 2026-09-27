# Model Hub v5 — UI spec

Status: final design, 2026-09-25. Supersedes `MODELS_UI_SPEC_v4.md` §A/§B (inventory page and estate band). Scope: the
"Model Hub" tab of the dashboard (`#mrm`), the summary builder that feeds it, and the build plan. Every "today" value
was recomputed from `web/data/mrm_models.json` (as_of 2026-09-24, run_date 2026-09-25).

---------------------------------------------------------------------------------------------------
## 0. How this design was chosen

Three alternative designs were written against the same research and audits — one owner-operator first (design A),
one regulator-first (design B), one build-and-data first (design C) — and scored on: meeting the owner's explicit
ask (Home = summary + tier matrix; Models and Tools as their own segments beside Compare, Policy and Decisions);
reducing complexity; verdict-first shortlists; completeness against leading MRM practice and regulation; data
honesty and build feasibility in this codebase; backwards-compatible deep links. Design A won narrowly on the
owner's ask and simplicity; design C's build and data architecture is grafted in as the backbone; design B supplies
the monitoring lens, the validation-schedule lens, the triggers table and the change record. §13 lists every
question the three designs answered differently and the decision taken.

---------------------------------------------------------------------------------------------------
## 1. Research basis (short)

**Enterprise MRM suites**
- The page you *look at* (an action queue first, a few KPIs, one or two distribution charts) is kept apart from the
  *registers* you work in; no suite puts the register table on its home page.
- Models and non-model tools are separate registers on one engine, with a separate default view per type.
- Inherent risk (the tier) and residual risk (after validation, findings and monitoring) are shown as two things,
  usually as a tier × outcome matrix → here a tier × validation-rating grid of counts.
- Validation runs on a schedule: "due in the next 30/90 days" and "overdue" are standard views.
- Governance completeness is shown as a pass/fail checklist of controls, never as a blended score.
- Dependencies are explicit links; aggregate risk makes a shared tool's blast radius matter.

**ML model registries and monitoring platforms**
- The fleet view is one row per model, one status column per monitor type, and a "not set up / no data" state that
  is distinct from OK — so the grid doubles as a coverage audit.
- Roll-up is worst-of within a monitor type; severity (how bad) is kept apart from priority (how much it matters).
- Lineage: the plain list is what people read; a graph is for orientation.

**AI-governance tools**
- Policy as control → evidence → status, with a statement of applicability (ISO/IEC 42001) for controls that do not apply.
- Not ported from any category: composite trust/health scores or letter grades, RAG heat maps of models × time,
  drag-and-drop dashboards, multi-role workflows and attestation campaigns, real-time panels, ROI tabs.

**Regulation and practice**
- SR 26-2 (Fed/OCC/FDIC, 17 Apr 2026): a narrow model definition that excludes deterministic rule-based processes
  (supports the model/tool split); cadence set by tier; aggregate risk.
  https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm
- SR 11-7 (2011): change validation, outcomes analysis. https://www.federalreserve.gov/boarddocs/srletters/2011/sr1107a1.pdf
- PRA SS1/23: 5.3 fn 23 defines an exception (in use without validation, outside its purpose, or despite a breach);
  1.2(iii) and 5.2(b) remediation status in the inventory; 2.1(c)-(d) appetite categories and reporting.
  https://www.bankofengland.co.uk/-/media/boe/files/prudential-regulation/supervisory-statement/2023/ss123.pdf
- OSFI E-23 (2027) and MAS AI risk-management guidelines (consultation Nov 2025): inherent and residual ratings;
  monitoring on every deployed model at tier-set intensity.
  https://www.osfi-bsif.gc.ca/en/guidance/guidance-library/guideline-e-23-model-risk-management-2027
- OCC Comptroller's Handbook, Model Risk Management (2021; rescinded 2026): board measures — models in use without
  validation, past-due validations, open issues and their ageing, trends.
- NIST AI RMF (MEASURE 3.2): report what cannot be measured as such, never as green.
  https://airc.nist.gov/airmf-resources/airmf/5-sec-core/

---------------------------------------------------------------------------------------------------
## 2. Design rules (apply to every page)

1. **Six pills and no more:** Home · Models · Tools · Compare · Policy · Decisions. Findings, monitoring grid,
   calendar, lineage and change log live *inside* these six; each has a written promotion gate (§8).
2. **Verdict first.** Every page opens with one computed sentence (bold lead clause), then its shortlist, then evidence.
   On Models and Tools the table itself is the shortlist: it opens sorted worst-first with a **Needs** column.
3. **Compute once, render only.** Every derived number comes from one Python builder into `mrm_hub.json`. The
   browser renders; it never re-derives a governance number (one documented exception: the open-count and
   rating fallbacks in §9.4 when the summary file is missing). A number on Home equals the row count its click opens.
4. **One meaning per name** (§4). Every count names its denominator. Every jargon term has a plain-English tooltip.
5. **Colour only where a written rule exists** (policy §4/§5, a policy trigger's own severity, the card's declared
   scoring frequency, the owner's own due dates). A small dot or a coloured word, never a filled cell or row. Green
   is never drawn: an absent dot means fine. The existing tier tint of the 3×3 matrix is unchanged.
6. **Honesty:** anything unmeasured reads "—" with a tooltip "not measurable yet: <reason>" or "not recorded".
   A "Can't see yet" line on Home names the blind spots.
7. **One click, no dialogs.** Chips toggle on one click; nothing asks for confirmation.
8. **Zero edits to `app.js` and `styles.css`.** New files hook in by rebinding app.js globals (the `company.js`
   idiom). If the hub fails to install, the v4 page works exactly as today.

---------------------------------------------------------------------------------------------------
## 3. Information architecture

### 3.1 Top bar

`Model Hub` · pills **Home• · Models 22 · Tools 11 · Compare n · Policy · Decisions 6** · freshness (`freshHtml(as_of)`).

| Pill | `data-mrm-view` | Label | Active when | Tooltip |
|---|---|---|---|---|
| Home | `home` | `Home` + one 7 px dot coloured by the worst open action (red/amber; none if no red/amber row) | view = home | "Estate summary: what needs you, health figures, where the risk sits" |
| Models | `models` | `Models <b>22</b>` | view = models, or an entry page of a model | "The 22 models: what each does, its validation, its monitoring" |
| Tools | `tools` | `Tools <b>11</b>` | view = tools, or an entry page of a tool | "The 11 tools: deterministic code the models depend on — reviewed, not validated" |
| Compare | `compare` | `Compare` + `<b>n</b>` ticked (unchanged; keep this exact attribute so `mrmRefreshInventory` updates it) | view = compare | unchanged |
| Policy | `policy` | `Policy` | view = policy | "The rules and whether the estate meets them" |
| Decisions | `decisions` | `Decisions <b>6</b>` (open count) | view = decisions | "Calls only you can make, ranked" |

The header **Alerts chip is removed**; alerts are Home action rows. The subtitle "· inventory · validation · monitoring" is dropped.

### 3.2 Hash grammar (parse ∘ hash must round-trip; `mrmAfterRender` writes the hash back)

| Hash | View |
|---|---|
| `#mrm`, `#mrm/`, `#mrm/home` | Home (canonical `#mrm/home`) |
| `#mrm/models[/<lens>[/<chip>]]` | Models; lens ∈ `overview` (default) · `validation` · `monitoring`; unknown lens → overview |
| `#mrm/tools[/<chip>]` | Tools |
| `#mrm/compare` · `#mrm/policy` · `#mrm/decisions` | unchanged |
| `#mrm/<M-###\|T-###>[/<sub>]`, `#mrm/<id>/docs/dev\|val` | entry page, unchanged |

Reserved first segments: `home, models, tools, inventory, compare, policy, decisions` (ids are `^[MT]-\d{3}$`, no collision).

**Chip ids** (closed grammar; the catalogue with labels and counts ships in `mrm_hub.json.chips`; an unknown chip is dropped):
- Models, visible chips: `attn` · `prod` · `unusable` · `due90`.
- Models, link-only (set by Home or a chip link; shown as one removable chip in the Filters row): `exception` · `overdue` ·
  `openhigh` · `stale` · `changed` · `watch` · `decision` · `monreq` (production Tier 1–3: the monitoring denominator) · `t1`…`t4` · `t<N>-<fit|limited|notfit|notreliable|notvalidated>` ·
  `mx-<h|m|l><h|m|l>` (materiality, complexity).
- Tools, visible: `reach12` · `decision` · `asmodel`. Tools, link-only: `feedsexc` · `t3` · `t4` · `mx-..`.

**Chip rule:** a hash carrying a chip *different from the segment's current chip* resets that segment's filters
(search, selects, flags, group) and applies only that chip, so a Home number equals the rows it opens. The same chip,
or no chip, leaves the other filters alone. A chip may declare a `lens` and a `sort`; applying it switches to them
(e.g. `due90` → Validation lens sorted by Next due).

### 3.3 Legacy links (all keep working; rewritten to the canonical hash on first render)

| Old hash | Lands on |
|---|---|
| `#mrm` | `#mrm/home` |
| `#mrm/inventory`, `#mrm/inventory/overview[/model]`, `#mrm/inventory/all[/model]` | `#mrm/models/overview` |
| `#mrm/inventory/governance[/model]` | `#mrm/models/validation` |
| `#mrm/inventory/<any>/tool` | `#mrm/tools` |
| `#mrm/inventory/<set>/` (scope All) | Models with the mapped lens (tools have their own pill now) |
| `#mrm/M-999` (unknown id) | Models overview (the existing unknown-id branch → `inventory` → last segment) |
| `mrmBadge` links `#mrm/<id>`, breadcrumb `#mrm` | entry page / Home |

The **Model Hub nav button always lands on Home** (it used to land on the inventory). "← Inventory" buttons read
**"← Models"** or **"← Tools"** by the entry's class (on Compare: the last segment visited) and return to that
segment with its filters intact.

---------------------------------------------------------------------------------------------------
## 4. Shared definitions — one meaning per name (the builder implements these; tooltips quote them)

| Name on screen | Definition (builder rule) | Today |
|---|---|---|
| **Rating** (class) | From `validation.rating`, upper-cased; `head` = text before the first " — ", " – " or "(". In order: `validation.status` = "n/a" or empty rating → `n/a` (tool, reviewed not rated); head starts NOT FIT → `NOT FIT`; head has NOT RELIABLE/UNRELIABLE → `NOT RELIABLE`; head has NOT VALIDATED → `NOT VALIDATED`; full string has LIMITED or WITH CONDITIONS → `LIMITED`; head starts FIT or has RELIABLE → `FIT`; else `UNRECOGNISED` (grey chip, builder WARN). Full string always in the tooltip. Prefers `summary.rating_class` once the engine ships it. | FIT 1 (M-009) · LIMITED 12 (11 models + T-002) · NOT FIT 1 (M-021) · NOT RELIABLE 5 · NOT VALIDATED 4 (M-005, M-008, M-010, M-018) · n/a 10 tools |
| **Usable rating** | Rating ∈ {FIT, LIMITED}. Policy §5: production needs at least "reliable with conditions". | 12 of 22 models |
| **In production** | `status_kind == "production"`; the long status text in the tooltip. (M-019 "validated-not-deployed" maps to production today; see §12.) | 13 models, 11 tools |
| **In production without a usable rating** (tooltip: "policy exception — PRA SS1/23 5.3 fn 23") | model ∧ in production ∧ rating ∉ usable | 2: M-005 (T2), M-010 (T3) |
| **Open High findings** | Only where status is recorded: (1) `validation.observations[]` with ≥1 `status` → count severity High whose status does not match `closed|done|resolved|mitigated`; (2) else card `validation.open_high` if not null; (3) else **null = "not recorded"**. Never `validation.counts` (raised totals) and never `validation.summary.open_high` (a false 0 on 30 entries). Prefers `validation.open_counts` once the engine ships it. Self-check: Σ known = `summary.open_high`. | **14** = M-021 5 + M-022 9 (M-001 0); status recorded on 3 of 33 |
| **Findings raised** | `validation.counts` with keys case-normalised (M-002, M-003, T-002 use lower case); tools without counts: severity prefix `^\s*(high|medium|low)\b` of `validation.findings[]`, unparsed → "other". Always labelled "raised (open or closed)". | models + T-002: H 35 · M 70 · L 63 |
| **Condition** (of use) | `validation.conditions[]` dict. Class by lower-cased `status` head: `open`/`partial`/`partly` → open; `done`/`closed`/`mitigated`/`resolved` → closed; `standing` → standing (a restriction, not an action); anything else → open + builder WARN. Only an ISO `due` counts as dated. | 93 conditions on 21 entries; 25 ISO-dated (M-021, M-022) |
| **Overdue** | Items past their date, counted as items: open conditions with `due` < run_date + validations past `next_validation` + retrains past `next_retrain`. Retired entries excluded. | 4 (M-022 C1, C2, C4, C5, due 2026-09-16, 9 days) · 0 validations · 0 retrains |
| **Due ≤ 90 days** | Earliest *not-yet-past* of open-condition due, next retrain, next validation, within 90 days of run_date. Retired excluded. | 9 models: M-021, M-022 (conditions 09-30), M-004, M-011, M-003, M-006, M-019, M-001, M-012 (retrains) |
| **Last validated** | max(`validation.date`, `cadence.last_validation`); when they differ, a "≠" mark and both dates in the tooltip; next-due is shown as the card states it until the engine reconciles (Phase B). | 8 entries carry two dates |
| **Changed since validation** | Newest `versions[].date` > Last validated. Label: "new version since validation — materiality not recorded" (policy §4 trigger "material change"; §6 each version records its validation status). | M-001 (v4, 09-05), M-006 (v1.1, 09-24), M-012 (v1.1, 09-24) |
| **Stale outputs** | Ranked-output entries only (`outputs_status` ≠ empty). Weekdays in (`outputs.as_of`, feed `as_of`] exceed the card's `frequency.scoring`: daily > 1, weekly > 5, monthly > 23. Holidays not excluded (tooltip says so). | 3 of 7: M-005, M-007, M-008 (last scored 09-15, 7 sessions) |
| **Performance checks** | The 3 triggers `psi_breach`, `psi_sustained`, `outcome_floor`. **Governance checks** (`open_high_observation`, `retrain_overdue`, `validation_overdue`) are never mixed into monitoring cells. | measurable on 2 of 66 model checks; all 6 triggers 49 of 198 |
| **Drift (PSI)** | Worse of `psi_breach`, `psi_sustained` with value and since. PSI = how far this month's inputs moved from the training data. | M-001 watch 0.231 (since 2026-03); 21 models "—" |
| **Outcome loop** | `outcome_floor` state. Not-measurable reason from the trigger note: contains "matures" → *waiting for labels*; contains "no monitoring panel" → *not wired*; tool → *n/a*. | 0 of 33; 1 waiting (M-001, until 2027-09-01), 21 not wired |
| **Monitoring panel** | `monitoring_live.verdict ‖ overall_rag` normalised to green/amber/red + `as_of`. | M-001 amber 09-04 (production); M-021, M-022 green 09-24 (research) |
| **Monitored as policy requires** | Production models Tier 1–3 whose tier-required checks are measurable (policy §4: T1–2 PSI **and** outcome loop; T3 quarterly outcome check). T4 ("annual / on trigger") not counted. | **0 of 12** (PSI on 1: M-001; outcome loop on 0) |
| **Forward record** | Ranked entries only: vintages with `forward.days` ≥ 5 → mean(`forward.mean_ret − forward.spy_ret`), vintages beating SPY, n. Always "early read · n vintages". | 7 entries, n = 2–16 |
| **Feeds → / Fed by / Reaches** | `classification.feeds` (downstream), its reverse, and the transitive downstream models (cycle-safe BFS). Labelled "declared lineage, partial". | 26 links; 15 entries declare none; T-005 reaches 6 models |
| **Why a tool** | First test in `policy.classification_test.tests` order whose value is `false` (null = not recorded, skipped): T0 → "simple arithmetic or a fixed rule"; T1 → "restates known data, estimates nothing unknown"; T2 → "no theory assumptions or fitted parameters"; T3 → "does not change a decision". Chips: "owner override" (`override_applied`), "reviewed as a model" (`review_as_model`). Tooltip = `classification.rationale`. | T-002 reviewed as a model |
| **Open decision** | `decisions[]` with status open whose `model_id` is the entry; age from `opened`. No due dates exist. | 6, all opened 2026-09-03 (22 days) |
| **Needs action** | Entry has ≥ 1 **red or amber** reason from §5. Decisions and due-soon items are grey and do not count. | 9 models (M-005, M-010, M-022, M-021, M-008, M-007, M-001, M-006, M-012) · 0 tools |

Ages are measured from `run_date`; staleness from feed `as_of`.

---------------------------------------------------------------------------------------------------
## 5. The attention engine (Home "Do next", the Needs column, default sort)

Each reason has a **kind** (fixed order) and a **severity** (how bad). Tier is priority, kept separate.

| # | Kind | Rule | Severity | Row shape on Home | Action text | Link |
|---|---|---|---|---|---|---|
| 0 | `exception` | In production without a usable rating (§4) | red if tier ≤ 2, else amber | per entry; since = validation date | "Log a time-boxed exception in Decisions, or take it out of production (policy §5)" | `#mrm/<id>/validation` |
| 1 | `breach` | any **performance** trigger in `breach` | the trigger's policy severity | per entry | trigger `action` | `#mrm/<id>/monitoring` |
| 2 | `overdue` | an Overdue item (§4) | amber; red if Tier 1 or any item > 30 days late | per entry | conditions: "Close them or re-date them on the card"; cadence: trigger `action` | `#mrm/<id>/validation` |
| 3 | `open_high` | Open High findings > 0 (status recorded) | amber (trigger severity) | per entry; since = alert since | `open_high_observation.action` | `#mrm/<id>/validation` |
| 4 | `stale` | Stale outputs | amber | **one grouped row per shared `outputs.as_of`** | "Re-run scoring; the picks on screen are n sessions old" | `#mrm/models/overview/stale` |
| 5 | `changed` | Changed since validation | amber; red if Tier 1–2 and > 30 days | **one grouped row** | "Record whether each change is material: re-validate, or note 'not material' on the card (policy §4)" | `#mrm/models/validation/changed` |
| 6 | `watch` | any performance trigger in `watch` | amber | per entry | "Breaches at {threshold}. Then: {trigger action}" | `#mrm/<id>/monitoring` |
| 7 | `decision` | open decisions | grey (no response-time rule in policy; tooltip says so) | **one row** | "Decide {first id} first (Tier {t})" | `#mrm/decisions` |
| 8 | `due_soon` | an item due ≤ 30 days on an entry with no higher row | grey | per entry | "Due {date}" | `#mrm/<id>/validation` |
| 9 | `coverage` | Monitored as policy requires < denominator | grey | **one row** (estate-level, never per entry) | "Wire the outcome loop first where forward results already publish: {ids}" (production T1–3 with `outputs_history` and outcome not measurable) | `#mrm/models/monitoring/monreq` |

- An entry has **one primary row** (its worst severity, then lowest kind number); its other reasons become muted
  clauses on that row ("· 9 open High · 2 more due 09-30"). Grouped rows (4, 5) may name an id that also has its own row.
- **Home order:** severity (red, amber, grey) → kind → tier (1 first) → age (oldest first) → id.
- **Per-entry sort key `attn`** (Models default sort, ascending): red/amber → `sev·100 + kind·10 + tier` with red = 0,
  amber = 1; grey only → `200 + kind·10 + tier`; nothing → `900 + tier`.

**Today's Home list (acceptance values):**
1. red · M-005 T2 · In production while rated NOT VALIDATED · since 2026-09-03 (22 d) · clause: outputs 7 sessions stale
2. amber · M-010 T3 · In production while rated NOT VALIDATED · since 2026-08-15
3. amber · M-022 T2 · 4 validation conditions past due (C1, C2, C4, C5) · since 2026-09-16 (9 d) · clauses: 9 open High · 2 more due 09-30
4. amber · M-021 T2 · 5 High findings open · since 2026-09-08 (17 d) · clause: 7 conditions due by 10-15
5. amber · Stale outputs · M-005, M-007, M-008 · last scored 2026-09-15 (7 sessions, daily)
6. amber · Changed since validation · M-001 (v4, 09-05), M-006 (v1.1, 09-24), M-012 (v1.1, 09-24)
7. amber · M-001 T2 · Drift watch: PSI 0.231 (since 2026-03)
8. grey · 6 decisions open, oldest 22 days — first D-001 (M-002, Tier 1)
9. grey · Monitoring gap: 0 of 12 production Tier 1–3 models monitored as policy requires · wire first: M-005, M-007, M-011

Models default order today: M-005 (2), M-010 (103), M-022 (122), M-021 (132), M-008 (142), M-007 (143), M-001, M-006,
M-012 (152), M-002 (271, decision), then 900+tier: M-003, M-004, M-011, M-019, M-009, M-014, M-020, M-013, M-015 … M-018.

---------------------------------------------------------------------------------------------------
## 6. Pages

### 6.1 HOME — `#mrm/home` ("is anything broken, overdue or misleading me, and what do I do?")

Top to bottom: top bar → (banner if the summary is stale or missing, §9.5) → **verdict** → **Do next** → **Estate
health** (6 figures) → **Where the risk sits** (tier matrix | tier × rating) → **Can't see yet**. Nothing else.

**A. Verdict** (`verdicts.home`; ≤ 60 words; ids become badges).
- Template: `"{N} models{ and {T} tools} need action — {clause₁}; {clause₂}; {clause₃}{; also {remaining kinds as nouns}}. {D} decisions wait on you (oldest {d} days)."`
- Clauses are the first three distinct kinds among red/amber rows; same-kind rows merge. Clause forms:
  exception "{ids} run in production without a usable rating"; overdue "{n} validation conditions on {id} are {d} days
  past due"; open_high "{n} High findings are open on {ids}"; breach "{id} breached {trigger}"; stale "outputs are
  stale on {ids}"; changed "{ids} changed since validation"; watch "{id} is on drift watch (PSI {v})".
  Remaining-kind nouns: "stale outputs", "changes since validation", "a drift watch", "a performance breach".
- Today: "**9 models need action** — M-005 and M-010 run in production without a usable rating; 4 validation
  conditions on M-022 are 9 days past due; 14 High findings are open on M-021 and M-022; also stale outputs, changes
  since validation and a drift watch. 6 decisions wait on you (oldest 22 days)."
- Clean state: "Nothing needs action. {D} decisions wait on you. Next due: {kind} {id} on {date}."

**B. Do next** (`actions[]`, §5). Rows 1–6 visible; the rest in a native `<details>` "Show all {n}". Each row is one
`<a href>` (ids rendered as plain `.mrmh-id` spans — never `mrmBadge`, which is itself an `<a>`): severity dot ·
id(s) + muted tier · **title** · "since {date} ({age} d)" · muted clauses · muted action text · →. A ⓘ on the heading
states the ranking rule.

**C. Estate health** (`kri[]`; 6 cells, one row, wrapping 3×2 under 900 px and 2×3 under 600 px). Each cell is an
`<a href>` with label ⓘ, value/denominator, optional dot, one muted sub-line, trend slot.

| key | Label | Today | Sub-line today | Dot rule | Link |
|---|---|---|---|---|---|
| `exceptions` | In production without a usable rating | **2 / 13** | "M-005 T2 · M-010 T3" | red if any T1–2, amber if only T3–4 (policy §5) | `#mrm/models/validation/exception` |
| `overdue` | Overdue | **4** | "4 conditions on M-022 · 0 validations · 0 retrains · 9 conditions due ≤ 30 days" | amber; red if any T1 item or > 30 days | `#mrm/models/validation/overdue` |
| `open_high` | Open High findings | **14** | "on M-021, M-022 · status recorded on 3 of 33" | amber if > 0 (trigger severity) | `#mrm/models/validation/openhigh` |
| `monitored` | Monitored as policy requires | **0 / 12** | "production Tier 1–3 · PSI on 1 (M-001) · outcome loop on 0" | amber if < denominator (policy §4) | `#mrm/models/monitoring/monreq` |
| `stale` | Stale outputs | **3 / 7** | "M-005 · M-007 · M-008 since 09-15" | amber if > 0 (card frequency) | `#mrm/models/overview/stale` |
| `decisions` | Decisions waiting | **6** | "oldest 22 days · 4 on tools" | none (ⓘ "no response-time rule in policy yet") | `#mrm/decisions` |

Trend slot: with ≥ 7 history rows, a 60×16 inline SVG polyline in `currentColor` (muted, no colour); otherwise muted
text "trend from {trend_from}".

**D. Where the risk sits** (two panels side by side ≥ 1100 px, stacked below; each in its own `overflow-x:auto` box).
- **Left — Tier matrix (materiality × complexity, policy §3).** Rendered by core from `matrix` + `policy.tier_matrix`
  with the *existing* markup and classes of `mrmMatrixHtml` (`table.mrm-matrix`, `td.mrm-mx-<t>`, `.mrm-mx-t`,
  `.mrm-mx-ids`, `button.mrm-mx-id[data-mrm-open]`), so it looks exactly like today. Tool chips add class
  `mrmh-mx-tool` (outlined, muted). The tier label becomes a link "Tier 2 · 5" → `#mrm/models/overview/mx-mh`
  (tools-only cell → `#mrm/tools/mx-ml`); a mixed cell's Models view shows a muted note "+n tools in this cell →".
  Today 6 of 9 cells occupied: H×M T1 1 · M×H T2 5 · M×M T2 6 · M×L T3 1 (T-002) · L×M T3 7 · L×L T4 13.
- **Right — Tier × validation rating** (inherent vs validated; counts only; deliberately not called "residual risk").
  Rows Tier 1–4, each with the obligation from `policy.cadence[t]` in muted text and the next due item in its
  tooltip. Columns FIT · LIMITED · NOT FIT · NOT RELIABLE · NOT VALIDATED (models only) │ Tools │ Total. Zeros print
  as a muted "·". A count's text is `--bear` **only when at least one entry in that cell is in production** (policy
  §5); nothing else is coloured. Model cell → `#mrm/models/overview/t<N>-<rating>`; Tools cell → `#mrm/tools/t<N>`.
  Footer: "Tier = inherent risk (materiality × complexity). Rating = how validation came out. A red count is a
  production model without a usable rating."
  Today: T1 LIMITED 1 (1) · T2 LIMITED 8, NOT FIT 1, NOT VALIDATED **2** (11) · T3 FIT 1, LIMITED 1, NOT RELIABLE 2,
  NOT VALIDATED **1**, Tools 3 (8) · T4 LIMITED 1, NOT RELIABLE 3, NOT VALIDATED 1, Tools 8 (13) = 33.

**E. Can't see yet** (`blind_spots[]`, one muted `<details>` line). Today: outcome loop wired on 0 of 33 (M-001 waits
for labels until 2027-09-01); finding status recorded on 3 of 33; trends start {date}; declared lineage covers 18 of
33 (15 declare no link, incl. M-001 and M-022 which read market data); 8 entries carry two last-validation dates;
finding age is measured from the validation date (no per-finding raise dates).

**Home does NOT show:** the table, search, selects, facets, filter row, alerts strip, Summarise/Hide/Details toggles,
tier ladder, tool ladder, compare bar, per-entry prose. It reads only `mrm_hub.json` and never waits for the 2.7 MB
feed (the feed prefetches on idle).

### 6.2 MODELS — `#mrm/models/<lens>[/<chip>]` ("every model, worst first")

**Head** (inside `#mrm-kpi`, repainted on every refresh):
1. Verdict (`verdicts.models`). Template: "{n} models: {prod} in production, {ok} of them with a usable rating{ (not {ids})}.
   {A} need action, first {id} ({needs text}). {c} changed since validation; outputs stale on {s}."
   Today: "22 models: 13 in production, 11 of them with a usable rating (not M-005, M-010). 9 need action, first M-005
   (in production, not validated). 3 changed since validation; outputs stale on 3."
   On the Monitoring lens a muted second line: "Performance checks measurable on 2 of 66 · outcome loop on 0 ·
   monitoring panels on 3 (1 in production)."
2. Chip bar: **Needs action 9 · In production 13 · No usable rating 10 · Due ≤ 90 days 9** (single-select; a second
   click returns to all; counts from `chips`).
3. `mrmFiltersRowHtml()` (the app's "Filters: … ✕ · clear all" row), shown only when a filter is active.

**Row 1:** search `#mrm-q` · `#mrm-tbar` = Lens `Overview | Validation | Monitoring` (app `data-mrm-cols` via
`mrmSegHtml('cols', …)`) · **More filters ▾** · (inside the disclosure) Group · Density · count "9 of 22".
**Row 2** (hidden until More filters is open; open/closed remembered in `localStorage['dash-mrm-hub-more']`):
selects with counts over the **22 models only**, reusing the app's element ids so its change handler works —
Region `#mrm-f-region` · Used for `#mrm-f-used` · Status `#mrm-f-status` · Tier `#mrm-f-tier` · Rating `#mrm-f-rating`
(includes NOT FIT) · Frequency `#mrm-f-freq` · Class `#mrm-f-class` (Model · ML/Stat / Rule / Structural) · Clear
(keeps the segment). Then the compare bar and `#mrm-inv`.

**Lenses** (every lens contains **Needs**, whose sort key is the default, so `mrmFixSort` never drops it):

| Lens | Columns (keys) |
|---|---|
| **Overview** — what each does | ☐ `_cmp` · ID/Class `_idcls` · Model `_name2` · **Needs** `h_needs` · Problem `_problem2` · Method `_method2` · Data → Output `_data` · **Top picks** `h_picks` · Performance `_perf2` · **Forward record** `h_fwd` · Governance `_gov` |
| **Validation** — the file and the schedule | ☐ · ID/Class · Model · Needs · Status `status` · Tier `tier` · **Rating** `h_rating` · **Last validated** `h_lastval` · **Next due** `h_due` · **Changed since validation** `h_changed` · **Open High** `h_openh` · **Conditions** `h_conds` · Docs `_docs` |
| **Monitoring** — is it being watched | ☐ · ID/Class · Model · Needs · **Worst** `h_worst` · **Drift (PSI)** `h_psi` · **Outcome loop** `h_outcome` · **Monitoring panel** `h_panel` · **Outputs** `h_fresh` · **Required by policy** `h_policy` |

New cells (all read `mrmhE(r.id)`; missing entry → muted "—"):
- `h_needs` (skey `_hAttn`): primary reason text with its dot (red/amber) — e.g. "In production, not validated", "4 conditions
  past due since 09-16", "Outputs 7 sessions stale", "v1.1 shipped 09-24 after validation 09-03" — plus muted "+n" (other
  reasons in the tooltip); grey reasons muted without a dot ("D-001 open 22 d"); nothing → "—".
- `h_picks` (skey `_picksAsOf`): the existing `_picks` cell content + a muted line "daily · as of 09-15 · 7 sessions late"
  (amber text only when stale). Replaces the Frequency column.
- `h_fwd` (skey `_hFwd`): "+2.3% vs SPY · 5 of 8 vintages beat · early read" or "—" (no ranked list).
- `h_rating` (skey `_hRc`): `mrmRatingChip(rc)`; tooltip = full rating string.
- `h_lastval` (skey `_hLv`): date; "≠" + tooltip "Two dates recorded: report {a}, card {b}. Next re-validation uses the card date until the engine reconciles them."
- `h_due` (skey `_hDue`): "retrain · 2026-11-14 (50 d)" / "C2, C3 … · 2026-09-30 (5 d)"; overdue items are not here (they are in Needs).
- `h_changed` (skey `_hChg`): "v1.1 · 09-24 (after 09-03)" or "—"; amber text only for Tier 1–2 > 30 days.
- `h_openh` (skey `_hOpenH`, nulls last): number, or muted "not recorded (1 raised)".
- `h_conds` (skey `_hCondOver`): "4 past due · 12 open · next 09-30" / "3 open (undated)" / "—"; "past due" in amber text.
- `h_worst` (skey `_hWorst`: breach 0, watch 1, ok 2, not monitored 3): worst of PSI, outcome loop and panel
  (red→breach, amber→watch, green→ok) over measurable ones; word + dot; "not monitored" in grey when none.
- `h_psi`, `h_outcome`, `h_panel`, `h_fresh` per §4 (word + dot only for watch/breach; "—" + reason tooltip otherwise).
- `h_policy` (skey `_hPol`): "PSI + outcome loop · not met (PSI only)" / "quarterly outcome check · not met" /
  "annual / on trigger" / "n/a (not in production)".
- Header tooltips of the Monitoring columns carry the coverage ("measurable 1/22 · watch 1"), updated on data load.

**Link-only chips from Home** open the named lens (§3.2): `exception`, `overdue`, `openhigh` (sort Open High desc),
`changed` → Validation; `stale` → Overview; `watch`, `monreq` → Monitoring.

**Interactions:** row click → entry page (existing); lens → `mrmSetCols` partial repaint + hash; chip → core handler,
partial repaint + hash; pick chips → Markets (existing); tick 2–4 → Compare (existing).

**Models does NOT show:** tools, KPI tiles, estate band, tier matrix, alerts strip, facet panel, Scope, Summarise, Full.

### 6.3 TOOLS — `#mrm/tools[/<chip>]` ("what each tool feeds; is its review current")

**Head:** verdict (`verdicts.tools`): "11 tools, reviewed for correctness rather than validated (T-002 is reviewed as a
model). 6 feed a Tier 1–2 model; T-005 reaches the most (6 models, 3 of them Tier 2). 4 open decisions sit on tools
(T-001, T-005, T-006, T-011), oldest 22 days. Next review: T-002 on 2028-09-01." · chip bar **Feeds a Tier 1–2 model 6 ·
Open decision 4 · Reviewed as a model 1** · filters row.
**Row 1:** search · More filters ▾ · (inside) Group · Density · count "n of 11". No lens control.
**Row 2** (disclosure): Kind `#mrm-f-class` (Tool · Data / Report / Calculator) · Tier · Region · Used for · Clear.
No Rating/Status/Frequency selects, no compare ticks, no compare bar.

**Columns (one set):**

| Column | Key | Content |
|---|---|---|
| ID / Kind | `_idcls` | existing (class chip + DQM chip) |
| Tool | `h_tname` | name + muted "runs on: {surface.tab} › {face}" |
| What it does | `_problem2` | existing, 2-line clamp |
| **Feeds →** | `h_feeds` (skey `_hBlast`, default sort asc) | direct downstream chips (`data-mrm-open`) with tier superscript; muted "reaches 6 models · 3 Tier 2"; tooltip = transitive paths (e.g. T-007 → T-006 → M-005); "— none declared (declared lineage is partial)" |
| **Why a tool** | `h_why` | §4 phrase + chips "reviewed as a model" / "owner override"; tooltip = rationale |
| **Review** | `h_review` | "reviewed 2026-09-03 · next 2028-09-03"; T-002 also shows its rating chip (LIMITED) |
| **Review findings** | `h_tfind` | "H 1 · M 3 · L 2 · raised" + muted "status not recorded"; tooltip lists the finding strings |
| Check | `_check` | existing correctness headline |
| **Open decision** | `h_dec` | "D-003 · 22 d" link to `#mrm/decisions` |

**Blast-radius sort key** `_hBlast` = min tier among transitively reached models × 100 − models reached; 999 when it
reaches no model; ties by id. Today: T-001 (97), T-002 (98), T-005 (194), T-006 (197), T-007 (197), T-010 (198),
then T-003, T-004, T-008, T-009, T-011.
Link-only chip `feedsexc` (today 3: T-005, T-006, T-007) is labelled "feeds a production model without a usable rating
(inherited, not measured)".

**Tools does NOT show:** rating/validation columns (policy §0: reviewed, not rated), monitoring, picks, performance,
compare ticks, tier matrix.

### 6.4 Entry page — `#mrm/<id>/<sub>` (three small changes; everything else unchanged)
1. Back button "← Models" / "← Tools" (label rewritten in core's `TABS.mrm.custom` wrapper; target via wrapped `mrmGo`).
2. **Verdict-strip fix:** where Open High is not recorded, the engine's "· 0 open High ·" becomes "· open High not recorded ·".
3. **Facts line** (muted, under the strip; only parts that apply; ids are `data-mrm-open` buttons): "Fed by T-005 · T-006
   · T-007 │ Feeds M-005 │ 4 conditions past due (C1, C2, C4, C5 · due 09-16) │ v1.1 shipped 09-24 after validation
   09-03 │ validation dated twice (09-03 report / 08-14 card) │ outputs 7 sessions stale".
Open counts and rating chips on the entry page read the §4 definitions through the wrapped `mrmOpenCount` /
`mrmRatingShort` (M-004 Validation shows "Open High: not recorded", M-021 shows NOT FIT).

### 6.5 COMPARE — unchanged apart from the back label (last segment visited). "Show differences only" is Phase C.

### 6.6 POLICY — `#mrm/policy` (verdict + controls + triggers, then the original page)
**Verdict** (`verdicts.policy`): "Policy v1.1 (effective 2026-09-03): 5 of 10 controls met; 3 not met — production without
a usable rating (M-005, M-010), monitoring as the tier requires (0 of 12), finding status recorded (3 of 33); 2 not
measurable yet."

**A. Controls in force** (`controls[]`; columns: Control · Policy § · Applies to · Evidence field · Result · Failing ids (≤ 6, then "+n") · State met / not met / not measurable yet). A checklist, never a score.

| # | Control | § | Applies to | Evidence | Today |
|---|---|---|---|---|---|
| C1 | Classified model vs tool | §0 | all 33 | `classification.tests` | met 33/33 |
| C2 | Tiered (materiality × complexity) | §1–3 | all 33 | `tier`, `materiality`, `complexity` | met 33/33 |
| C3 | Production needs a usable rating | §5 | production models (13) | `status_kind`, rating class | **not met 11/13** · M-005, M-010 |
| C4 | High conditions have an owner and a due date | §5 | open conditions | `conditions[].owner/due` | **not measurable yet** — conditions carry no severity; proxy shown: entries dating and owning every open condition, 2 of 20 |
| C5 | Re-validated on the tier clock | §4 | non-retired (30) | `cadence.next_validation` | met 30/30 |
| C6 | Retrained on the tier clock | §4 | non-retired with a retrain cycle (10) | `cadence.next_retrain` | met 10/10 |
| C7 | Monitored as the tier requires | §4 | production Tier 1–3 (12) | `triggers[]` psi/outcome measurable | **not met 0/12** |
| C8 | Finding status recorded | §7 + trigger | all 33 | `observations[].status` / `open_high` | **not met 3/33** |
| C9 | Challenger decided within 60–90 days | §4 | challengers | none in the feed | **not measurable yet** — no challenger field |
| C10 | Card complete (validator clean) | card validator | all 33 | `card_issue_counts` | met 33/33 |

Each "not measurable yet" row names the owner decision that would make it measurable (C4: severity on conditions /
remediation deadlines by severity; C9: a challenger start date on the card).

**B. What fires an alert** (`trigger_rows[]`): one row per `policy.triggers[]` — name · family (performance/governance) ·
rule · watch at · breach at · severity · **action** · measurable on "n of 22 models · n of 11 tools" · firing now (ids) ·
not-measurable split (waiting for labels / not wired / n/a).
**C.** The original Policy content unchanged, then `policy.changelog` and PSI bands (`policy.psi_bands`) in a collapsed `<details>`.

### 6.7 DECISIONS — `#mrm/decisions`
**Verdict** (`verdicts.decisions`): "6 decisions open, all opened 2026-09-03 (22 days). Highest stakes: D-001 on M-002
(Tier 1). 4 concern tools. The hub suggests 5 more to log."
**A. Open decisions, ranked** (tier of `model_id`, then oldest, then id; today D-001, D-004, D-003, D-005, D-002, D-006).
Card: id · entry chip + tier · title · "open 22 d" · **Recommendation** (bold) · question (muted, 3-line clamp) · options
in `<details>`. No colour, no write buttons.
**B. Suggested by the hub, not yet logged** (`suggested[]`, rule-derived only): each exception ("Approve a time-boxed
exception for M-005 or take it out of production", PRA SS1/23 5.3) and each changed entry ("Is M-006's v1.1 (09-24) a
material change?"). Today M-005, M-010, M-001, M-006, M-012. Each has a **Copy stub** button that copies a ready
`decisions.json` object (`id` next free as of the build — D-007, D-008 …; `model_id`, `title`, `question`, `options`,
`recommendation: ""`, `status: "open"`, `opened: run_date`) and shows "copied" for 2 s. No dialog.
**C. Recent changes** (`changes[]`, collapsed `<details>` "What changed in the last 30 days · n"): dated events newest
first, grouped by week — versions (placeholder summaries show "summary not written"), validations, registrations,
decisions opened/decided, alerts raised.
**D.** The original 8-column table in a collapsed `<details>` "All fields".

---------------------------------------------------------------------------------------------------
## 7. Fate of every old element

| Old element | v5 |
|---|---|
| Pill "Inventory 22 models · 11 tools" | Split into **Models 22** and **Tools 11** |
| Header "Alerts 2" chip | **Deleted**; alerts are Home rows (open_high / breach / watch); worst severity colours the Home pill dot |
| Alerts strip | **Deleted** (top of Home "Do next") |
| KPI tile Inventory 33 + "Details ▸" | **Deleted**; counts are in the pills |
| KPI tile Validated 23/33 | **Deleted** (mixed denominators, counted NOT * as validated) → Home "In production without a usable rating 2/13" + tier × rating grid |
| KPI tile Ranked outputs 7 | **Deleted** (a property, not a risk) → denominator of "Stale outputs 3/7" |
| KPI tile Alerts 2 | **Deleted** → action rows |
| KPI tile Open High obs 22 | **Fixed** → "Open High findings 14" (status-recorded only) |
| KPI tile Overdue 0/0 | **Fixed** → "Overdue 4" (conditions counted) |
| KPI tile Open decisions 6 | → "Decisions waiting 6" + Decisions pill |
| Estate band: Summarise Models\|Tools\|Both, Hide ▴ | **Deleted** (the page is the scope; Home is short) |
| Estate verdict | → Home verdict (new template) |
| Tier ladder (rungs, cadence, id chips, rating mix, High/overdue chips) | → tier × rating grid (cadence in row text, rating mix in cells); ids live in the matrix; High/overdue → action rows |
| Tool ladder (by subtype, feeds →, DQM) | → Tools page (verdict, Feeds →, Why a tool, DQM chip) |
| 3×3 materiality × complexity matrix | **Kept on Home**, same look; tools shown muted instead of via a toggle |
| Facet panel (status/tier/class/rating/region/outputs) | **Deleted** (every facet duplicated a select) → chips + More filters |
| "Filters: … ✕ clear all" row | Kept on Models/Tools (the one visible clear) |
| Scope All\|Models\|Tools | **Deleted** (page = scope; legacy `/model` `/tool` mapped) |
| Columns Overview\|Governance\|Full | Models: **Lens** Overview\|Validation\|Monitoring; **Full retired** (its extra fields stay on the entry page); Tools: one set |
| Density, Group | Moved inside **More filters** (prefs unchanged) |
| 7 filter selects + Clear | Inside **More filters**, per segment, options counted over the segment |
| "33 of 33" | "n of 22" / "n of 11" |
| Frequency column | Folded into the Top picks cell line |
| Governance columns `version`, `_lr`, `_nr`, `_lv`, `_nv`, `_high`, `_med`, `_alerts`, `_ci` | → `h_changed`, `h_due`, `h_lastval`, `h_openh`, `h_needs`; card issues → Policy C10; Medium dropped (same raised ≠ open defect) |
| Compare bar + ticks on Tools | Models only |
| "← Inventory" | "← Models" / "← Tools" |
| Decisions flat table | Ranked cards first; table in "All fields" |
| Policy page | Verdict + controls + triggers first; original below |
| Dead state (`MRM_UI_KEYS.invSum`, `fCat`, `_focusQ`, unused column defs, `mrmEstate*`, `mrmFacetsHtml`) | Left in app.js unused (zero-edit rule); listed for a later cleanup pass |

---------------------------------------------------------------------------------------------------
## 8. Considered and deferred (each with the gate that would earn it more room)

| Candidate | v5 home | Promote to its own pill/page when |
|---|---|---|
| Findings register (finding-grain) | Home Open High + Overdue; Models › Validation lens (Open High, Conditions); entry Validation view; Policy C4/C8 | every Tier 1–2 model carries structured findings with status (Phase C backfill) |
| Monitoring health grid | Models › Monitoring lens | ≥ 50% of performance checks on production models are measurable |
| Validation calendar | Models › Validation lens + `due90` chip | > 15 dated items per quarter |
| Lineage graph (SVG) | Tools Feeds → + reach; entry facts line | ≥ 30 of 33 entries declare their upstream |
| Change log page | Decisions › Recent changes (collapsed) | owner asks |
| Committee pack / print | — | owner asks (Home is already the pack; `@media print` is Phase C) |
| Compare "show differences only" | — | Phase C |
| Residual-risk rating | tier × rating grid stands in | the owner logs a residual-risk rule as a decision |

**Rejected:** composite health/trust/risk scores or letter grades; models × time RAG heat maps; drag-and-drop
dashboards; multi-role workflows, approvals, attestation campaigns; real-time panels; alert emails; ROI tabs; fairness packs.

---------------------------------------------------------------------------------------------------
## 9. Data layer

### 9.1 Builder: `sp500-dashboard/pipeline/build_mrm_hub.py` (new; stdlib only; ~450 lines)
- **Input:** `web/data/mrm_models.json`. **Outputs:** `web/data/mrm_hub.json` (atomic tmp + `os.replace`) and upsert of
  `data/mrm_hub_history.json` (private; not published — `build_public.sh` rsyncs `web/` only).
- **Run by** the dashboard shim `pipeline/engine_models.py`, in its own `try` right after `build_mrm_boot.main()`:
  a failure prints `WARN: build_mrm_hub failed (…)` and never fails the engine step. Also runnable alone:
  `python3 pipeline/build_mrm_hub.py [--check] [--no-history]` (`--check` prints verdicts, actions, KRIs, controls and
  self-checks, writes nothing, exits 0).
- **Pure functions** (unit-testable, one per §4 row): `rating_class(m)`, `open_counts(m) -> (H|None, M|None, L|None, known)`,
  `raised(m)`, `conditions(m, run)`, `last_validation(m)`, `changed(m)`, `stale(m, as_of)`, `mon(m, policy)`,
  `fwd(m)`, `lineage(models)`, `why_tool(m, policy)`, `tool_findings(m)`, `reasons(m, …)`, `actions(…)`, `kri(…)`,
  `tier_rating(…)`, `controls(…)`, `trigger_rows(…)`, `suggested(…)`, `changes(…)`, `verdicts(…)`, `blind_spots(…)`,
  `chips(…)`.
- **Feature-detects engine fields** (Phase B): `summary.rating_class`, `validation.open_counts`/`status_known`,
  reconciled `cadence.last_validation` (+`_source`), `conditions[].status_class`. Same rules, so no number changes
  except the 8 reconciled next-due dates.
- **Self-checks** (printed; WARN, never fail): Σ known open High == `summary.open_high`; models + tools == `len(models)`;
  rating histogram sums to n; every id in actions/lineage exists; no `UNRECOGNISED` rating; file ≤ 40 KB raw.
  Print one line: `hub: 33 entries · needs 9+0 · open High 14 = engine 14 · 27.4 KB`.

### 9.2 `web/data/mrm_hub.json` schema (v1) — the contract every JS lane reads

```jsonc
{
  "schema": 1,
  "built_at": "2026-09-25T12:05:00+08:00",
  "run_date": "2026-09-25", "as_of": "2026-09-24",
  "src": { "run_date": "2026-09-25", "as_of": "2026-09-24", "n": 33, "open_high": 14, "alerts": 2, "decisions_open": 6 },
  "counts": { "models": 22, "tools": 11, "prod_models": 13, "prod_tools": 11, "ranked": 7,
              "decisions_open": 6, "needs_models": 9, "needs_tools": 0 },
  "policy": { "version": "1.1", "effective": "2026-09-03",
              "materiality_levels": ["High","Medium","Low"], "complexity_levels": ["High","Medium","Low"],
              "tier_matrix": { "High|High": 1, "...": 4 },
              "cadence": { "1": { "retrain_months": 1, "revalidate_months": 6, "monitor": "…" }, "...": {} },
              "triggers": [ { "id": "psi_breach", "name": "…", "family": "performance", "severity": "red",
                              "threshold": "…", "watch_at": "…", "action": "…" } ] },
  "verdicts": { "home": "…", "models": "…", "models_monitoring": "…", "tools": "…", "policy": "…", "decisions": "…" },
  "home_dot": "red",                                   // worst red/amber action severity, or null
  "actions": [ { "rank": 1, "sev": "red", "kind": "exception", "ids": ["M-005"], "tier": 2,
                 "title": "In production while rated NOT VALIDATED", "detail": "<full rating string>",
                 "clauses": ["outputs 7 sessions stale"], "since": "2026-09-03", "age_days": 22,
                 "action": "Log a time-boxed exception in Decisions, or take it out of production (policy §5)",
                 "href": "#mrm/M-005/validation" } ],
  "kri": [ { "key": "exceptions", "label": "In production without a usable rating", "value": 2, "denom": 13,
             "sub": "M-005 T2 · M-010 T3", "sev": "red", "tip": "<definition, denominator, policy §>",
             "href": "#mrm/models/validation/exception", "spark": null, "trend_from": "2026-09-25", "runs": 1 } ],
  "matrix": { "High|Medium": ["M-002"], "Medium|High": ["M-001","M-006","M-008","M-021","M-022"], "...": [] },
  "matrix_href": { "High|Medium": "#mrm/models/overview/mx-hm", "Medium|Low": "#mrm/tools/mx-ml" },
  "tier_rating": { "cols": ["FIT","LIMITED","NOT FIT","NOT RELIABLE","NOT VALIDATED"],
                   "rows": [ { "tier": 2, "obligation": "quarterly retrain · 12-month re-validation · monthly PSI + outcome loop",
                               "counts": { "FIT": 0, "LIMITED": 8, "NOT FIT": 1, "NOT RELIABLE": 0, "NOT VALIDATED": 2 },
                               "prod": { "NOT VALIDATED": ["M-005"] },          // cells whose text turns --bear
                               "tools": [], "total": 11,
                               "next_due": { "id": "M-004", "kind": "retrain", "date": "2026-11-14" } } ] },
  "chips": { "models": [ { "id": "attn", "label": "Needs action", "n": 9, "visible": true, "tip": "…",
                           "lens": null, "sort": null } ],
             "tools":  [ { "id": "reach12", "label": "Feeds a Tier 1–2 model", "n": 6, "visible": true, "tip": "…" } ] },
  "coverage": { "psi": "measurable 1 of 22 · watch 1", "outcome": "measurable 0 of 22 · 21 not wired · 1 waiting for labels",
                "panel": "3 of 22 (1 in production)", "fresh": "7 ranked · 3 stale", "policy": "met 0 of 12 production Tier 1–3" },
  "entries": { "M-005": {
      "cls": "model", "tier": 2, "status_kind": "production", "sub": "Model · Rule",
      "rc": "NOT VALIDATED", "rating_full": "NOT VALIDATED (structure, direction, strikes) — FIT FOR LIMITED USE (vol-regime legs only)",
      "usable": false, "exception": true,
      "oh": null, "om": null, "status_known": false, "raised": { "H": 1, "M": 4, "L": 2, "other": 0 },
      "lv": "2026-09-03", "lv_alt": "2026-08-14", "nv": "2027-08-14", "nr": null,
      "chg": null,                                        // or { "v": "v1.1", "date": "2026-09-24" }
      "cond": { "n": 4, "open": 3, "standing": 1, "closed": 0, "dated": 0, "overdue": [], "due30": 0, "next_due": null },
      "stale": { "as_of": "2026-09-15", "behind": 7, "freq": "daily" },   // null when fresh or no ranked list
      "mon": { "psi": "na", "psi_val": null, "psi_since": null, "outcome": "na", "outcome_reason": "not_wired",
               "panel": null, "worst": "none", "perf_measured": 0, "perf_of": 3,
               "policy_req": "PSI + outcome loop", "policy_met": false },
      "fwd": { "n": 4, "mean_excess": -1.7, "beat": 1 },
      "feeds": [], "fed_by": ["M-004","M-007","M-010","T-005","T-006"], "reach": [], "reach_min_tier": null, "blast": 999,
      "why_tool": null, "override": false, "as_model": false, "tool_findings": null,
      "decision": null,                                   // or { "id": "D-004", "age_days": 22 }
      "due": null,                                        // or { "kind": "retrain|validation|condition", "ids": ["C2"], "date": "…", "days": 50 }
      "reasons": [ { "kind": "exception", "sev": "red", "text": "In production, not validated" },
                   { "kind": "stale", "sev": "amber", "text": "Outputs 7 sessions stale" } ],
      "needs_text": "In production, not validated", "sev": "red", "attn": 2,
      "chips": ["attn","prod","unusable","exception","stale","t2","t2-notvalidated","mx-mm"],
      "facts": ["fed_by","stale","lv_alt"] } },           // which facts-line parts apply (views lane renders them)
  "controls": [ { "id": "C3", "name": "Production needs a usable rating", "sec": "§5", "applies": "production models",
                  "evidence": "status_kind, rating class", "met": 11, "of": 13, "failing": ["M-005","M-010"],
                  "state": "not_met", "note": null } ],
  "trigger_rows": [ { "id": "outcome_floor", "name": "…", "family": "performance", "rule": "…", "watch_at": "…",
                      "threshold": "…", "severity": "red", "action": "…", "meas_models": 0, "meas_tools": 0,
                      "firing": [], "not_measurable": { "waiting_labels": 1, "not_wired": 21, "n/a": 11 } } ],
  "decisions": [ { "id": "D-001", "model_id": "M-002", "tier": 1, "title": "…", "opened": "2026-09-03", "age_days": 22,
                   "recommendation": "…", "question": "…", "options": ["…"] } ],
  "suggested": [ { "kind": "exception", "id": "M-005", "title": "…", "question": "…", "basis": "policy §5; PRA SS1/23 5.3",
                   "stub": { "id": "D-007", "model_id": "M-005", "title": "…", "question": "…", "options": ["…"],
                             "recommendation": "", "status": "open", "opened": "2026-09-25" } } ],
  "changes": [ { "date": "2026-09-24", "id": "M-006", "kind": "version", "text": "v1.1 — …" } ],   // last 30 days
  "changes_older": 34,
  "blind_spots": ["Outcome loop wired on 0 of 33 entries (M-001 waits for labels until 2027-09-01)", "…"]
}
```

Budget ≤ 40 KB raw (~8 KB gzip); fetched only by the Model Hub. `mrm_models.json` and `mrm_boot.json` are unchanged.

### 9.3 History: `sp500-dashboard/data/mrm_hub_history.json` (private)
Columnar `{fields: [...], rows: [[...]]}`; upsert by `run_date` (same-day rerun replaces its row); cap 730 rows; atomic
write. Fields: `run_date, as_of, models, tools, exceptions, exceptions_denom, overdue, open_high, status_known, monitored,
monitored_denom, psi_on, stale, ranked, decisions_open, decisions_oldest, needs_models, needs_tools, checks_measurable,
checks_total, rc_fit, rc_limited, rc_notfit, rc_notreliable, rc_notvalidated`. The last 30 values of each KRI key are
copied into `kri[].spark` once ≥ 7 rows exist; `trend_from` = first row's date. No backfill of risk metrics.

### 9.4 The only browser-side derivations (fallbacks when `mrm_hub.json` is missing)
- `mrmOpenCount(m, sev)`: observations with status → `validation.open_high` (High only) → `null`. Never `counts`, never `summary.open_high`.
- `mrmRatingShort(m)`: if `validation.rating` head starts "NOT FIT" → `NOT FIT`, else the original.
Both mirror the builder rules exactly; QA C17 compares them.

### 9.5 Freshness guard (browser)
`mrmhData()` compares `hub.src` with the loaded feed (`run_date`, `as_of`, `models.length`, `summary.open_high`,
`alerts.length`). On mismatch every hub page shows one muted banner: "Summary built from run {hub.run_date}; the feed is
run {env.run_date}. Numbers may lag — re-run pipeline/engine_models.py." The hub keeps using its (consistent) summary.
If `mrm_hub.json` is absent: Home says "The estate summary has not been built on this deploy (pipeline/build_mrm_hub.py)",
shows the original `mrmMatrixHtml(mrmModels())` once the feed loads, and links to Models/Tools; list pages render with
"—" in hub columns, no chips, sort by id.

---------------------------------------------------------------------------------------------------
## 10. BUILD LANES

Four parallel lanes, each owning distinct files, then **one integration step** in the main session. No lane edits
`app.js`, `styles.css`, `company.*`, `mrm_models.json`, `mrm_boot.json`, or anything in `model-risk-platform/` (Phase B
is separate, §10.8). Every lane: snapshot + md5 before editing any pre-existing file; `node --check` / `py_compile` on
its outputs; never pushes to git (the main session commits).

### 10.1 Lane map

| Lane | Owns (only these files) | Depends on |
|---|---|---|
| **DATA** | NEW `sp500-dashboard/pipeline/build_mrm_hub.py`; EDIT `sp500-dashboard/pipeline/engine_models.py` (shim: one `try` block); generates `web/data/mrm_hub.json`, `data/mrm_hub_history.json`; OPTIONAL EDIT `sp500-dashboard/pipeline/qa_checks.py` (C17) | the feed |
| **CORE** | NEW `sp500-dashboard/web/mrm_hub.js`, NEW `sp500-dashboard/web/mrm_hub.css` | §9.2 schema; LISTS/VIEWS globals by name at call time |
| **LISTS** | NEW `sp500-dashboard/web/mrm_hub_lists.js`, NEW `sp500-dashboard/web/mrm_hub_lists.css` | §9.2 schema; CORE helpers |
| **VIEWS** | NEW `sp500-dashboard/web/mrm_hub_views.js`, NEW `sp500-dashboard/web/mrm_hub_views.css` | §9.2 schema; CORE helpers |
| **INTEGRATION** (main session, last) | EDIT `sp500-dashboard/web/index.html`; `app.js` only under the §10.7 exception | all lanes |

DATA writes `mrm_hub.json` as its **first milestone** so the JS lanes can test against real data. JS lanes smoke-test
without touching index.html by injecting their scripts in the browser console at `http://127.0.0.1:8799/#mrm`
(`document.head.append(Object.assign(document.createElement('script'),{src:'mrm_hub_lists.js?t='+Date.now()}))`, in the
load order of §10.6).

### 10.2 Load order and install protocol
index.html loads, after `company.js`: `mrm_hub_lists.js` → `mrm_hub_views.js` → `mrm_hub.js` (core **last**). LISTS and
VIEWS files only *define* global functions at load (no side effects, no wraps, no mutation of app constants). CORE, when
it executes, runs the install synchronously:
1. Guard: `if (window.__mrmHub) return;` then verify every hook target is a function (`mrmParseHash, mrmApplyRoute,
   mrmHash, mrmGo, mrmTopHtml, mrmTopAlertsHtml, mrmInventoryHtml, mrmKpiBlockHtml, mrmTbarHtml, mrmColKeys, mrmInvRow,
   mrmRefreshInventory, mrmClearFilters, mrmWidenScopeFor, mrmOpenCount, mrmRatingShort, mrmVerdictStripHtml,
   mrmPolicyHtml, mrmDecisionsHtml, mrmMatrixHtml, mrmFetch`) and that `TABS.mrm`, `MRM`, `MRM_FLAGS`, `MRM_INV_DEFS`,
   `MRM_COL_SETS` exist. Any missing → `console.warn('[mrm-hub] not installed: …')` and **install nothing**.
2. Create `MRM.hub` (§10.4); insert `'NOT FIT'` after `'LIMITED'` in `MRM_RATE_ORDER`.
3. If `typeof mrmhListInstall === 'function'` → call it (LISTS mutates app constants here, never at load).
4. Apply all wraps (§10.3) in one `try`; each wrapper carries `._hub = true`.
5. Nav capture listener; one delegated click listener on `#table-wrap` (§10.5).
6. Boot: `r = mrmParseHash(window.MRM_BOOT_HASH || '')` (wrapped parser) → if a hub view, `mrmApplyRoute(r)`; else if no
   stash and `MRM.view === 'inventory'` → `MRM.view = 'home'`. Start `mrmhLoad()` if `state.tab === 'mrm'`. If
   `state.tab === 'mrm'` → `render()`.
Every call from CORE into LISTS/VIEWS is guarded `typeof fn === 'function'`; if absent, CORE falls back to the original
app function (Models/Tools then show the v4 inventory with the scope pinned; Policy/Decisions show the originals).

### 10.3 Hook table (CORE owns every wrap; wrappers are `const o = X; X = function (...a) {…}`)

| app.js global | Wrapper behaviour | Delegates to |
|---|---|---|
| `mrmParseHash(h)` | §3.2/§3.3 grammar → `{view:'home'}` · `{view:'models', lens, chip}` · `{view:'tools', chip}`; legacy `inventory` mapped; else `o(h)` | — |
| `mrmApplyRoute(r)` | hub views → `mrmhEnterSeg(view, {lens, chip})`; else `o(r)` (and on `model`, remember the entry's class for "← Models/Tools") | — |
| `mrmHash()` | home → `#mrm/home`; models → `#mrm/models/${MRM.cols}${chip?'/'+chip:''}`; tools → `#mrm/tools${chip?'/'+chip:''}` (chip = the active `hview` flag, else `MRM.hub.pendingChip`); else `o()` | — |
| `mrmGo(view,id,sub)` | `view==='inventory'` → last segment (or the current entry's class) | — |
| `TABS.mrm.build` (captured ref) | every call: `mrmhLoad()` (idempotent). View home ∧ feed not loaded → return `{rows:[], _mrm:'hub', as_of: hub.as_of}`; once `noteSession(hub.as_of)` (set `MRM._noted`); idle-prefetch `mrmLoad()` (`requestIdleCallback`, else `setTimeout(1500)`). Otherwise the original `mrmBuildEnv()` | — |
| `TABS.mrm.custom` (captured ref) | view home → `chunkReset()`; `<div class="mrm">${mrmTopHtml(env)}${mrmhHomeHtml()}</div>` + `setTimeout(mrmAfterRender, 0)` (+ `replaceState('#mrm/home')` while the feed is not loaded, since `mrmAfterRender` only writes the hash once it is); else `mrmHtml(env)` with "← Inventory" rewritten to "← Models"/"← Tools" | CORE Home |
| `mrmTopHtml(env)` | §3.1 pill row (counts from `mrmhData().counts`, else `mrmCounts()`/`mrmDecOpenN()`). Keeps the original classes `.mrm-top`, `.mrm-title`, `.mrm-nav` (pill container — `mrmRefreshInventory` updates the Compare count through `.mrm-nav [data-mrm-view="compare"]`), `.mrm-pill(.active)`, `.mrm-fresh` | — |
| `mrmTopAlertsHtml()` | `''` | — |
| `mrmInventoryHtml()` | home → `mrmhHomeHtml()`; models/tools → `mrmhListPageHtml(seg)`; `inventory` → enter last segment first | LISTS |
| `mrmKpiBlockHtml(ms)` | models/tools → `mrmhListHeadHtml(seg)`; else `o(ms)` | LISTS |
| `mrmTbarHtml()` | models/tools → `mrmhListTbarHtml(seg)`; else `o()` | LISTS |
| `mrmColKeys()` | models/tools → `mrmhListColKeys(seg, MRM.cols)`; else `o()` | LISTS |
| `mrmInvRow(m)` | `Object.assign(o(m), mrmhListRowExtras(m))` | LISTS |
| `mrmRefreshInventory()` | re-pin `MRM.scope`; hub seg ∧ no `#mrm-inv` → `render()`; else `o()`; then `mrmhSyncHash()` | — |
| `mrmClearFilters()` | `o()`; re-pin scope; drop hub chip flags; `mrmRefreshInventory()` | — |
| `mrmWidenScopeFor(l)` | no-op on hub segments; else `o(l)` | — |
| `mrmOpenCount(m, sev)` | `mrmhE(m.id)` → `oh`/`om`/`ol` (null = not recorded); no entry → §9.4 fallback | — |
| `mrmRatingShort(m)` | `mrmhE(m.id).rc`; no entry → §9.4 fallback | — |
| `mrmVerdictStripHtml(m)` | `mrmhViewStripFix(o(m), m) + mrmhViewFactsHtml(m)` | VIEWS |
| `mrmPolicyHtml()` | `mrmhViewPolicyHeadHtml() + o() + mrmhViewPolicyTailHtml()` | VIEWS |
| `mrmDecisionsHtml()` | `mrmhViewDecisionsHtml(o())` | VIEWS |

Nothing else in app.js is wrapped. `mrmAfterRender`, `mrmSetCols`, `mrmFixSort`, `mrmToggleFlag`, `mrmDropFilter`,
`mrmInvRows`, `mrmInvTableHtml`, `mrmFiltersRowHtml`, `mrmCmpBarHtml`, `mrmMatrixHtml`, `mrmSegHtml` are *called* as-is.

### 10.4 Shared state (`MRM.hub`, created and written only by CORE; LISTS/VIEWS read it)

```js
MRM.hub = {
  data: null,            // parsed mrm_hub.json (raw); read through mrmhData()
  loading: null,         // promise
  stale: false,          // freshness guard result (§9.5)
  seg: null,             // 'home' | 'models' | 'tools' | null (non-hub views)
  lastSeg: 'models',     // target of "← Inventory"/mrmGo('inventory')
  pendingChip: null,     // {seg, chip} parsed from a hash before mrm_hub.json arrived; applied (+ render) on arrival;
                         // mrmHash() writes it back meanwhile so mrmAfterRender never drops it from the URL
  more: false,           // More filters open (persisted 'dash-mrm-hub-more')
  segState: {            // per-segment snapshot of the MRM filter keys, swapped by mrmhEnterSeg
    models: { q:'', fStatus:'', fTier:'', fRegion:'', fUsed:'', fClass:'', fFreq:'', fRating:'', flags:[],
              sort:{ key:'_hAttn', dir:'asc' }, group:'none', cols:'overview', _closed:{} },
    tools:  { …same…, sort:{ key:'_hBlast', dir:'asc' }, cols:'overview' } },
};
```
The active chip is the single `MRM.flags` entry whose `MRM_FLAGS[k].excl === 'hview'`. `MRM.scope` is pinned to
`'model'`/`'tool'` on Models/Tools. `MRM.view` takes the new values `home`, `models`, `tools`. Density stays global.

### 10.5 Global function contracts

**CORE exports** (in `mrm_hub.js`):
| Function | Returns |
|---|---|
| `mrmhData()` | parsed summary object or `null` (not loaded / absent); sets `MRM.hub.stale` |
| `mrmhE(id)` | `mrmhData().entries[id]` or `null` |
| `mrmhSeg()` | `'home' \| 'models' \| 'tools' \| null` |
| `mrmhLoad()` | Promise (idempotent); fetches `mrm_hub.json` via `mrmFetch`; on arrival: `mrmhListSyncDefs()`, apply `MRM.hub.pendingChip`, and if `state.tab==='mrm'` → `render()` |
| `mrmhEnterSeg(seg, {lens, chip, reset})` | void; swaps `MRM.hub.segState`, pins scope, applies chip (+ its lens/sort) |
| `mrmhSyncHash()` | void; `history.replaceState` to `mrmHash()` if different |
| `mrmhVerdictHtml(text, extraLineHtml?)` | `<p class="mrmh-verdict">…</p>` (bold lead = text before the first " — " or ":"; ids → `mrmhIdsHtml`) |
| `mrmhIdsHtml(text)` | escaped text with `M-###`/`T-###` → `mrmBadge(id)` and `D-###` → `<a class="mrmh-dec" href="#mrm/decisions">` |
| `mrmhDotHtml(sev)` | `<span class="mrmh-dot mrmh-dot-red\|amber\|grey"></span>` or `''` |
| `mrmhStateHtml(state, tip)` | `<span class="mrmh-state mrmh-state-<state>" title="…">word + dot</span>`; `na` → `<span class="mrmh-na">—</span>` |
| `mrmhBannerHtml()` | stale / not-built banner or `''` |
| `mrmhHomeHtml()` | the Home page body (§6.1) |

**LISTS exports** (in `mrm_hub_lists.js`; pure, never throw — wrap bodies in try/catch returning `''`/`{}`/defaults):
| Function | Returns / effect |
|---|---|
| `mrmhListInstall()` | pushes `['validation','Validation'],['monitoring','Monitoring']` into `MRM_COL_SETS`; adds `h_*` defs to `MRM_INV_DEFS`; defines `mrmhListChipFlag` flags lazily. Called once by CORE |
| `mrmhListPageHtml(seg)` | `<div class="mrmh-list mrmh-list-{seg}[ mrmh-list-more-open]">` + `<div id="mrm-kpi">${mrmhListHeadHtml(seg)}</div>` + row 1 (`#mrm-q`, `<span class="mrm-tbar" id="mrm-tbar">${mrmhListTbarHtml(seg)}</span>`) + row 2 selects (`.mrm-controls.mrm-ctl-row2.mrmh-list-selects`, app ids `#mrm-f-*`) + (models) `mrmCmpBarHtml()` + `<div id="mrm-inv">${mrmInvTableHtml()}</div></div>` |
| `mrmhListHeadHtml(seg)` | `mrmhBannerHtml()` + verdict + chip bar + `mrmFiltersRowHtml()` |
| `mrmhListTbarHtml(seg)` | lens seg (models only) + `<button type="button" class="mrmh-list-morebtn" data-hub-more="1">More filters ▾</button>` + `<span class="mrmh-list-moreonly">` Group + Density `</span>` + count |
| `mrmhListColKeys(seg, lens)` | `string[]` (§6.2/§6.3) |
| `mrmhListRowExtras(m)` | `{_hAttn, _hSev, _hDue, _hRc, _hLv, _hChg, _hOpenH, _hCondOver, _hWorst, _hPol, _hFwd, _hBlast, _hChips}` (numbers or ISO strings; `_hAttn`/`_hBlast` default 999; others `null`) |
| `mrmhListChipFlag(chip, seg)` | `'h:'+chip` after ensuring `MRM_FLAGS['h:'+chip] = {label, excl:'hview', test: r => (r._hChips\|\|[]).includes(chip)}`; `null` if the chip is not in `mrmhData().chips[seg]` |
| `mrmhListChip(chip, seg)` | the chip catalogue entry (`{id,label,n,visible,tip,lens,sort}`) or `null` |
| `mrmhListLenses(seg)` | `[['overview','Overview'],['validation','Validation'],['monitoring','Monitoring']]` for models; `[]` for tools |
| `mrmhListSyncDefs()` | refreshes Monitoring column header tooltips from `mrmhData().coverage`; CORE calls it after each data load |

**VIEWS exports** (in `mrm_hub_views.js`; same purity rule):
| Function | Returns |
|---|---|
| `mrmhViewPolicyHeadHtml()` | verdict + controls table + triggers table (§6.6 A, B); `''` without data |
| `mrmhViewPolicyTailHtml()` | `<details>` changelog + PSI bands (from `mrmPolicy()`) |
| `mrmhViewDecisionsHtml(origHtml)` | verdict + ranked cards + suggested (with `data-hub-copy="<i>"` buttons) + recent changes `<details>` + `<details><summary>All fields</summary>${origHtml}</details>`; without data → `origHtml` |
| `mrmhViewFactsHtml(m)` | `<div class="mrmh-view-facts">…</div>` or `''` |
| `mrmhViewStripFix(html, m)` | `html` with "0 open High" → "open High not recorded" when `mrmhE(m.id).status_known === false` |

### 10.6 Attributes, classes, events

**Attributes handled by CORE's single `#table-wrap` click listener** (gated `state.tab === 'mrm'`; registered after app.js's, so app handlers run first and fall through for these buttons):
- `data-hub-chip="<chip>"` → toggle the segment chip (single-select; apply its lens/sort), `mrmRefreshInventory()` (lens change → `mrmSetCols`), `mrmhSyncHash()`.
- `data-hub-more="1"` → toggle `MRM.hub.more`, toggle class `mrmh-list-more-open` on `.mrmh-list`, persist. No render.
- `data-hub-copy="<index>"` → `navigator.clipboard.writeText(JSON.stringify(data.suggested[i].stub, null, 2))`; button text "copied" for 2 s.
All Home and verdict navigation uses plain `<a href="#mrm/…">` (the existing mrm hashchange listener routes).

**Attributes handled by app.js (reuse as-is):** `data-mrm-open`, `data-mrm-view`, `data-mrm-cols`, `data-mrm-den`,
`data-mrm-group`, `data-mrm-fx`, `data-mrm-clear`, `data-mrm-cmp`, `th[data-mrm-sort]`, `tr[data-mrm-row]`,
`#mrm-q`, `#mrm-f-*`. Hub markup never uses `data-mrm-flag`, `data-mrm-est*`, `data-mrm-fac`, `data-mrm-scope`.

**Nav:** `document.querySelectorAll('.nav-item[data-tab="mrm"]').forEach(b => b.addEventListener('click', () => { MRM.view = 'home'; }, true))` — on the same element, registered after app.js's capture listener.

**CSS ownership** (each lane styles only its own prefix, in its own file; all selectors under `.mrm`; tokens only —
`--text --muted --border --panel --bg --hover --accent --accent-soft --bear --amber --bull --grey-chip --row-border`;
no hex/rgb literals; no filled cells; `.mrm-tw-inv` untouched so sticky headers work; no page-level horizontal scroll at 375 px):
- CORE `mrm_hub.css`: shared primitives `.mrmh-verdict`, `.mrmh-dot`, `.mrmh-dot-red|amber|grey`, `.mrmh-state`,
  `.mrmh-state-watch|breach|ok`, `.mrmh-na`, `.mrmh-muted`, `.mrmh-sub` (muted 2nd line in a cell), `.mrmh-red-text`,
  `.mrmh-amber-text`, `.mrmh-chipbar`, `.mrmh-chip`, `.mrmh-chip.on`, `.mrmh-banner`, `.mrmh-id`, `.mrmh-dec`,
  `.mrmh-mx-tool`, top-bar `.mrmh-top-*`, Home `.mrmh-home-*` (`-acts`, `-act`, `-more`, `-kri`, `-kri-cell`, `-spark`,
  `-grids`, `-grid`, `-tr`, `-blind`).
- LISTS `mrm_hub_lists.css`: `.mrmh-list-*` (`.mrmh-list`, `-head`, `-morebtn`, `-moreonly`, `-selects`, `-feeds`, `-reach`,
  `-why`, …) including `.mrmh-list:not(.mrmh-list-more-open) .mrmh-list-selects, … .mrmh-list-moreonly {display:none}`.
- VIEWS `mrm_hub_views.css`: `.mrmh-view-*` (`-ctl`, `-trig`, `-dec`, `-sugg`, `-chg`, `-facts`, `-copy`).
Dots: 7 px circles; red = `--bear`, amber = `--amber`, grey = `--muted`.

### 10.7 INTEGRATION step (main session, after the four lanes pass their own checks)
1. Snapshot `web/index.html` and record its md5 (peers edit it).
2. Insert directly before `<script src="app.js?v=…">` (next to the `CV_BOOT` stash):
   `<script>try{if(/^#mrm(\/|$)/.test(location.hash))window.MRM_BOOT_HASH=location.hash;}catch(e){}</script>`
3. After `company.css?v=…`: `<link rel="stylesheet" href="mrm_hub.css?v=1">`, `mrm_hub_lists.css?v=1`, `mrm_hub_views.css?v=1`.
4. After `company.js?v=…`: `<script src="mrm_hub_lists.js?v=1"></script>`, `mrm_hub_views.js?v=1`, `mrm_hub.js?v=1` (core last).
5. `app.js` is **not** edited. Exception, only if an acceptance check proves a hook cannot work by rebinding: apply the
   matching ≤ 3-line edit from the audit's direct-edit list (parser whitelist, `mrmHash` branch, nav capture target,
   `mrmRefreshInventory` absent-table branch), md5-checked against `ceb67317e51489b34451af7f927d1590`, and bump `app.js?v=`.
6. Run `python3 pipeline/engine_models.py` (or `build_mrm_hub.py` alone) and the §11 checks at `http://127.0.0.1:8799/`.
7. Bump `?v=` on every later edit of any hub file (standing cache-buster rule).
8. Publish per the standing rule: if `.deploy-hold` is absent, run `deploy_public.sh`; if present, stop at localhost.
   (`build_public.sh` rsyncs all of `web/`, so the new files ship; `data/mrm_hub_history.json` stays private.)
9. Commit (main session only), update the project state/memory note.

### 10.8 Phase B (later, separate, not part of the parallel build): engine hunk in `model-risk-platform/pipeline/engine_models.py`
One md5-checked hunk (peers edit this file; md5 at spec time `67567e54…`, observations block ~L905–921):
- **E1** keep card observations: `obs = synthesis_rows or val.get("observations") or []` + `status_class` (restores 19 findings on M-021, 29 on M-022; +~21 KB).
- **E2** `validation.open_counts {High,Medium,Low}|null`, `validation.status_known`, `validation.raised_counts`; set
  `validation.summary.open_high = null` and verdict-strip text "open High not recorded" when unknown.
- **E3** `summary.rating_class` (§4 rule; `rating_short` kept for back-compat).
- **E4** `cadence.last_validation = max(card, validation.date)` + `last_validation_source`; recompute `next_validation`.
- Optional offset: cap `outputs_history[].picks` for rows with > 500 picks (M-021, −~190 KB) after confirming the Outputs view reads only basket + top 50.
Acceptance: `build_mrm_hub.py --check` identical before/after except the 8 reconciled next-due dates.
**Phase C (data entry):** structured findings with status on the other 30 cards; `classification.upstream[]` for the 15
isolated entries; `decisions[].due/impact`; the 13 placeholder version summaries; `status_kind = "validated"` for M-019.

### 10.9 What must NOT change
- `web/app.js` (md5 `ceb67317…` unless a peer changed it — hub work never writes it), `web/styles.css`, `company.js/css`.
- The entry page and its six sub-views, docs viewer, observation table; Compare internals; the original Policy sections;
  the original Decisions table (moved into `<details>`, markup unchanged).
- The feed and boot files and their formats; the engine (Phase A); virtual watchlists; `mrmBadge` links; every other tab.
- Existing `data-mrm-*` handler semantics; entry-page and docs hash formats; localStorage keys already in use.
- The owner's palette: no new colours, no filled cells, the matrix tier tint as is.

---------------------------------------------------------------------------------------------------
## 11. Acceptance checks (http://127.0.0.1:8799, hard reload each time; values are today's — re-derive with `build_mrm_hub.py --check` when the feed changes; rule checks marked ◆ must hold on any data)

**Static**
1. ◆ `node --check web/mrm_hub.js`, `node --check web/mrm_hub_lists.js`, `node --check web/mrm_hub_views.js` pass; `python3 -m py_compile pipeline/build_mrm_hub.py` passes.
2. ◆ `python3 pipeline/build_mrm_hub.py --check` prints "open High 14 = engine 14" and no WARN; `mrm_hub.json` ≤ 40 KB; `mrm_boot.json` and `mrm_models.json` sizes unchanged by the hub build.
3. ◆ `md5 -q web/app.js web/styles.css` unchanged by this work; `grep -nE '#[0-9a-fA-F]{3,8}\b|rgba?\(' web/mrm_hub*.css` → nothing outside comments.

**Structure and routing**
4. `#mrm` → URL `#mrm/home`; `.mrmh-home` exists; pills `[...document.querySelectorAll('.mrm-top [data-mrm-view]')].map(b=>b.dataset.mrmView)` = `["home","models","tools","compare","policy","decisions"]`; Models pill contains 22, Tools 11, Decisions 6; no `.mrm-alerts`, no `[data-mrm-view="inventory"]` in the top bar.
5. On Home: `document.querySelectorAll('#mrm-inv, #mrm-q, .mrm-ctl-row2, [data-mrm-scope], [data-mrm-est], [data-mrm-estopen], [data-mrm-fac], [data-mrm-flag], .mrm-facets').length === 0`; exactly one `table.mrm-matrix` and one `.mrmh-home-tr`.
6. ◆ Reload each of `#mrm/home`, `#mrm/models/validation`, `#mrm/models/validation/due90`, `#mrm/models/monitoring`, `#mrm/tools/decision`, `#mrm/M-022/validation`, `#mrm/T-005`, `#mrm/M-001/docs/dev`, `#mrm/policy` → same view, same chip, same URL after the feed loads.
7. ◆ Legacy: `#mrm/inventory` → `#mrm/models/overview`; `#mrm/inventory/governance` → `#mrm/models/validation`; `#mrm/inventory/all/model` → `#mrm/models/overview`; `#mrm/inventory/governance/tool` → `#mrm/tools`; `#mrm/M-999` → Models overview.
8. ◆ From the Markets tab, the Model Hub nav item → Home. Back/forward: Home → Models → Monitoring lens → M-001 → Back ×2 returns to the Monitoring lens, then Models overview.
9. `#mrm/M-022/validation` shows "← Models" and returns to Models with earlier filters intact; `#mrm/T-005` shows "← Tools".

**Home values**
10. Verdict: exactly one `.mrmh-verdict`, ≤ 60 words, starts "9 models need action", contains M-005, M-010, M-022, M-021, ends "(oldest 22 days)."
11. Do next: 9 rows (6 visible + "Show all 9"); order M-005, M-010, M-022, M-021, Stale outputs, Changed since validation, M-001, Decisions, Monitoring gap; only row 1 has a red dot; rows 8–9 have no red/amber dot. Home pill dot is red.
12. Health cells: `2 / 13` (red dot), `4` (amber), `14` (amber), `0 / 12` (amber), `3 / 7` (amber), `6` (no dot); with fewer than 7 history rows each shows "trend from {first run date}" and no sparkline.
13. Matrix: 33 `.mrm-mx-id` chips, 6 of 9 cells occupied (1, 5, 6, 1, 7, 13); 11 chips carry `.mrmh-mx-tool`. Tier × rating totals 1 / 11 / 8 / 13 = 33; exactly two `.mrmh-red-text` counts (T2 NOT VALIDATED 2, T3 NOT VALIDATED 1).

**Click-through = number (the same-name rule)**
14. ◆ Click "In production without a usable rating" → `#mrm/models/validation/exception` → rows exactly M-005, M-010.
15. ◆ Click "Open High findings" → `#mrm/models/validation/openhigh` → rows M-022 (9), M-021 (5); Σ of the Open High column = 14 = `MRM.env.summary.open_high`.
16. Click "Overdue" → `#mrm/models/validation/overdue` → M-022 only, Conditions cell reads "4 past due…". Click "Stale outputs" → M-005, M-007, M-008. Click "Monitored as policy requires" → `#mrm/models/monitoring/monreq` → 12 rows (production Tier 1–3). Tier × rating cell "T2 · LIMITED 8" → 8 rows; matrix "Tier 2 · 5" → 5 rows M-001, M-006, M-008, M-021, M-022.

**Models**
17. `#mrm/models`: 22 rows; first ten `M-005, M-010, M-022, M-021, M-008, M-007, M-001, M-006, M-012, M-002`; M-005 Needs reads "In production, not validated" with a red dot and "+1"; chips "Needs action 9 · In production 13 · No usable rating 10 · Due ≤ 90 days 9"; no `[data-mrm-scope]`, no "Full"; `.mrmh-list-selects` hidden until More filters is clicked; count "22 of 22".
18. `#mrm/models/validation/due90`: 9 rows in order M-021, M-022, M-004, M-011, M-003, M-006, M-019, M-001, M-012. On `#mrm/models/validation` (no chip): M-004 Open High reads "not recorded (1 raised)"; M-001, M-006, M-012 show a Changed date; 8 rows (M-004, M-005, M-006, M-011, M-012, M-013, M-014, M-016) show "≠" on Last validated.
19. `#mrm/models/monitoring`: M-001 Drift "watch · 0.231"; every Outcome loop cell "—" with a "not measurable yet" tooltip; Worst reads "not monitored" on 19 rows; no hub cell has a non-transparent computed `background-color`.
20. ◆ Behaviour: pick "No usable rating" → 10 rows; Clear → 22 rows and still Models; set Tier = 2 on Models, open Tools (11 rows, no tier filter), return (Tier 2 still set); lens switch keeps `#mrm-q` text; chips act on one click with no dialog.

**Tools**
21. `#mrm/tools`: 11 rows; order starts T-001, T-002, T-005, T-006, T-007, T-010; headers include "Feeds →", "Why a tool", "Review", "Review findings", "Open decision"; no Rating column, no compare ticks, no lens control; T-005 Feeds shows 6 chips and "reaches 6 models · 3 Tier 2"; chips 6 / 4 / 1.

**Policy, Decisions, entry pages**
22. `#mrm/policy`: verdict "…5 of 10 controls met…"; controls table 10 rows (C3 "11 / 13" failing M-005, M-010; C4 and C9 "not measurable yet"); triggers table 6 rows each with action text; original sections below.
23. `#mrm/decisions`: cards D-001, D-004, D-003, D-005, D-002, D-006; Suggested lists M-005, M-010, M-001, M-006, M-012; the first Copy stub puts JSON with `"id": "D-007"` on the clipboard and shows "copied", no dialog; "All fields" holds the original table.
24. `#mrm/M-004/validation`: strip reads "open High not recorded"; Open High "not recorded". `#mrm/M-021`: rating chip NOT FIT. `#mrm/M-022`: facts line lists "4 conditions past due (C1, C2, C4, C5 · due 09-16)".

**Robustness, layout, theme**
25. ◆ Block `mrm_models.json` in DevTools and load `#mrm`: Home paints verdict, list, figures and both grids; the feed is requested only after Home painted (idle prefetch).
26. ◆ Stale guard: `MRM.hub.data.src.run_date='2000-01-01'; render()` → banner on Home and Models; reload clears it. Missing file (block `mrm_hub.json`) → Home "summary has not been built" note + original matrix after the feed loads; Models still lists 22 rows.
27. ◆ Fallback: remove the three hub script tags locally → the v4 inventory page works exactly as before.
28. ◆ At 375 px: Home, Models, Tools have no page-level horizontal scroll; tables scroll inside `.mrm-tw`; sticky headers still stick. Dark theme (OS and `data-theme="dark"`): every dot, chip and muted text legible.
29. ◆ `read_console_messages onlyErrors` across checks 4–28 → none.

---------------------------------------------------------------------------------------------------
## 12. Risks and mitigations
- **Captured references** (`TABS.mrm.custom/.build`): reassigned explicitly; everything else is hooked by global name.
- **Boot deep links scrubbed before the hub loads:** the inline `MRM_BOOT_HASH` stash; fallback converts `model:'home'|'models'|'tools'`.
- **Silent no-op refresh** when `#mrm-inv` is absent: the wrapped refresh calls `render()`.
- **Scope coupling** (Clear, class select, widen-scope): scope re-pinned after every mutator; per-segment state.
- **Two sources of a number:** one builder; the only JS fallbacks mirror it and QA C17 compares them.
- **Summary older than the feed** (engine run without the shim): fingerprint banner + QA C17 red.
- **M-019 "validated-not-deployed" counted as production** until Phase C sets `status_kind = "validated"` (denominators 13 → 12, 12 → 11).
- **Peers editing index.html / the shim / qa_checks.py:** snapshot + md5 + one small hunk each.
- **Owner palette:** red appears only for policy §5 on Tier 1–2 (today one dot, M-005, plus two red counts in the tier × rating grid).

---------------------------------------------------------------------------------------------------
## 13. Conflicts resolved (explicit)

| # | Question | design A | design B | design C | Decision and why |
|---|---|---|---|---|---|
| 1 | Pill count | 6 | 7 (+Findings) | 6 | **6** — the owner's ask and complaint; Findings folds into Models › Validation + Home, with a promotion gate (§8) |
| 2 | Header Alerts chip | remove | remove | keep | **Remove**; alerts are action rows; the Home pill carries one dot |
| 3 | Where derivations live | new builder → separate file | browser JS, boot block later | `hub` block inside `mrm_boot.json` | **Separate `mrm_hub.json` from a new dashboard-side builder** — one source (design A/design C) without adding ~14 KB to the boot file every tab loads; design C's fingerprint guard and self-checks added |
| 4 | Home lower half | tier key (text rows) | tier matrix + tier × rating | tier matrix + tier × rating | **Matrix + tier × rating grid** (design C layout) with design A's rule: red only where a production entry holds a NOT * rating |
| 5 | Home figures | 6 cells | 10-row scorecard | 6 tiles | **6 cells** (calmer); design C's exception framing for the first; design B's appetite limits stay a proposed decision |
| 6 | Monitoring figure | 1/9 (any panel) | PSI 1/9 · outcome 0/9 | 1 of 13 production | **"Monitored as policy requires" 0 / 12** — policy §4 literally; same definition as Policy C7; sub-line keeps PSI 1 / outcome 0 |
| 7 | "Needs action" | red/amber rows (9 models) | 11 classes incl. waiting/due | incl. decisions + due soon (10 + 4 tools) | **Red/amber only** (9 models, 0 tools); decisions are their own grey row and chip |
| 8 | Models column control | Overview\|Governance | 4 lenses | 5 lenses (keeps Full) | **3 lenses Overview\|Validation\|Monitoring**; Full retired; outcomes → Forward record column |
| 9 | Visible chips | 5 | 7 | 5 | **4** + link-only chips from Home |
| 10 | Selects | behind More filters | behind More filters | visible with segment counts | **Behind More filters, with segment counts**, built by LISTS from app element ids (not CSS-hiding the v4 row) |
| 11 | Tools sort | blast radius, tier-first | downstream count | tier-first key | **Tier-first blast radius**; ties by id |
| 12 | Findings page | fold | pill | lens | **Fold** (Validation lens columns); promotion gate = every Tier 1–2 model has structured status |
| 13 | Change log | defer | Decisions section | defer | **Collapsed section on Decisions** (cheap, audit trail, not in the way) |
| 14 | Policy controls | 9 rows | 12 rows | deferred | **10 rows** from policy text; unmeasurable ones say so and name the unlocking decision |
| 15 | Entry-page additions | lineage line | deps line + evidence checklist | facts line + strip fix | **Facts line + strip false-zero fix**; no per-entry evidence checklist (Policy has it) |
| 16 | Open-High fallback chain | obs → card → null | … → `summary.open_high` → null | never `summary.open_high` | **Never `summary.open_high`** (verified false 0 on 30 entries) |
| 17 | Legacy `#mrm/inventory/all` | → governance | → register | → models/all | **→ Models overview** (Full retired; default lens) |
| 18 | Chip in hash | yes | no (filters in memory) | no (reset + apply) | **Yes** (`#mrm/models/<lens>/<chip>`), with design C's reset-on-different-chip rule |
| 19 | CSS | one file | one file | one file | **One CSS file per JS lane** — lanes own their markup and styles, so no lane styles blind |
| 20 | Engine changes | optional Phase B | Phase 2 E1–E9 | increment 6 | **Phase B, separate, after launch**; builder feature-detects |

**Number corrections recorded:** trigger checks measurable 49 of 198 (not 43; not_measurable 149, not 155); live
monitoring panels on 1 of 13 production models (M-021, M-022 are research); `validation.summary.open_high` is a false
0 on 30 entries; ISO-dated conditions 25 (+1 "continuous"); conditions due ≤ 30 days 9 (M-021 7, M-022 2); styles.css is
now `?v=193`; platform engine md5 `67567e54…`.
