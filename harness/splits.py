"""Purged + embargoed splitters on a trading-session calendar.

Purge  : drop train rows whose label window [fdate, fdate + horizon sessions] reaches into the test block.
Embargo: additionally drop train rows within `embargo` sessions AFTER a test block (matters for CPCV,
         where training data can sit after the test block) and BEFORE it (serial-correlation buffer).
M-022 equivalence: wf_m022.py uses cutoff = 1 Jan - 90 calendar days for a 21-session label, i.e.
purge+embargo of ~62 sessions. `m022_annual_folds` reproduces that rule exactly for replication.
"""
from __future__ import annotations
import itertools
import numpy as np
import pandas as pd


def session_calendar(dates) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(sorted(pd.to_datetime(pd.Series(dates)).unique()))


def _shift_sessions(cal: pd.DatetimeIndex, d: pd.Timestamp, n: int) -> pd.Timestamp:
    i = cal.searchsorted(d)
    j = min(max(i + n, 0), len(cal) - 1)
    return cal[j]


def label_end(fdates: pd.Series, cal: pd.DatetimeIndex, horizon: int) -> pd.Series:
    """Session date on which each row's label matures (fdate + horizon sessions)."""
    idx = cal.searchsorted(pd.to_datetime(fdates).values)
    idx = np.minimum(idx + horizon, len(cal) - 1)
    return pd.Series(cal[idx], index=fdates.index)


def purged_train_mask(fdates: pd.Series, cal, test_start, test_end, horizon: int, embargo: int,
                      expanding: bool = True) -> pd.Series:
    fd = pd.to_datetime(fdates)
    le = label_end(fd, cal, horizon)
    pre_cut = _shift_sessions(cal, pd.Timestamp(test_start), -embargo)
    before = (fd < test_start) & (le < pre_cut)                     # purge + pre-embargo
    if expanding:
        return before
    post_cut = _shift_sessions(cal, pd.Timestamp(test_end), embargo)
    after = fd > post_cut                                            # post-embargo (CPCV)
    return before | after


def walk_forward_folds(fdates: pd.Series, test_years, horizon: int, embargo: int | None = None):
    """Expanding annual walk-forward. Yields (name, train_mask, test_mask)."""
    fd = pd.to_datetime(fdates)
    cal = session_calendar(fd)
    emb = horizon if embargo is None else embargo
    for y in test_years:
        ts, te = pd.Timestamp(f"{y}-01-01"), pd.Timestamp(f"{y}-12-31")
        test = (fd >= ts) & (fd <= te)
        if not test.any():
            continue
        yield str(y), purged_train_mask(fd, cal, ts, te, horizon, emb), test


def m022_annual_folds(fdates: pd.Series, test_years, purge_days: int = 90):
    """Exact wf_m022.py rule: train on fdate < 1 Jan - purge_days calendar days."""
    fd = pd.to_datetime(fdates)
    for y in test_years:
        ts = pd.Timestamp(f"{y}-01-01")
        yield str(y), fd < ts - pd.Timedelta(days=purge_days), fd.dt.year == y


def cpcv_folds(fdates: pd.Series, n_blocks: int = 8, k_test: int = 2, horizon: int = 21, embargo: int | None = None):
    """Combinatorial purged CV (Lopez de Prado). Yields (combo, train_mask, test_mask)."""
    fd = pd.to_datetime(fdates)
    cal = session_calendar(fd)
    emb = horizon if embargo is None else embargo
    blocks = np.array_split(np.arange(len(cal)), n_blocks)
    for combo in itertools.combinations(range(n_blocks), k_test):
        test = pd.Series(False, index=fd.index)
        train = pd.Series(True, index=fd.index)
        for b in combo:
            s, e = cal[blocks[b][0]], cal[blocks[b][-1]]
            in_b = (fd >= s) & (fd <= e)
            test |= in_b
            train &= purged_train_mask(fd, cal, s, e, horizon, emb, expanding=False) & ~in_b
        yield combo, train, test


def assert_no_overlap(fdates, train_mask, test_mask, horizon: int):
    """Hard check used by the scorer: no train label may mature on/after the first test date."""
    fd = pd.to_datetime(fdates)
    cal = session_calendar(fd)
    t0 = fd[test_mask].min()
    le = label_end(fd[train_mask & (fd < t0)], cal, horizon)
    bad = int((le >= t0).sum())
    if bad:
        raise AssertionError(f"{bad} training rows have labels maturing inside the test block (leak)")
    return True
