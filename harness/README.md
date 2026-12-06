# harness v0 — shared validation / backtest scorer

Status: local branch `harness-v0`, not pushed. One scorer for every model so promote/kill decisions are made on identical footing.

```sh
python -m tests_harness.test_harness                      # synthetic self-tests (purge, leak rejection, DSR/PBO on noise, PIT, end-to-end)
python harness/examples/demo_tv_sample.py                  # real free sample: 97 US large caps x 10y (TradingView websocket)
python -m harness.run --model M-0xx --config NAME --preds preds.parquet --data data.parquet --asof YYYY-MM-DD \
       --extra-ledger ../swing-excess-return-ranker/results/trial_ledger.jsonl
```

Flow: `prereg.register()` (before any OOS number exists) → model produces `fdate,symbol,score` → `run.score()` →
PIT guards → IC / top-k excess with date-block bootstrap CIs → benchmark ladder (paired) → net of 1x and 2x cost →
DSR (M from ledgers, overlap-corrected T) and CSCV PBO → card rows (policy.json ranker vocabulary) → `gate.evaluate()`.

The gate never promotes; it returns `ELIGIBLE_FOR_OWNER_SIGNOFF` or `STAY_IN_SHADOW` with the failed criteria.
