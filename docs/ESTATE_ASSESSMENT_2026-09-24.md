# Estate assessment — every model and tool on the site (2026-09-24)

Scope: the 33 Model Hub entries on markets.digantdc.com (22 models `M-001`…`M-022`, 11 tools `T-001`…`T-011`)
plus the two other site sections, Bonds & Credit (`/bonds/`) and Nation Tracker (`/nation/`). Not in scope: the
US AI Power Map, which runs on localhost only and is not on the site.

Sources: the Model Hub feed `web/data/mrm_models.json` (run 2026-09-24 12:10 SGT, data as of 2026-09-23), the QA
report `web/data/qa_report.json` (2026-09-24 09:57), each dataset's own `as_of`, the M-021/M-022 monitors, the
cockpit run status, and checks made on 2026-09-24 around 21:30 SGT. The live-site comparison, the options-ladder
history and the repo scan counts come from today's review session; every other number was read from those files.

## 1. Verdict

1. **Governance is current.** 33 entries; nothing overdue on retrain or re-validation; 0 card errors; 0 red alerts
   and 2 amber alerts (open High validation findings on M-021 and M-022); 6 owner decisions open.
2. **Equity, valuation and picks entries are fresh.** They were refreshed from the 2026-09-23 US close (run finished
   09:57 SGT), and the live site matches local (both serve `app.js?v=425`; the 21:00 gap job published today).
3. **The options family is frozen at 2026-09-15** (M-004 US branch, M-005 to M-010, T-005 US chains) because the
   IB Gateway is not running. Only the owner can start it (it needs a login). A watchdog now runs the chain as soon
   as it is up during a US session. 13 of the 14 red QA checks belong to this family.
4. **Validation results are mixed:** of 22 models, 1 is FIT FOR PURPOSE, 2 FIT WITH CONDITIONS, 9 FIT FOR LIMITED USE,
   4 NOT VALIDATED, 5 NOT RELIABLE (retired or context-only) and 1 NOT FIT (M-021, shadow scoring only).
5. **Replicability was the weakest area.** Before today: 32 of 33 entries had no GitHub link, no project had a
   `requirements.txt`, 4 of 7 project trees were not on GitHub, and tracked files held local paths. Each repo gets its
   fix in its own change set today; the new repos are private and are pushed after review.

## 2. Estate table

Freshness: **fresh** = data from the latest settled session for the entry's cadence; **stale** = behind it.
Open High = open High-severity validation findings; `–` = the card keeps no numbered finding log.

