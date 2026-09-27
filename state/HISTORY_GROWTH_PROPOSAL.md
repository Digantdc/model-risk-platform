# Snapshot-history growth — assessment and proposal (2026-09-25)

Status: **PROPOSAL, awaiting owner approval. Nothing is implemented.** data/model_outputs.json was
not modified. All runs were scratch runs or ran inside DASHBOARD_ROOT sandboxes. The numbers below
were re-measured on the crash-safe engine (engine_models.py md5 cde93fcb…): full-record fingerprint
guard, json.dumps writer, seeded .bak.

## Problem
data/model_outputs.json is the only copy of each vintage's pick list and entry closes. M-021 counts
its whole ~2,240-name screen as picks, so every scoring date adds ~980 KB to the file. 59% of that
is `thesis` text. On every run the engine parses the whole file, fingerprints every vintage (the
shrink guard) and rewrites the file once or twice. All three costs scale with the file.

## Measured (M-021 at 12 vintages today; synthetic 250 vintages = one year of daily scoring)
The synthetic year cycles the 12 real pick lists onto the last 250 sessions of the price panel.
Per-vintage store sizes are taken from the real vintages, because repeating the same lists
flatters compression across vintages.

| | today | 1 year | growth per M-021 vintage |
|---|---|---|---|
| status quo, hot file | 12.09 MB | 245.8 MB | ~980 KB |
| (a)/(c) slim hot file | 3.18 MB | 43.7 MB | ~170 KB |
| (b) JSON index (no screen picks) | 0.32 MB | 0.55 MB | ~1 KB |
| (c) archive, gzip-6, 1 file/vintage | 1.69 MB | 35.3 MB | 142 KB, written once |
| (b) parquet zstd, 1 file/model | 1.39 MB | ~29 MB (est.) | ~116 KB, whole file rewritten per append |
| (b) parquet zstd, 1 file/vintage | 2.03 MB | 42.2 MB | ~169 KB, written once |

History cost per live run, measured with the engine's own `_vintages` / `write_json_atomic`
(compiled from its source):
- load, then the fingerprint at load;
- then, per save: guard fingerprint + dumps + fsync + replace;
- the first save also copies the file to `.bak`.

"2 saves" is a day that appends a vintage.

| | load | fingerprint | save | run, 1 save | run, 2 saves | peak RAM |
|---|---|---|---|---|---|---|
| status quo, today | 0.06 s | 0.12 s | 0.29 s | 0.47 s | 0.76 s | +111 MB |
| slim, today | 0.02 s | 0.04 s | 0.11 s | 0.17 s | 0.29 s | +24 MB |
| status quo, 1 year | 1.28 s | 2.48 s | 6.00 s | 9.9 s | 15.9 s | +1,524 MB |
| slim, 1 year | 0.32 s | 0.61 s | 1.82 s | 2.8 s | 4.6 s | +451 MB |

- The json.dumps writer is adopted and saves ~4x on the write itself. At one year the full-record
  fingerprint (2.5 s per pass, up to 3 passes per run) roughly cancels that saving.
- (b) at one year: 0.05 s to read the core columns, then 1.22 s to build today's pick dicts, or
  0.26 s to build arrays after an engine refactor. The index write takes 0.04 s. Added memory is
  +376 MB with dicts, +132 MB with arrays.

End-to-end engine, current code, sandbox:
- Live mode: 7.4 → 6.7 s today, and 22.9 → 14.0 s at one year (status quo → slim).
- Scratch mode: 7.3 → 6.6 s today, and 16.5 → 11.2 s at one year.
- Peak footprint at one year, live: 3.82 → 3.24 GB. The price panel sets the base.

