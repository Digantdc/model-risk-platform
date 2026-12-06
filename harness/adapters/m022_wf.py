"""Re-run M-022 walk-forward configs with M-022's OWN code (code/wf_m022.py run_config), memory-lean:
only the needed columns are loaded (float32), predictions go to OUT_DIR (not into the M-022 repo),
and M-022's results/ files and trial ledger are never written.
usage: M022_DIR=... OUT_DIR=... python -m harness.adapters.m022_wf xgb_A bench_mom121 ..."""
import os, sys, json, resource
import numpy as np, pandas as pd, pyarrow.parquet as pq
M022 = os.environ.get("M022_DIR", "/workspace/markets-platform/repos/swing-excess-return-ranker")
OUT = os.environ.get("OUT_DIR", "/workspace/markets-platform/m022_harness/wf_preds"); os.makedirs(OUT, exist_ok=True)
sys.path.insert(0, os.path.join(M022, "code"))
import wf_m022 as W
W.PRED_DIR = OUT
DS = os.path.join(M022, "data", "dataset_m022.parquet")
names_all = pq.ParquetFile(DS).schema_arrow.names
meta = json.load(open(os.path.join(M022, "results", "dataset_a_meta.json")))
NEED = {"fdate", "symbol", "sector", "daily", "matured_21", "matured_42", "y21", "r_o1_c21", "spy_ret_21", "atr_pct14", "beta_63", "log_dv20", "mae_21",
        "r_12_1", "r_21d", "resid_mom_6_1", "overnight_21", "ins_net_90", "px_52wh", "px_sma50", "rs_1m"} | set(meta["features"])
cols = [c for c in names_all if c in NEED]
d = pd.read_parquet(DS, columns=cols)
for c in d.columns:
    if d[c].dtype == "float64": d[c] = d[c].astype("float32")
d = d.sort_values(["fdate", "symbol"]).reset_index(drop=True); d["fyear"] = d.fdate.dt.year
W._DS[W.DS_PATH] = d
C = W.configs(d)
summ = {}
for n in sys.argv[1:]:
    r = W.run_config(n, C[n])
    s = r["pooled"]["screen"]; ra = r["pooled"]["sel"]["top10_ra_sector"]
    summ[n] = {"ic": s["ic_mean"], "ic_ci": s["ic_ci"], "icir": s["icir"], "ra_top10_excess_pct": ra["excess_mean_pct"], "ra_ci": ra["excess_ci_pct"],
               "vs_spy_pct": ra["vs_spy_pct"], "years_ic_pos": r["gates"]["S1_ic_years_pos"], "gates": r["gates"]}
    json.dump(summ, open(os.path.join(OUT, f"summary_{os.getpid()}.json"), "w"), indent=1, default=str)
print("peak_rss_GB", round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2))
print(json.dumps(summ, default=str))
