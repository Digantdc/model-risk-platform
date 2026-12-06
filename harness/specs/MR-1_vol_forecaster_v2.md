# MR-1 — Vol forecaster v2 (pre-registration, frozen before any out-of-sample number)

Registered 2026-12-06 (SGT) through `harness.prereg`. Changing anything below = a new config and a new trial.

- **Target:** log realised volatility over the next 21 sessions (close-to-close, annualised), US universe of the cockpit panel, daily formation at the close.
- **Use:** sizing / stop width and the options lane's IV-vs-RV view. Class `forecaster`, horizon_sessions 21.
- **Configs (3 trials, M=3):**
  1. `har_rv` — HAR-RV (1/5/22-day RV, OLS on logs), per-name pooled, refit annually.
  2. `har_rv_iv` — HAR-RV + ATM IV (iv_history, from its first available date only) + earnings-window dummy.
  3. `gbm_vol` — XGBoost on the HAR inputs + IV + range/park vol + sector/market vol, same refits.
- **Benchmarks (mandatory):** naive RV_22 random walk; EWMA(0.94); the current production vol estimate in the cockpit.
- **Loss / tests:** QLIKE primary, MSE on log-vol secondary; Diebold–Mariano vs each benchmark (Newey–West, lag 21); per-year table; Mincer–Zarnowitz calibration.
- **Validation:** purged expanding walk-forward (`harness.splits.walk_forward_folds`, horizon 21, embargo 21), OOS 2016–2025; IV configs scored only on the IV era.
- **Promotion:** QLIKE improvement vs best benchmark with DM p < 0.05 after BH across the 3 configs; 60 live shadow sessions; kill switch declared; PSI wired.
- **Data:** TradingView daily bars (cockpit), IBKR iv_history (already banked; no snapshot calls). No Yahoo.
