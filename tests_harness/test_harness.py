"""Synthetic self-tests for the harness. Run: python -m tests_harness.test_harness"""
import os, sys, tempfile
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from harness import splits, stats, benchmarks, prereg, pit, gate, costs, run, killswitch, card, diagnostics

rng = np.random.default_rng(0)


def synth_panel(n_sym=80, n_days=1400, drift_signal=0.0):
    dates = pd.bdate_range("2019-01-01", periods=n_days)
    rows = []
    for i in range(n_sym):
        r = rng.normal(0.0003, 0.02, n_days)
        c = 50 * np.exp(np.cumsum(r))
        rows.append(pd.DataFrame({"symbol": f"S{i:03d}", "date": dates, "open": c * (1 + rng.normal(0, 0.002, n_days)), "close": c,
                                  "dollar_volume": 10 ** rng.uniform(7, 10)}))
    return pd.concat(rows, ignore_index=True)


def test_purge():
    fd = pd.Series(pd.bdate_range("2015-01-01", "2020-12-31"))
    for name, tr, te in splits.walk_forward_folds(fd, [2018, 2019], horizon=21):
        assert splits.assert_no_overlap(fd, tr, te, 21)
        assert fd[tr].max() < fd[te].min()
    for combo, tr, te in splits.cpcv_folds(fd, 6, 2, 21):
        assert not (tr & te).any()
    print("purge/embargo ok")


def test_leak_detected():
    fd = pd.Series(pd.bdate_range("2015-01-01", "2020-12-31"))
    bad_train = fd < pd.Timestamp("2019-01-01")              # no purge
    te = fd.dt.year == 2019
    try:
        splits.assert_no_overlap(fd, bad_train, te, 21); raise SystemExit("leak NOT detected")
    except AssertionError:
        print("unpurged split correctly rejected")


def test_dsr_pbo_noise():
    S = pd.DataFrame(rng.normal(0, 0.03, (300, 20)))
    p = stats.cscv_pbo(S)["pbo"]
    d = stats.deflated_sharpe(S[S.mean().idxmax()], M=20, horizon=21, step=5)
    assert d["dsr_prob"] < 0.95, d
    assert 0.2 < p < 0.9, p
    print(f"noise: best-of-20 DSR p={d['dsr_prob']:.2f} (should fail) PBO={p:.2f} (should be ~0.5)")


def test_pit():
    df = pd.DataFrame({"fdate": pd.to_datetime(["2020-01-02", "2020-01-03"]), "symbol": ["A", "A"], "y": [0.1, 0.2],
                       "eps_avail": pd.to_datetime(["2020-01-01", "2020-01-05"])})
    f = pit.check(df, horizon=1)
    assert any(x["check"] == "availability" for x in f)
    f2 = pit.check(df, horizon=5, asof="2020-01-06")          # labels at 2020-01-02/03 can't be matured by 01-06
    assert any(x["check"] == "immature_labels" and x["sev"] == "High" for x in f2)
    print("PIT availability leak caught")


def test_end_to_end():
    panel = synth_panel()
    sig = benchmarks.signals(panel)
    lab = benchmarks.forward_excess(panel, 21)
    data = sig.merge(lab, on=["symbol", "fdate"]).merge(panel[["symbol", "date", "dollar_volume"]].rename(columns={"date": "fdate"}))
    data = data[data.fdate.dt.dayofweek == 0].dropna(subset=["y", "mom_12_1"])      # weekly cohorts
    # model A: noise; model B: planted skill (score = y + big noise)
    pa = data[["fdate", "symbol"]].assign(score=rng.normal(size=len(data)))
    pb = data[["fdate", "symbol"]].assign(score=data.y.values + rng.normal(0, 0.15, len(data)))
    with tempfile.TemporaryDirectory() as t:
        led = os.path.join(t, "l.jsonl")
        prereg.register("TEST", "noise", {"a": 1}, None, "2020-2024", led)
        prereg.register("TEST", "skill", {"a": 2}, None, "2020-2024", led)
        asof = panel.date.max()
        ra, Sa = run.score(pa, data, "TEST", "noise", ledger=led, asof=asof)
        rb, Sb = run.score(pb, data, "TEST", "skill", ledger=led, asof=asof)
        assert not any(f["sev"] == "High" for f in rb["pit"]), rb["pit"]
        try:
            run.score(pa, data, "TEST", "unregistered", ledger=led); raise SystemExit("unregistered was scored")
        except SystemExit as e:
            assert "not pre-registered" in str(e)
    assert ra["gate"]["decision"] == "STAY_IN_SHADOW"
    assert rb["ic"]["lo"] > 0 and rb["ladder"]["beats_best"]
    print(f"noise model IC {ra['ic']['mean']:+.3f} gate {ra['gate']['decision']}; planted-skill IC {rb['ic']['mean']:+.3f} beats ladder {rb['ladder']['beats_best']}")
    print("cost per side bps @ $5M/$500M ADV:", costs.per_side_bps([5e6, 5e8]).round(1))


def test_killswitch_card_diag():
    with tempfile.TemporaryDirectory() as t:
        kd = os.path.join(t, "kill"); os.makedirs(kd); repo = os.path.join(t, "repo"); os.makedirs(os.path.join(repo, "state"))
        assert not killswitch.status("M-X", repo, kd)["killed"]
        open(os.path.join(repo, "state", "KILL"), "w").write("monitor RED\n")
        st = killswitch.status("M-X", repo, kd); assert st["killed"] and st["reason"] == "monitor RED"
        try: killswitch.assert_live("M-X", repo, kd); raise SystemExit("kill not enforced")
        except SystemExit as e: assert "halted" in str(e)
        os.remove(os.path.join(repo, "state", "KILL")); open(os.path.join(kd, "ALL.kill"), "w").write("")
        assert killswitch.status("M-Y", None, kd)["killed"]
    assert killswitch.card_declares({"kill_switch": "state/KILL"}) and not killswitch.card_declares({})
    rep = {"model_id": "T", "config": "c", "horizon": 21, "k": 10, "card_rows": [{"key": "rank_ic", "value": 0.02, "ci": [0.0, 0.04]}],
           "gate": {"decision": "STAY_IN_SHADOW", "failed": ["G3_dsr"]}}
    b = card.to_card_block(rep); assert b["rows"][0]["key"] == "rank_ic" and "rating" not in b
    y = pd.Series(np.arange(12.0)); dts = pd.Series(np.repeat([1, 2, 3], 4))
    sh = diagnostics.shuffle_within_date(y, dts); assert sorted(sh[:4]) == [0, 1, 2, 3] and sorted(sh[4:8]) == [4, 5, 6, 7]
    print("kill switch, card block, within-date shuffle ok")


if __name__ == "__main__":
    test_purge(); test_leak_detected(); test_dsr_pbo_noise(); test_pit(); test_end_to_end(); test_killswitch_card_diag(); print("ALL OK")
