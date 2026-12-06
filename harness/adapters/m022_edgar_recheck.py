"""BACKLOG #32 re-check: does refreshing growth-model's EDGAR files change M-022's live-period skill?
Recomputes M-022's 7 EDGAR-fed block-A features (days_since_earn, exp_days_to_earn, earn_window, earn_recent,
earn_covered, ins_net_90, ins_nbuy_90) on the existing dataset grid with the SAME logic as
code/build_dataset_m022.py lines 243-279, from the refreshed files in $GROWTH_MODEL_DIR/data. Then fits xgb_A once
with M-022's acceptance-fold rule (train fdate <= 2025-09-01 - 90d) and scores fdate >= 2025-09-01 twice: stale vs fresh.
Block F (XBRL) is not in xgb_A, so it is not re-checked here."""
import os, sys, json, resource
import numpy as np, pandas as pd
from .. import stats
M022 = os.environ.get("M022_DIR", "/workspace/markets-platform/repos/swing-excess-return-ranker")
GM = os.path.join(os.environ.get("GROWTH_MODEL_DIR", "/workspace/markets-platform/repos/growth-model"), "data")
OUT = os.environ.get("OUT_DIR", "/workspace/markets-platform/m022_harness")
sys.path.insert(0, os.path.join(M022, "code")); import wf_m022 as W
meta = json.load(open(os.path.join(M022, "results", "dataset_a_meta.json")))
A = [f for f in meta["features"] if f not in ("dv20_med", "hist_days", "n_names")]
EDG = ["days_since_earn", "exp_days_to_earn", "earn_window", "earn_recent", "earn_covered", "ins_net_90", "ins_nbuy_90"]
TRAIN_FROM = pd.Timestamp(os.environ.get("TRAIN_FROM", "2016-01-01"))   # memory: the box is shared; same model in both arms
d = pd.read_parquet(os.path.join(M022, "data", "dataset_m022.parquet"), columns=["fdate", "symbol", "daily", "matured_21", "y21", "dv20_med"] + A,
                    filters=[("fdate", ">=", TRAIN_FROM)])
for c in d.columns:
    if d[c].dtype == "float64": d[c] = d[c].astype("float32")
d = d.sort_values(["fdate", "symbol"]).reset_index(drop=True)
# ---- fresh features on the same (fdate, symbol) grid
syms = sorted(d.symbol.unique()); fdates = pd.DatetimeIndex(sorted(d.fdate.unique())); fd_np = fdates.values.astype("datetime64[ns]")
ev = pd.read_parquet(os.path.join(GM, "edgar_8k_events.parquet"))
ev = ev[ev.form.str.startswith("8-K") & ev["items"].astype(str).str.contains("2.02") & ev.symbol.isin(syms)]
ev["acc"] = pd.to_datetime(ev.accepted, utc=True).dt.tz_convert("America/New_York").dt.normalize().dt.tz_localize(None)
earn = {s: np.sort(g.acc.unique()) for s, g in ev.groupby("symbol")}; cik_sym = ev.drop_duplicates("cik").set_index("cik").symbol.to_dict()
dse = np.full((len(fdates), len(syms)), np.nan, "float32")
for j, s in enumerate(syms):
    ed = earn.get(s)
    if ed is None or len(ed) == 0: continue
    k = np.searchsorted(ed, fd_np, side="right") - 1; ok = k >= 0; x = np.full(len(fdates), np.nan, "float32")
    x[ok] = (fd_np[ok] - ed[k[ok]]).astype("timedelta64[D]").astype("float32"); x[x > 400] = np.nan; dse[:, j] = x
DSE = pd.DataFrame(dse, index=fdates, columns=syms)
F = {"days_since_earn": DSE, "exp_days_to_earn": (91 - DSE).where(DSE <= 120), "earn_window": ((DSE >= 77) & (DSE <= 100)).astype("float32").where(DSE.notna()),
     "earn_recent": (DSE <= 5).astype("float32").where(DSE.notna()), "earn_covered": DSE.notna().astype("float32")}
ins = pd.read_parquet(os.path.join(GM, "insider_trans.parquet"))
ins["symbol"] = ins.issuer_cik.map(cik_sym); ins = ins[ins.symbol.isin(syms) & ins.code.isin(["P", "S"])]
ins["fd"] = pd.to_datetime(ins.filing_date); ins["net"] = np.where(ins.code == "P", 1, -1) * ins.value.fillna(0).astype(float); ins["nb"] = (ins.code == "P").astype(float)
net90 = np.zeros((len(fdates), len(syms)), "float32"); nb90 = np.zeros_like(net90)
for s, g in ins.groupby("symbol"):
    j = syms.index(s); g = g.sort_values("fd"); t = g.fd.values.astype("datetime64[ns]")
    hi = np.searchsorted(t, fd_np, side="right"); lo = np.searchsorted(t, fd_np - np.timedelta64(90, "D"), side="right")
    cn = np.r_[0.0, np.cumsum(g.net.values)]; cb = np.r_[0.0, np.cumsum(g.nb.values)]; net90[:, j] = cn[hi] - cn[lo]; nb90[:, j] = cb[hi] - cb[lo]
