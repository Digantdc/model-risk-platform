"""Statistics for honest model evaluation.

DSR and CSCV-PBO are ported from swing-excess-return-ranker/code/c2_calib_pbo.py (same maths), with
two changes the validator should know about:
  1. overlap: weekly cohorts with a 21-session label overlap ~4x. c2 used T = number of weekly entries
     in the DSR z-score, which overstates significance by ~sqrt(H/step). Here T_eff = T * step / H.
  2. annualisation is explicit (periods_per_year) instead of a hard-coded sqrt(12).
"""
from __future__ import annotations
import itertools
import numpy as np
import pandas as pd
from scipy.stats import norm, skew, kurtosis, spearmanr


# ---------- cross-sectional skill ----------
def ic_by_date(df: pd.DataFrame, score="score", label="y", date="fdate", min_n=10) -> pd.Series:
    def _ic(g):
        if len(g) < min_n or g[score].nunique() < 2:
            return np.nan
        return spearmanr(g[score], g[label]).statistic
    return df.groupby(date).apply(_ic, include_groups=False).dropna()


def block_bootstrap_mean(x, block=4, nb=2000, seed=7, ci=0.95):
    """Moving-block bootstrap on a date-ordered series (date-clustered inference)."""
    x = np.asarray(pd.Series(x).dropna(), "float64")
    n = len(x)
    if n < 3:
        return {"mean": float(np.mean(x)) if n else np.nan, "lo": np.nan, "hi": np.nan, "n": n}
    rng = np.random.default_rng(seed)
    nblk = int(np.ceil(n / block))
    starts = rng.integers(0, max(n - block + 1, 1), size=(nb, nblk))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]).reshape(nb, -1)[:, :n]
    means = x[idx].mean(1)
    a = (1 - ci) / 2
    return {"mean": float(x.mean()), "lo": float(np.quantile(means, a)), "hi": float(np.quantile(means, 1 - a)), "n": n}


def newey_west_se(x, lags: int) -> float:
    x = np.asarray(pd.Series(x).dropna(), "float64")
    n = len(x)
    e = x - x.mean()
    s = e @ e / n
    for L in range(1, min(lags, n - 1) + 1):
        w = 1 - L / (lags + 1)
        s += 2 * w * (e[L:] @ e[:-L]) / n
    return float(np.sqrt(max(s, 0) / n))


# ---------- multiple testing ----------
def expected_max_sr(sr_var: float, M: int) -> float:
    M = max(int(M), 2)
    return float(np.sqrt(sr_var) * ((1 - np.euler_gamma) * norm.ppf(1 - 1 / M) + np.euler_gamma * norm.ppf(1 - 1 / (M * np.e))))


def deflated_sharpe(x, M: int, sr_var: float | None = None, horizon: int = 1, step: int = 1, periods_per_year: float = 52):
    """Bailey & Lopez de Prado DSR. x = per-period net returns of the selected strategy.
    sr_var = cross-trial variance of per-period SRs (if unknown, 1/T_eff is the null default)."""
    x = np.asarray(pd.Series(x).dropna(), "float64")
    T = len(x)
    T_eff = max(T * min(1.0, step / horizon), 3)
    sr = x.mean() / x.std(ddof=1)
    sk, ku = skew(x), kurtosis(x, fisher=False)
    v = sr_var if sr_var is not None else 1.0 / T_eff
    sr0 = expected_max_sr(v, M)
    denom = np.sqrt(max(1 - sk * sr + (ku - 1) / 4 * sr ** 2, 1e-12))
    z = (sr - sr0) * np.sqrt(T_eff - 1) / denom
    return {"sr_per_period": float(sr), "sr_ann": float(sr * np.sqrt(periods_per_year / max(horizon / step, 1))),
            "sr0_expected_max": sr0, "T": T, "T_eff": float(T_eff), "trials": int(M),
            "dsr_prob": float(norm.cdf(z)), "skew": float(sk), "kurt": float(ku)}


def cscv_pbo(S: pd.DataFrame, n_blocks: int = 8):
    """Probability of backtest overfitting (CSCV). S: rows = dates, columns = configurations (net returns).
    Ported from c2_calib_pbo.py."""
    S = S.dropna()
    names = list(S.columns)
    if len(names) < 2 or len(S) < n_blocks * 2:
        return {"pbo": np.nan, "n_configs": len(names), "n_dates": len(S), "logits": []}
    blocks = np.array_split(np.arange(len(S)), n_blocks)
    logits = []
    for comb in itertools.combinations(range(n_blocks), n_blocks // 2):
        isx = np.concatenate([blocks[i] for i in comb])
        oos = np.concatenate([blocks[i] for i in range(n_blocks) if i not in comb])
        best = S.iloc[isx].mean().idxmax()
        r = (S.iloc[oos].mean().rank() / (len(names) + 1))[best]
        logits.append(float(np.log(r / (1 - r))))
    return {"pbo": float(np.mean(np.array(logits) < 0)), "n_configs": len(names), "n_dates": len(S), "logits": logits}


def benjamini_hochberg(pvals, q=0.10):
    p = np.asarray(pvals, "float64")
    n = len(p)
    order = np.argsort(p)
    thresh = q * (np.arange(1, n + 1) / n)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out = np.zeros(n, bool)
    out[order[:k]] = True
    return out


def psi(expected, actual, bins=10):
    e = np.asarray(pd.Series(expected).dropna()); a = np.asarray(pd.Series(actual).dropna())
    qs = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
    qs[0], qs[-1] = -np.inf, np.inf
    pe = np.histogram(e, qs)[0] / len(e); pa = np.histogram(a, qs)[0] / len(a)
    pe, pa = np.clip(pe, 1e-6, None), np.clip(pa, 1e-6, None)
    return float(np.sum((pa - pe) * np.log(pa / pe)))
