"""Shared validation / backtest harness (v0) for the markets platform model estate.

One scorer for every model, so promotion decisions are made on identical footing:
  splits      purged + embargoed walk-forward and CPCV (label-horizon aware, session calendar)
  stats       date-clustered IC, block bootstrap, Newey-West, deflated Sharpe, CSCV PBO, BH
  benchmarks  mandatory free benchmarks (12-1 momentum, low-vol, 21d reversal, random) + paired test
  costs       liquidity-bucketed cost model with a 2x stress
  prereg      pre-registration: hash the spec + config BEFORE any OOS run; trial ledger -> M for DSR
  pit         point-in-time guards (availability timestamps, label maturity, survivorship disclosure)
  gate        the shadow-to-live promotion gate (thresholds from notes/model-risk/PLAN.md)
  run         CLI: predictions (fdate,symbol,score) + labelled dataset -> report JSON + markdown

Reuses, not rewrites: the CSCV PBO and DSR maths are ported from
swing-excess-return-ranker/code/c2_calib_pbo.py; the fold rule (cutoff = test start minus a purge
sized to the label) and the submission format follow wf_m022.py / docs/BENCHMARK_PROTOCOL.md; the
report's perf rows use the ranker vocabulary of pipeline/policy.json metric_standard (rank_ic, icir,
excess_h, spread_h, hit_h, n_obs) so they can drop into a MODEL_CARD.json.
"""
__version__ = "0.1.0"