F["ins_nbuy_90"] = pd.DataFrame(nb90, index=fdates, columns=syms); NET = pd.DataFrame(net90, index=fdates, columns=syms)
fresh = d[["fdate", "symbol"]].copy()
for k_, M in F.items():
    fresh[k_] = M.stack(future_stack=True).reindex(pd.MultiIndex.from_frame(d[["fdate", "symbol"]])).to_numpy().astype("float32")
fresh["ins_net_90"] = NET.stack(future_stack=True).reindex(pd.MultiIndex.from_frame(d[["fdate", "symbol"]])).to_numpy() / d.dv20_med.replace(0, np.nan).to_numpy()
# ---- staleness table (stale vs fresh), by month since 2026-01
mon = d.fdate.dt.to_period("M"); recent = d.fdate >= "2026-01-01"
tab = pd.DataFrame({"ins_nonzero_stale": (d.ins_nbuy_90 > 0)[recent].groupby(mon[recent]).mean(), "ins_nonzero_fresh": (fresh.ins_nbuy_90 > 0)[recent].groupby(mon[recent]).mean(),
                    "dse_median_stale": d.days_since_earn[recent].groupby(mon[recent]).median(), "dse_median_fresh": fresh.days_since_earn[recent].groupby(mon[recent]).median()}).round(3)
tab.index = tab.index.astype(str)
# ---- fit once (acceptance-fold rule) and score stale vs fresh
cut = pd.Timestamp(W.ACCEPT_FROM) - pd.Timedelta(days=W.PURGE_DAYS)
tr = (d.matured_21 == 1) & d.y21.notna() & (d.fdate <= cut) & (d.daily == 0); te = d.fdate >= W.ACCEPT_FROM
X = W.rank_transform(d, A)
from xgboost import XGBRegressor
m = XGBRegressor(n_estimators=500, max_depth=4, learning_rate=0.03, subsample=0.8, colsample_bytree=0.6, min_child_weight=200, reg_lambda=5.0, tree_method="hist", n_jobs=6, random_state=7, objective="reg:pseudohubererror")
m.fit(X[tr.to_numpy()], np.clip(d.y21[tr].to_numpy(), -0.5, 0.5))
# fresh arm: the 7 features are replaced in BOTH train and test (coverage changed with the CIK map, so mixing would be out-of-distribution)
Xf_all = X.copy()
Xf_all[EDG] = fresh.assign(fdate=d.fdate.to_numpy()).groupby("fdate")[EDG].rank(pct=True).astype("float32").to_numpy()
m2 = XGBRegressor(**m.get_params()); m2.fit(Xf_all[tr.to_numpy()], np.clip(d.y21[tr].to_numpy(), -0.5, 0.5))
dd = d.loc[te, ["fdate", "symbol", "y21"]].copy()
p_stale = m.predict(X[te.to_numpy()]); p_fresh = m2.predict(Xf_all[te.to_numpy()])
res = {}
for tag, p in (("stale", p_stale), ("fresh", p_fresh)):
    z = pd.DataFrame({"fdate": dd.fdate.to_numpy(), "score": p, "y": dd.y21.to_numpy()}).dropna()
    ic = stats.ic_by_date(z, "score", "y", min_n=30)
    res[tag] = {"ic_all": stats.block_bootstrap_mean(ic, 5), "ic_2026_04_on": float(ic[ic.index >= "2026-04-01"].mean()), "ic_2026_09_on": float(ic[ic.index >= "2026-09-05"].mean()),
                "ic_by_month": {str(k_): round(float(v), 4) for k_, v in ic.groupby(pd.to_datetime(ic.index).to_period("M")).mean().items()}}
res["pred_rank_corr_stale_vs_fresh_after_0905"] = float(pd.Series(p_stale[(dd.fdate >= "2026-09-05").to_numpy()]).corr(pd.Series(p_fresh[(dd.fdate >= "2026-09-05").to_numpy()]), method="spearman"))
imp = pd.Series(m.feature_importances_, index=A); res["edgar_feature_importance_share"] = float(imp[EDG].sum() / imp.sum())
imp2 = pd.Series(m2.feature_importances_, index=A); res["edgar_feature_importance_share_fresh"] = float(imp2[EDG].sum() / imp2.sum())
res["staleness_by_month"] = tab.to_dict(orient="index"); res["peak_rss_GB"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2)
json.dump(res, open(os.path.join(OUT, "edgar_recheck_m022.json"), "w"), indent=1, default=str)
print(json.dumps({k_: v for k_, v in res.items() if k_ not in ("staleness_by_month",)}, default=str)[:3000]); print(tab.to_string())
