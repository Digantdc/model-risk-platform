"""Scorer CLI.  python -m harness.run --model M-022 --config xgb_A --preds preds.parquet --data data.parquet
preds : fdate, symbol, score  (BENCHMARK_PROTOCOL.md section 5 submission format)
data  : fdate, symbol, y (excess label at horizon) [, dollar_volume] [, benchmark signal columns]
Writes <out>/report_<model>_<config>.json and .md.  Refuses unregistered configs unless --allow-unregistered.
"""
from __future__ import annotations
import argparse, json, os
import numpy as np
import pandas as pd
from . import stats, benchmarks, costs, prereg, pit, gate


def score(preds: pd.DataFrame, data: pd.DataFrame, model_id: str, config: str, horizon=21, step=5, k=10,
          others: pd.DataFrame | None = None, extra_ledgers=(), model_class="ranker", ledger=prereg.LEDGER,
          allow_unregistered=False, asof=None):
    reg = prereg.is_registered(model_id, config, ledger)
    if not reg and not allow_unregistered:
        raise SystemExit(f"{model_id}/{config} is not pre-registered -- run prereg.register first")
    df = data.merge(preds[["fdate", "symbol", "score"]], on=["fdate", "symbol"], how="inner")
    rep = {"model_id": model_id, "config": config, "registered": reg, "horizon": horizon, "step": step, "k": k,
           "rows": int(len(df)), "dates": int(df.fdate.nunique())}
    rep["pit"] = pit.check(df, horizon=horizon, asof=asof)
    block = max(int(np.ceil(horizon / step)), 1)
    ic = stats.ic_by_date(df, "score", "y")
    rep["ic"] = stats.block_bootstrap_mean(ic, block)
    rep["icir"] = float(ic.mean() / ic.std(ddof=1)) if len(ic) > 2 else None
    rep["ic_by_year"] = {str(y): round(float(v), 4) for y, v in ic.groupby(pd.to_datetime(ic.index).year).mean().items()}
    lad, S = benchmarks.ladder_report(df, "score", "y", k, horizon, step)
    rep["ladder"] = lad
    # net of cost, 1x and 2x (top-k excess minus round-trip cost of the names held)
    top = df.sort_values(["fdate", "score"], ascending=[True, False]).groupby("fdate").head(k).copy()
    for tag, st in (("net_1x", 1.0), ("net_2x", 2.0)):
        top["net"] = costs.apply(top.rename(columns={"y": "ret"}), "ret", "dollar_volume", stress=st)
        rep[tag] = stats.block_bootstrap_mean(top.groupby("fdate").net.mean(), block)
    net = top.assign(net=costs.apply(top.rename(columns={"y": "ret"}), "ret", "dollar_volume", stress=1.0)).groupby("fdate").net.mean()
    M = prereg.trial_count(model_id, ledger, extra_ledgers)
    cfgS = pd.DataFrame({config: net})
    if others is not None and len(others.columns):
        cfgS = cfgS.join(others, how="inner")
    srv = float(np.var([cfgS[c].mean() / cfgS[c].std(ddof=1) for c in cfgS])) if cfgS.shape[1] > 1 else None
    rep["dsr"] = stats.deflated_sharpe(net, M, srv, horizon, step)
    rep["pbo"] = {k_: v for k_, v in stats.cscv_pbo(cfgS).items() if k_ != "logits"}
    # card rows in the policy.json ranker vocabulary
    rep["card_rows"] = [
        {"key": "rank_ic", "value": round(rep["ic"]["mean"], 4), "ci": [round(rep["ic"]["lo"], 4), round(rep["ic"]["hi"], 4)]},
        {"key": "icir", "value": None if rep["icir"] is None else round(rep["icir"], 3)},
        {"key": "excess_h", "value": round(lad["series"]["score"]["topk_excess"]["mean"] * 100, 3), "unit": "pp", "horizon_sessions": horizon},
        {"key": "n_obs", "value": rep["rows"]}]
    rep["gate"] = gate.evaluate(rep, model_class)
    return rep, S


def to_md(rep: dict) -> str:
    L = [f"# Harness report: {rep['model_id']} / {rep['config']}", "",
         f"rows {rep['rows']:,} | dates {rep['dates']} | horizon {rep['horizon']} | step {rep['step']} | top-{rep['k']}", "",
         "| metric | mean | 95% CI |", "|---|---|---|",
         f"| rank IC | {rep['ic']['mean']:+.4f} | [{rep['ic']['lo']:+.4f}, {rep['ic']['hi']:+.4f}] |",
         f"| top-k excess (gross) | {rep['ladder']['series']['score']['topk_excess']['mean']*100:+.2f}pp | [{rep['ladder']['series']['score']['topk_excess']['lo']*100:+.2f}, {rep['ladder']['series']['score']['topk_excess']['hi']*100:+.2f}] |",
         f"| net of 1x cost | {rep['net_1x']['mean']*100:+.2f}pp | [{rep['net_1x']['lo']*100:+.2f}, {rep['net_1x']['hi']*100:+.2f}] |",
         f"| net of 2x cost | {rep['net_2x']['mean']*100:+.2f}pp | [{rep['net_2x']['lo']*100:+.2f}, {rep['net_2x']['hi']*100:+.2f}] |",
         f"| deflated Sharpe p | {rep['dsr']['dsr_prob']:.3f} | trials M={rep['dsr']['trials']}, T_eff={rep['dsr']['T_eff']:.0f} |",
         f"| PBO | {rep['pbo']['pbo']} | configs {rep['pbo']['n_configs']} |", "",
         "## Benchmark ladder (paired, model minus benchmark, top-k excess)", "", "| benchmark | its top-k excess | paired diff | CI |", "|---|---|---|---|"]
    for b, p in rep["ladder"]["paired"].items():
        s = rep["ladder"]["series"][b]["topk_excess"]
        L.append(f"| {b} | {s['mean']*100:+.2f}pp | {p['mean']*100:+.2f}pp | [{p['lo']*100:+.2f}, {p['hi']*100:+.2f}] |")
    L += ["", f"## Gate: **{rep['gate']['decision']}**", "", "| criterion | pass | need |", "|---|---|---|"]
    L += [f"| {c['id']} | {'yes' if c['pass'] else 'NO'} | {c['need']} |" for c in rep["gate"]["criteria"]]
    L += ["", "## PIT findings", ""] + [f"- {f}" for f in rep["pit"]]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--config", required=True)
    ap.add_argument("--preds", required=True); ap.add_argument("--data", required=True)
    ap.add_argument("--horizon", type=int, default=21); ap.add_argument("--step", type=int, default=5)
    ap.add_argument("--k", type=int, default=10); ap.add_argument("--out", default="results_harness")
    ap.add_argument("--extra-ledger", action="append", default=[]); ap.add_argument("--allow-unregistered", action="store_true"); ap.add_argument("--asof", default=None)
    a = ap.parse_args()
    rep, _ = score(pd.read_parquet(a.preds), pd.read_parquet(a.data), a.model, a.config, a.horizon, a.step, a.k,
                   extra_ledgers=a.extra_ledger, allow_unregistered=a.allow_unregistered, asof=a.asof)
    os.makedirs(a.out, exist_ok=True)
    base = os.path.join(a.out, f"report_{a.model}_{a.config}")
    json.dump(rep, open(base + ".json", "w"), indent=1, default=str)
    open(base + ".md", "w").write(to_md(rep))
    print(open(base + ".md").read())


if __name__ == "__main__":
    main()
