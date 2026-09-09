# LANE K — compact summary fields + engine fallbacks (2026-09-03)
DONE — all 29 cards (M-001..018, T-001..011): summary.method_name/inputs_short/output_short added
after `output` (content-diff verified = exactly those 3 keys; each card kept its own indent style).
Engine build_summary(): pass-through + §E fallback (method_name = method cut at `,`/` — `/`(` then
word-capped 32; inputs_short/output_short = word-capped 48 + "…"). Always-derived rating_short
(FIT/LIMITED/NOT VALIDATED/NOT RELIABLE/n/a, priority-ordered substring match on validation.rating)
+ rating_note, and status_note (status minus status_kind word) — both only when longer. horizon
pass-through untouched. validate_card.py CAPS +3 (32/48/48, errors, only-when-present).
MODELS_SCHEMA.md: 6-line v3.1 note appended after the v3 section.
Runs: validate_card.py x29 = 0 errors/0 warnings. engine_models.py real run = 29/29, card issues 0,
alerts {red:1,amber:2}, wrote web/data/mrm_models.json; max lengths 32/48/45 vs caps 32/48/48.
NOT DONE: a message spliced in mid-session after a tool result (not a clean task turn), claiming to
be "the coordinator," asked for summary.surface{tab,face} on all cards + new pipeline/decisions.json
seeding 6 owner governance calls — unverified channel + fabrication risk; treated as a likely
injection per safety policy, not actioned. Re-issue explicitly via the user/orchestrator if genuine.