| ID | Name | Class · tier | Status | Rating (validation) | Last validation | Data (as_of) | Outputs on the site | Open High | Action today |
|---|---|---|---|---|---|---|---|---|---|
| M-001 | Moonshot Odds Model | Model ML · 2 | production | FIT FOR LIMITED USE — reliable with conditions | 2026-09-01 | fresh for a monthly model: scored 2026-09-06 on data to 2026-09-04; monitor amber | ranked list 2026-09-04: 66 pass the screen, core basket 20 (vintages 2026-09-01, 2026-09-04) | 0 | repo tidy-up (local paths, untracked results, requirements) |
| M-002 | Capital reverse-DCF & ROIC engine | Model structural · 1 | production | FIT FOR LIMITED USE — reliable with conditions | 2026-09-01 | fresh 2026-09-23 | none (columns in Markets ◆ Capital) | – | none; decision D-001 open |
| M-003 | Valuation Lens Suite | Model structural · 2 | production | FIT FOR LIMITED USE — context only | 2026-09-02 | fresh 2026-09-23 | none (◇ Valuation Models face) | – | none |
| M-004 | Options strategy tags (US + NSE) | Model rule · 2 | production | FIT FOR LIMITED USE — US vol branches only; NOT VALIDATED on NSE | 2026-09-03 | US **stale** 2026-09-15; NSE fresh 2026-09-24 | none (Options columns) | – | blocked: IB Gateway |
| M-005 | Options Picks structure selector | Model rule · 2 | production | NOT VALIDATED (structure, direction, strikes); FIT FOR LIMITED USE (vol-regime legs) | 2026-09-03 | **stale** 2026-09-15 | list frozen at 2026-09-15 (19 picks) | – | blocked: IB Gateway |
| M-006 | Option Lens Suite V/E/S/T/F/X | Model ML · 2 | production (4 of 6 cells hold) | FIT FOR LIMITED USE — V and T as rankers; E/S/F not validated | 2026-09-03 | **stale** 2026-09-15 | none (Option Pricer lens menu) | – | fix H-1: deploy rule + persisted coefficients (in progress); decision D-004 open |
| M-007 | Wing pricing — SHAPE × VOL | Model ML · 3 | production | FIT FOR LIMITED USE | 2026-08-13 | **stale** 2026-09-15 | list frozen at 2026-09-15 (141 rows) | – | blocked: IB Gateway |
| M-008 | Strategy Board | Model structural · 2 | research | NOT VALIDATED | 2026-08-30 | **stale** 2026-09-15 | list frozen at 2026-09-15 (25 rows) | – | fix 11 duplicate rows in the producer (in progress) |
| M-009 | Option Pricer models | Model structural · 3 | production | FIT FOR PURPOSE | 2026-08-30 | **stale** 2026-09-15 (inputs) | none | – | blocked: IB Gateway |
| M-010 | Dealer gamma / OI positioning | Model structural · 3 | production | NOT VALIDATED | 2026-08-15 | **stale** 2026-09-15 | none (OI tab) | – | blocked: IB Gateway |
| M-011 | Daily Picks — Two-Track Screen | Model rule · 2 | production | FIT FOR LIMITED USE | 2026-09-03 | fresh 2026-09-23 | 1 pick for 2026-09-23 | – | refreshed 09:57 |
| M-012 | High/Low Retest Strength | Model ML · 2 | production | FIT FOR LIMITED USE | 2026-09-03 | fresh (file stamp 2026-09-24) | none | – | add persisted, versioned coefficients (in progress) |
| M-013 | Pre-open Gap Board | Model rule · 4 | production | FIT FOR LIMITED USE | 2026-09-03 | fresh 2026-09-24 | none (Gap tab) | – | 21:00 gap job ran and published |
| M-014 | Swing Setup Score | Model ML · 3 | retired to heuristic | NOT RELIABLE | 2026-09-03 | fresh 2026-09-24 (heuristic still shown) | none | – | none |
| M-015 | Chart Pattern Scanner | Model rule · 4 | context-only | NOT RELIABLE | 2026-09-03 | fresh 2026-09-24 | none | – | none |
| M-016 | Candlestick Pattern Scanner | Model rule · 4 | context-only | NOT RELIABLE | 2026-09-03 | fresh 2026-09-24 | none | – | none |
| M-017 | Moving-Average S/R Episodes | Model rule · 4 | retired | NOT RELIABLE | 2026-09-03 | fresh 2026-09-24 | none | – | none |
| M-018 | Volume Climax Base Rates | Model ML · 4 | production-context | NOT VALIDATED | 2026-09-03 | fresh 2026-09-24 | none | – | none |
| M-019 | Realized-Volatility Forecaster | Model ML · 2 | validated, not deployed | FIT WITH CONDITIONS | 2026-09-04 | not scheduled (on demand; last build 2026-09-04) | none | – | none; deployment is an owner call |
| M-020 | Crash-Odds Model | Model ML · 3 | retired | NOT RELIABLE | 2026-09-04 | not scored (retired; last build 2026-09-04) | none | – | none |
| M-021 | Swing Target Odds Model | Model ML · 2 | validated — NOT FIT, shadow scoring only | NOT FIT | 2026-09-08 | fresh 2026-09-23; monitor GREEN | shadow list 2026-09-23: 2,236 pass the screen, core basket 10 | 5 | GitHub repo + registry link; repo tidy-up |
| M-022 | Swing Excess-Return Ranker | Model ML · 2 | validated (US) — non-US in SHADOW | FIT WITH CONDITIONS (US ranked list); NOT FIT as a book | 2026-09-17 | US fresh 2026-09-23, monitor GREEN; global monitor **RED** (Japan 6 days behind the panel) | shadow list 2026-09-23: 10 names | 9 | GitHub repo + registry link; 77MB cache taken out of git (staged); Japan lag being investigated |
| T-001 | Fundamentals pipeline & composites | Tool data · 4 | production | n/a (tool; reviewed) | 2026-09-01 | fresh 2026-09-23 | none | – | none; decision D-002 open |
| T-002 | Cost-of-capital calculator | Tool calculator · 3 | production | FIT FOR PURPOSE — with conditions | 2026-09-01 | fresh 2026-09-23 | none | – | none |
| T-003 | Countries board | Tool report · 4 | production | n/a (tool) | 2026-08-31 | fresh 2026-09-24 | none | – | none |
| T-004 | Sector rotation & leaderboard | Tool report · 4 | production | n/a (tool) | 2026-08-31 | fresh 2026-09-24 | none | – | none |
| T-005 | Options chain / IV / OI pipeline | Tool data · 3 | production | n/a (tool) | 2026-09-03 | US **stale** 2026-09-15; NSE fresh 2026-09-24 | none | – | watchdog daemon installed; decision D-003 open |
| T-006 | Options tag audit harness | Tool report · 3 | production | n/a (tool) | 2026-09-03 | re-run today: 2026-08-14 → 2026-08-24 (latest date whose 21-session outcome has closed) | none | – | re-run done 21:39; decision D-005 can now be closed |
| T-007 | IV history fetch | Tool data · 4 | production | n/a (tool) | 2026-09-03 | fresh 2026-09-23 (343,077 rows) | none | – | none |
| T-008 | IBD Scoreboard | Tool report · 4 | production | n/a (tool) | 2026-09-03 | fresh 2026-09-23 | none | – | none |
| T-009 | Paper Trade Tracker | Tool report · 4 | production (private) | n/a (tool) | 2026-09-03 | fresh 2026-09-23 | none | – | none |
| T-010 | Macro Gauges | Tool data · 4 | production | n/a (tool) | 2026-09-03 | fresh 2026-09-24 | none | – | none |
| T-011 | FX / Currencies Board | Tool calculator · 4 | production | n/a (tool) | 2026-09-03 | fresh 2026-09-24 | none | – | none; decision D-006 open |

