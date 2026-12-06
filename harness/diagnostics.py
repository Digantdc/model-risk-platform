"""Overfitting diagnostics (build-validate-models evaluation checklist items 5, 9, 10):
  shuffled_label_floor  retrain on labels permuted WITHIN date; the IC it scores is the pipeline's noise floor
  adversarial_auc       classifier separating train rows from test rows; ~0.5 = exchangeable, ->1 = regime shift
  nested_tune           inner purged walk-forward on the training window only picks hyper-parameters;
                        the outer test year is touched once with the chosen setting
All take a generic fit_predict(Xtr, ytr, Xte, params) -> preds, so any model plugs in."""
from __future__ import annotations
import numpy as np
import pandas as pd
from . import stats, splits


def shuffle_within_date(y: pd.Series, dates: pd.Series, seed=7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = y.to_numpy().copy()
    for idx in pd.Series(np.arange(len(y))).groupby(dates.to_numpy()).indices.values():
        out[idx] = out[rng.permutation(idx)]
    return out


def shuffled_label_floor(fit_predict, X, y, dates, train_mask, test_mask, params=None, seeds=(7, 11)):
    ics = []
    tr, te = np.where(train_mask)[0], np.where(test_mask)[0]
    for s in seeds:
        ys = shuffle_within_date(pd.Series(y), pd.Series(dates), s)
        p = fit_predict(X.iloc[tr], ys[tr], X.iloc[te], params or {})
        df = pd.DataFrame({"fdate": np.asarray(dates)[te], "score": p, "y": np.asarray(y)[te]})
        ics.append(float(stats.ic_by_date(df, "score", "y").mean()))
    return {"floor_ic_mean": float(np.mean(ics)), "floor_ic_by_seed": ics, "pass": bool(abs(np.mean(ics)) < 0.01)}


def date_level_columns(X: pd.DataFrame, dates) -> list:
    """Columns constant within every date (regime features such as VIX): they identify the period by design,
    so they are excluded from the adversarial test and reported separately."""
    nun = X.groupby(np.asarray(dates)).nunique().max()
    return [c for c in X.columns if nun[c] <= 1]


def adversarial_auc(X_train: pd.DataFrame, X_test: pd.DataFrame, n_max=100_000, seed=7, exclude=()):
    """Run on cross-sectional features only (pass exclude=date_level_columns(...)); with regime columns
    left in, AUC is ~1.0 by construction (seen on M-022: vix_pct_252 alone separates the years)."""
    X_train = X_train.drop(columns=[c for c in exclude if c in X_train]); X_test = X_test.drop(columns=[c for c in exclude if c in X_test])
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import cross_val_predict
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(seed)
    a = X_train.iloc[rng.choice(len(X_train), min(n_max, len(X_train)), replace=False)]
    b = X_test.iloc[rng.choice(len(X_test), min(n_max, len(X_test)), replace=False)]
    X = pd.concat([a, b]); lab = np.r_[np.zeros(len(a)), np.ones(len(b))]
    clf = HistGradientBoostingClassifier(max_iter=100, max_depth=4, random_state=seed)
    p = cross_val_predict(clf, X, lab, cv=3, method="predict_proba")[:, 1]
    auc = float(roc_auc_score(lab, p))
    clf.fit(X, lab)
    try:
        from sklearn.inspection import permutation_importance
        sub = rng.choice(len(X), min(20_000, len(X)), replace=False)
        pi = permutation_importance(clf, X.iloc[sub], lab[sub], n_repeats=2, random_state=seed, scoring="roc_auc")
        top = pd.Series(pi.importances_mean, index=X.columns).sort_values(ascending=False).head(5).round(4).to_dict()
    except Exception:
        top = {}
    return {"auc": auc, "n_features": int(X.shape[1]), "excluded_date_level": len(exclude), "verdict": "exchangeable" if auc < 0.6 else ("moderate shift" if auc < 0.8 else "strong shift"), "top_drift_features": top}


def nested_tune(fit_predict, X, y, dates, outer_train_mask, grid, horizon=21, inner_years=2):
    """Inner loop: the last `inner_years` calendar years inside the outer training window become purged
    validation folds; the grid point with the best mean inner IC wins. Returns choice + inner table."""
    fd = pd.to_datetime(pd.Series(dates))
    tr_years = sorted(fd[outer_train_mask].dt.year.unique())[-inner_years:]
    table = []
    for params in grid:
        ics = []
        for name, itr, ite in splits.walk_forward_folds(fd.where(outer_train_mask), tr_years, horizon):
            itr, ite = itr & outer_train_mask, ite & outer_train_mask
            if itr.sum() < 1000 or ite.sum() < 100:
                continue
            p = fit_predict(X[itr.to_numpy()], np.asarray(y)[itr.to_numpy()], X[ite.to_numpy()], params)
            df = pd.DataFrame({"fdate": fd[ite].to_numpy(), "score": p, "y": np.asarray(y)[ite.to_numpy()]})
            ics.append(float(stats.ic_by_date(df, "score", "y").mean()))
        table.append({"params": params, "inner_ic": float(np.mean(ics)) if ics else np.nan, "folds": len(ics)})
    best = max(table, key=lambda r: -np.inf if np.isnan(r["inner_ic"]) else r["inner_ic"])
    return {"chosen": best["params"], "table": table}