## Assessment
- **(a) thin in place.** Lossy. It drops `score` (M-021's predicted odds) together with thesis,
  name, sector, dvol_m and mcap_b for ~2,230 names per superseded vintage (24,406 picks today). The
  model's own picks_log keeps only the top 10, so full-screen calibration of the shadow-scored
  model could never be checked again. It also breaks the v3.3 promise that dropped tracking rows
  can be rebuilt from this file. (c) gives the same hot file for 142 KB/vintage of gzip. Reject.
- **(b) columnar store + slim index.** Lossless, and the only option that makes the JSON stop
  growing. Its read-cost gain needs a refactor of `track_picks`/`forward_perf` to arrays. With
  today's dict code it reads slower than (c). Other costs:
  - the history loader and save path, the guard and the backups all change;
  - null floats come back as NaN through pandas (`NaN or first_close` is NaN), so reads must go
    through pyarrow `to_pydict`;
  - one file per model is rewritten on every append.
  Worth doing later, not now.
- **(c) archive + slim hot file.** Lossless, the smallest change, and JSON everywhere.
  - Every reader keeps working. The engine is the only reader of non-basket pick fields. The
    growth-model monitor reads only vintage dates.
  - Each vintage's full record becomes write-once.
  - Growth drops about 6x. The file still grows ~44 MB/yr, so (b) stays the eventual end state.
    (c)'s per-vintage archive is also (b)'s durable store, so no work is wasted.

## Recommendation: (c), in two separately approved steps

**Step 1 — additive, nothing removed.**
- The engine writes `data/model_outputs_archive/<model id>/<vintage>.json.gz` at append time:
  `{date, version, n, picks}` exactly as created, compact JSON, gzip level 6, mtime=0.
- The write is temp + fsync + rename, then read back and compared. It never overwrites an existing
  file with different content.
- Backfill once for every existing vintage of every model: 53 vintages across 7 models, ~1.7 MB.
  The step costs 27 ms per new M-021 vintage.
- Add the folder to the rebuild kit's `pack_assets.sh` irreplaceable list and to both
  DATA_MANIFESTs. After two live runs the rolling .bak is slim too, so the archive is the only
  full copy.

**Step 2 — the thinning. Needs explicit approval.**
- A vintage is slimmed when it has >500 picks (`TRACK_SCREEN_PICKS`), it is not the model's latest,
  and its archive file verifies.
- Slimming keeps basket picks whole and keeps only `{symbol, rank, basket, entry_close}` (the keys
  present) for every other pick. Pick count and order are unchanged, and the step is idempotent.
- Today that means 12.09 → 3.18 MB: 11 M-021 vintages, 24,406 picks slimmed, 110 basket picks kept
  whole. No other model is touched.
- **The current guard refuses this by design.** It fingerprints the full pick records (md5 of
  `json.dumps(picks, sort_keys=True, default=str)`) and has tests for this exact full → slim
  rewrite. The exception agreed with the crash-safety session: a vintage whose records changed
  passes only if both hold:
  - its archive file's full-record md5 (computed the same way) equals the md5 recorded at load;
  - its `(symbol, rank, basket, entry_close)` sequence is unchanged.
- **Ship the exception in the same change as the migration, never before.** After the slimming run
  the file loads slim, so later runs need no exception, except on the day a vintage is superseded.
- One-off migration:
  1. Take a timestamped copy of the file, and keep it until the next monthly off-machine pack
     contains the archive.
  2. Backfill the archive and verify it.
  3. Slim the vintages, and re-check the file hash immediately before `os.replace` (abort if it
     changed, since a concurrent engine run could have appended a vintage).
  4. Scratch dry run: the feed and tracking files must be byte-identical.
- After that the engine slims each vintage the day it is superseded. It can be gated by a
  policy.json flag the owner flips.

**Step 3 — later.** When the slim file passes ~100 MB (~2.3 years of daily M-021 scoring), move the
slim core to a columnar store and refactor the tracking inputs to arrays. That is (b); the archive
stays as it is.

## Proof (re-run after any implementation)
- Baseline and variant use `engine_models.py --out <scratch>/feed.json`. Call the engine directly
  (the shim rewrites the live mrm_boot.json). The variant runs with `DASHBOARD_ROOT=<sandbox>`,
  where the sandbox holds symlinks to universe.csv, ohlcv.parquet and benchmarks.parquet plus the
  variant history.
- Results on 2026-09-25 with engine md5 cde93fcb (the price panel was unchanged throughout):
  - scratch mode, real data vs full vs slim: byte-identical feed (2,748,010 B) and 7 tracking
    files today; byte-identical feed (6,353,005 B) and tracking files at one year;
  - live mode in sandboxes: byte-identical at both scales, and the rewrite kept every vintage's
    picks (only the recomputed `forward` blocks changed).
- The archive round trip (hot + archive → full history) is exact at both scales, including key
  order, None and int/float types. The parquet round trip is exact too, via pyarrow `to_pydict`.

## Side findings (not in scope)
- The feed carries every vintage's full symbol list (`outputs_history[].picks`): ~15 KB per M-021
  vintage. It reaches 6.35 MB at one year, still far below the 25 MiB Pages cap.
- At one year the forward-stat recompute for 250 vintages adds ~4 s per run whatever the storage.
  That is the next growth vector after storage.
- growth-model/code/finalize_v3.py deletes model_outputs.json if it is ever re-run (a one-off v3
  script). Since 2026-09-25 a seeded .bak arms the engine's missing-file check, so the engine
  stops instead of starting an empty history.