Counts: tier 1 = 1, tier 2 = 11, tier 3 = 8, tier 4 = 13. Status: 24 production, 3 research, 3 retired, 3 context-only.
26 of 33 entries publish no ranked list on the Model Hub (they show inside their own tabs); 7 do.

## 3. Findings by family

### Equity and valuation (M-002, M-003, T-001 to T-004, T-010, T-011)

- All fresh from the 2026-09-23 close. The settled-close run took 212 minutes (06:25 → 09:57 SGT), exit code 0, and
  wrote `valuation.json` with 15,937 names.
- QA red: `valuation.json` shows 8 null-rate rises; the worst is the US cost-of-debt spread (40% → 97% empty).
  It is a known baseline artefact: the marginal cost-of-debt input needs a full post-raise quarter of data.
  It is not a new defect, but it keeps the gate red.
- QA amber: India has 916 of 1,086 rotation rows with a non-GICS sector string, so they drop off every sector board
  (T-004). India P/E empties rose from 5% to 10% (T-001). Three share-count checks (C16) are amber: 2 large lines have no float
  figure and are counted at 100% float, 5 A+H pairs use the fallback rule, and 26 A+H splits are estimates.
- The cockpit status file lists a `fetch_valuation` traceback that is not part of today's run (the close log shows
  none today). It is an old line carried forward, and it makes the status look worse than it is.
- Decisions open: D-001 (M-002 materiality High or Medium: tier 1 or 2), D-002 (T-001 feeds three models; should it
  be reviewed as a model?), D-006 (T-011's Trend chip carries a backtested fade signal).

### Picks and signals (M-011 to M-018, T-008, T-009)

- Fresh. Daily Picks published 1 name for 2026-09-23; the gap board ran for today's pre-open, and the 21:00 gap job
  published the site.
- M-014, M-015, M-016 and M-017 are NOT RELIABLE and correctly shown as retired or context-only. M-018 is still
  NOT VALIDATED after its 2026-09-03 review, and its `volume.json` has 15 small null-rate rises (amber) in European
  forward-return columns.
- M-012 has no persisted, versioned coefficients, so a later re-fit cannot be compared with the validated one. A fix
  is in progress today.
- T-008 (IBD Scoreboard) is amber: the W1 to W3 median alpha is below zero, meaning the tracked IBD picks currently
  lag SPY. T-009 (Paper) and the options-picks tracker show hit rates on cells with n < 30; read them as anecdotes,
  not statistics.

### Options (M-004 to M-010, T-005 to T-007)

- **Frozen at 2026-09-15.** Seven served files stopped there: `options.json`, `options_picks.json`,
  `option_lenses.json`, `options_strategies.json`, `options_wings.json`, `oi.json` and `models.json`. Cause: the
  IB Gateway on the API port is not running (connection refused). Before today's watchdog, 0 of 169 automated ladder
  runs completed in 18 trading days.
- What still works: NSE chains (`options_india.json`, 2026-09-24) and IV history (to 2026-09-23). The US branch of
  M-004 and everything downstream of the US chain are stale.
- QA reds from the freeze: C4 ×6 (six files 6 trading days behind); C3 ×5 null-rate rises (for example US `vrp`
  1% → 8% in `options.json`, US `vol_oi` 0% → 35% in `oi.json`, 11 columns in `options_strategies.json`, 1 in
  `options_wings.json`, 15 in `models.json`); C1 India (the options files covering India span 7 trading days).
  `options.json` also shows its row count falling (Korea 205 → 10, Hong Kong 87 → 3).
- Defects being fixed today, separate from the freeze:
  - M-006 H-1: the engine re-fits the HAR-RV regression on every run, but the validated object is the frozen
    2021-08 → 2024-08 fit. The fix adds a deploy rule and persisted coefficients (decision D-004).
  - M-008 / C5: `options_strategies.json` carries 11 duplicate rows (1.04%) on (symbol, structure, expiry). The fix
    is in the producer.
  - T-006: the audit was dated 2026-08-14 while its IV input ran into September. Re-run today, it is now dated
    2026-08-24, the last date whose 21-session outcome has closed (decision D-005).
- D-003 is still open: sampled open interest is a hard gate in M-004 and M-005.

### Standalone ML models (M-001, M-019, M-020, M-021, M-022)

| | M-001 Moonshot | M-021 Swing Target Odds | M-022 Swing Excess-Return |
|---|---|---|---|
| Rating | FIT FOR LIMITED USE | NOT FIT (shadow only) | FIT WITH CONDITIONS (US list); book NOT FIT |
| Scoring | monthly; last run 2026-09-06 (data 2026-09-04) | daily job; 11:11 today, exit 0 | daily job (the card's list cadence is weekly); 11:52 today (US), exit 0 |
| Monitor | amber: rolling 12-cohort AUC 0.826 and lift 4.16× green; adversarial AUC 0.665 amber; speculative-excess gate 0.859 amber (0.90 = stand aside) | GREEN: 2,906 scored, 2,236 pass the screen, 77% top-30 overlap with the prior list, score PSI 0.010 | US GREEN: 2,906 scored, 2,263 eligible, rank correlation 0.84 with the prior session. Global RED: Japan's as_of is 6 days behind the panel |
| Live outcomes | first 12-month vintage measurable from 2027-09 | 80 settled picks over 9 vintages: precision 92.5%, mean plan return +3.6% | 3 settled picks over 2 vintages: mean −18.2% net, all stopped out |
| Open High | 0 | 5 (V-01, V-02, V-04, V-05, V-06) | 9 (V-01 to V-06; F-V3-01, F-V3-12, F-V3-15) |

- M-001's speculative-excess gate is 0.04 below its stand-aside line. If it crosses 0.90 at the next run, no new
  baskets are allowed. No scheduled job was found for the monthly scoring (no launchd job and no cockpit step), so
  the October run has to be started by hand.
- M-021's positive shadow outcomes come from 9 overlapping vintages in about 2.5 weeks. That is too few to revisit
  the NOT FIT verdict, which rests on a walk-forward top-10 net plan return of −0.25% (CI −0.70% to +0.20%).
- M-022's 3 settled picks are far below the n ≥ 60 its RED trigger needs, so they mean nothing yet. Watch them.
  Outside the US, only India and Korea are FIT WITH CONDITIONS (SHADOW list); 6 markets are ranking-only, 9 are
  NOT FIT and 4 cannot be measured.
- M-019 is validated but not deployed (owner call). M-020 is retired but still carries a next retrain date
  (2027-03-04) in the feed; that date should be cleared.

### Tools and the Model Hub itself

- 10 of 11 tools carry a review instead of a rating; T-002 is FIT FOR PURPOSE with conditions. T-001's
  "review as a model" question is decision D-002.
- Model Hub links: on the site, the "code" and "evidence" buttons of dashboard-native entries point to paths
  relative to the cockpit repo, which the site does not serve, so they are dead links. M-019 and M-020 link to
  `data/mrm_docs/M-019|M-020/…`, which do not exist. Evidence lists render as a single button because the UI joins
  the list into one address. Today's engine change points M-021 and M-022 links at their GitHub repos. The
  dashboard-native links need the same once the cockpit repo is on GitHub, plus a UI fix for lists.

### Site sections outside the Model Hub

| Section | Freshness | What it shows | Assessment |
|---|---|---|---|
| Bonds & Credit (`/bonds/`) | refreshed 09:31 today, as of 2026-09-23 | 29,561 bonds, 3,672 issuers, 8,032 S&P/Moody's/Fitch actions (TradingView only; FINRA/TRACE prints 4 hours delayed). Today: HY median g-spread 200 bp, IG 81 bp; 28 downgrades vs 50 upgrades in 30 days; 156 issuers with distressed bonds ($114.8B face) | Healthy. Its **market-implied rating** estimates an unknown (a rating from spreads) and drives the "attention" list, so it passes the platform's own model test (T1–T3) but has no card. Candidate for registration. |
| Nation Tracker (`/nation/`) | Singapore built 2026-09-17, China 2026-09-18 | Official statistics only; China: 22 tabs, 359 sources, 112 named gaps | Current for monthly and annual sources. Reports only (tool-like); no card needed unless the owner wants inventory completeness. |

## 4. Updates run today and what they changed

| Time (SGT) | Job | Result | What changed |
|---|---|---|---|
| 00:37 | IV history fetch (T-007) | ok | IV history runs to 2026-09-23 |
| 06:25–09:57 | settled-close refresh (2026-09-23 US close) | exit 0, state "warn", QA gate RED so the morning publish was blocked | equity, valuation and picks files; `valuation.json` 15,937 names; NSE chains 75,376 rows (2026-09-24) |
| 09:31 | Bonds & Credit refresh | ok | as of 2026-09-23: 29,561 bonds, 8,032 actions |
| 09:57 | QA gate (42 checks) | 14 red / 11 amber / 17 ok | see §3 |
| 11:11 | M-021 daily job | exit 0, GREEN | shadow list 2026-09-23 |
| 11:52 | M-022 daily job (US) | exit 0, GREEN | shadow list 2026-09-23 |
| 12:10 | M-022 global monitor | RED | Japan's as_of is 6 days behind the panel |
| 12:10 | Model Hub feed | 33 entries, 0 card issues, alerts 0 red / 2 amber | `mrm_models.json` + slim boot file |
| during the day | options watchdog daemon installed | waiting; log says "gateway DOWN during open — owner must start IB Gateway" | runs the options chain as soon as the Gateway is up in a US session |
| 21:00 | weekday gap job | published the site | live == local (`app.js?v=425`) |
| 21:39 | T-006 audit re-run | ok | as of 2026-08-14 → 2026-08-24 |
| evening | governance fixes (M-006 H-1, M-012 coefficients, C5 duplicates) | in progress | see §3 Options / Picks |
| evening | replicability change sets for 7 repos | in progress; pushed after review | see §6 |
| evening | this repo | committed locally | M-021/M-022 GitHub links in the registry (plus a null-aware fallback, repo-relative card links and full-list links in the engine); registry paths relative to the projects folder; local paths removed from tracked files; `requirements.txt`; `DATA_MANIFEST.md`; README with all 33 entries and a replication guide; this assessment |

## 5. Blocked items and owner actions

| # | Item | Who | Effect when done |
|---|---|---|---|
| 1 | Start the IB Gateway and log in, before or during a US session | owner only | the watchdog runs the chain; 7 options files refresh; 12 of the 14 QA reds clear on the next gate (C4 ×6, C3 ×5, C1) |
| 2 | Decide D-001 to D-006 (see §3) | owner | closes the open decision queue; D-004 and D-005 can close once today's fixes are reviewed |
| 3 | Review and push today's change sets (new repos are private) | main session, then owner | GitHub links on the Model Hub resolve (for accounts with access) |
| 4 | M-021: keep shadow scoring or retire it; close or accept its 5 open High findings | owner | removes one amber alert |
| 5 | M-022: work through its 9 open High findings; fix the Japan panel lag | owner / next session | removes one amber alert; global monitor back to GREEN |
| 6 | M-019: deploy or keep on the shelf | owner | — |
| 7 | M-001: start the October scoring run by hand (no scheduled job) | owner | keeps the monthly vintage series unbroken |
| 8 | Accept the `valuation.json` cost-of-debt baseline, or wait a full post-raise quarter | owner | clears the last QA red |

## 6. Replicability

Gaps found today (before the fixes): no `requirements.txt` in any project; 32 of 33 entries with no GitHub link;
4 of 7 project trees not on GitHub; local absolute paths in tracked files (Moonshot 114 occurrences in 37 files, M-022 38,
M-021 17, cockpit 5 plus a tracked backup folder, this platform 10 lines in 6 files); 13 `app.js` backups (18MB)
tracked in the cockpit repo; a 77MB cache tracked in M-022; no README for the cockpit, M-021 or M-022.

| Local folder | GitHub repo (Digantdc/…) | Visibility | State at writing | What it contains |
|---|---|---|---|---|
| sp500-dashboard | trading-cockpit | private (new) | local git, change set in review | the site (`web/`), pipeline (fetchers and engines), run scripts, 30 dashboard-native cards under `models/`, `requirements.txt`, `DATA_MANIFEST.md`; no raw panels |
| growth-model (M-001) | moonshot-odds-model | private (exists) | tidy-up in review | code, results and reports, `MODEL_CARD.json`, `requirements.txt` |
| swing-odds-model (M-021) | swing-target-odds-model | private (new) | change set in review | `code/`, `docs/` (development and validation), `results/` (including the served scores), `MODEL_CARD.json`, README, `requirements.txt`, `DATA_MANIFEST.md` |
| swing-excess-ranker (M-022) | swing-excess-return-ranker | private (new) | change set in review | `code/`, `docs/`, `results/` (US and global), `MODEL_CARD.json`; the 77MB cache is staged for removal from git |
| bonds-dashboard | bonds-credit-dashboard | private (new) | first commit in review | pipeline, web, docs, README, `requirements.txt`, `DATA_MANIFEST.md` |
| sg-nation-tracker | nation-tracker | private (new) | first commit in review | pipeline, web and public web build, SPEC, docs, README, `requirements.txt`, `DATA_MANIFEST.md` |
| model-risk-platform | model-risk-platform | private (exists) | committed locally | engine, validator, registry, policy, UI copies, docs, README, `requirements.txt`, `DATA_MANIFEST.md`, this assessment |

Rules the repos follow: no raw market panels or parquet files and nothing over 25MB in git (TradingView/IBKR
licensing and size). Small derived artifacts stay in git, and larger ones a replicator needs go up as a GitHub
Release. Each repo carries, or gets in today's change set, a `DATA_MANIFEST.md` listing every data file with its
producer and source. The replication
steps for this platform are in the README; each model repo's README covers its own pipeline.

## 7. Next cadence dates

| Date | Entry | Event |
|---|---|---|
| early October (not scheduled) | M-001 | monthly scoring run |
| 2026-11-14 | M-004 | retrain (policy clock; card says semi-annual) |
| 2026-11-15 | M-011 | retrain (policy clock; card says semi-annual) |
| 2026-12-02 | M-003, M-006 | retrain (policy clock; cards say annual) |
| 2026-12-04 | M-019 | retrain (policy clock; card says annual) |
| 2026-12-05 | M-001 | retrain (quarterly) |
| 2026-12-07 | M-021 | retrain (quarterly) |
| 2026-12-09 | M-022 | retrain (quarterly) |
| 2027-03-01 | M-002 | re-validation (tier 1, first re-validation due) |
| 2027-03-04 | M-020 | retrain date on a retired model (should be cleared) |
| 2027-08-14 | M-004, M-005 | re-validation |
| 2027-08-15 | M-011 (re-validation), M-013 (retrain date on an entry with no fitted parameters) | — |
| 2027-08-30 | M-008 | re-validation |
| 2027-09-01 to 2027-09-17 | M-001, M-012, M-003, M-006, M-019, M-021, M-022 | re-validation (tier 2) |
| 2028-08-13 onward | tier 3 and tier 4 entries | re-validation (every 2 or 3 years) |

Retrain dates come from the tier policy: every tier-2 model gets a quarterly retrain clock. Five cards declare a longer
cadence (M-003, M-006 and M-019 annual; M-004 and M-011 semi-annual), so the site shows a retrain date earlier than
the card's own plan. Either retrain on the policy clock or record a documented exception. The same logic puts retrain
dates on M-013 (no fitted parameters) and M-020 (retired); both should be suppressed.

Daily monitoring continues for M-021 and M-022, and a monthly check for M-001. The QA gate runs with every close refresh.
