"""Unit tests for experiments/b/b0_logic.py (pure logic; no jax, no GPU)."""
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments" / "b"))

import b0_logic as L  # noqa: E402

VENDOR = ROOT / L.VENDOR_REL
GOOD_TITLE = "# B0: smax_ippo_vs_mappo. PRE-REGISTRATION (FROZEN 2026-12-02)"


def test_plan_shape_and_order():
    plan = L.run_plan()
    assert len(plan) == 280
    assert [r["run_index"] for r in plan] == list(range(280))
    assert all(r["method"] == "ippo" for r in plan[:140])
    assert all(r["method"] == "mappo" for r in plan[140:])
    assert [r["scenario"] for r in plan[:140:10]] == list(L.SCENARIOS)
    assert [r["training_seed"] for r in plan[:10]] == list(range(10))
    assert len(L.SCENARIOS) == 14 and len(set(L.SCENARIOS)) == 14
    assert plan[0]["evaluation_key"] == 10000 and plan[279]["evaluation_key"] == 10279


def test_key_ranges_never_overlap():
    assert L.check_key_separation() == []
    rng = L.key_ranges()
    assert rng["train_seeds"] == set(range(10)) and rng["pilot_seeds"] == {100, 101}
    assert [r["evaluation_key"] for r in L.c1_plan()] == list(range(20000, 20014))


def test_key_overlap_is_detected(monkeypatch):
    monkeypatch.setattr(L, "PILOT_KEY_BASE", 10005)
    assert any("overlap" in m for m in L.check_key_separation())


def test_pilot_plan_has_c3_repeat():
    p = L.pilot_plan()
    assert [r["role"] for r in p] == ["P0"] * 4 + ["C3_repeat"]
    assert {r["scenario"] for r in p} == {"2s3z"}
    assert {r["training_seed"] for r in p} == {100, 101}
    assert p[0]["evaluation_key"] == p[-1]["evaluation_key"]


def test_iqm_matches_trim_mean_definition():
    x = np.arange(16, dtype=float).reshape(4, 4)
    assert L.iqm(x) == pytest.approx(np.mean(np.arange(4, 12)))
    stats = pytest.importorskip("scipy.stats")
    r = np.random.default_rng(3).random((10, 14))
    assert L.iqm(r) == pytest.approx(stats.trim_mean(r, 0.25, axis=None))


def test_prob_improvement_known_values():
    hi, lo = np.full((10, 14), 0.8), np.full((10, 14), 0.2)
    assert L.prob_improvement(hi, lo) == 1.0
    assert L.prob_improvement(lo, hi) == 0.0
    assert L.prob_improvement(hi, hi) == 0.5  # all ties
    r = np.random.default_rng(0).random((10, 14))
    assert L.prob_improvement(r, r.copy()) == pytest.approx(0.5)


def test_prob_improvement_matches_mannwhitney():
    stats = pytest.importorskip("scipy.stats")
    r = np.random.default_rng(1)
    x, y = np.round(r.random((10, 5)), 1), np.round(r.random((10, 5)), 1)  # ties likely
    want = np.mean([stats.mannwhitneyu(x[:, j], y[:, j], alternative="greater")[0] / 100
                    for j in range(5)])
    assert L.prob_improvement(x, y) == pytest.approx(want)


def test_bootstrap_deterministic_and_covers_point():
    r = np.random.default_rng(2)
    x = np.clip(r.normal(0.6, 0.2, (10, 14)), 0, 1)
    y = np.clip(r.normal(0.4, 0.2, (10, 14)), 0, 1)
    a = L.boot_prob_improvement(x, y, reps=2000)
    assert a == L.boot_prob_improvement(x, y, reps=2000)
    assert a[1] <= a[0] <= a[2] and a[1] > 0.5
    i = L.boot_iqm(x, reps=2000)
    assert i[1] <= i[0] <= i[2]
    sm = L.boot_scenario_means(x, reps=500)
    assert len(sm) == 14 and all(lo <= m <= hi for m, lo, hi in sm)


def test_bootstrap_interval_contains_half_for_identical_methods():
    x = np.random.default_rng(4).random((10, 14))
    p, lo, hi = L.boot_prob_improvement(x, x.copy(), reps=2000)
    assert p == pytest.approx(0.5) and lo <= 0.5 <= hi


def test_bootstrap_resamples_within_scenario():
    cols = np.stack([np.full(10, 0.1), np.full(10, 0.9)], axis=1)
    rs = L._resample(cols, np.random.default_rng(0), 50)
    assert set(np.unique(rs[:, :, 0])) == {0.1} and set(np.unique(rs[:, :, 1])) == {0.9}


def _row(**kw):
    row = {
        "method": "ippo", "scenario": "3m", "training_seed": 0, "evaluation_key": 10000,
        "win_rate": 0.5, "episodes": 1024, "crash_nan_flag": "ok", "wallclock_s": 1.0,
        "train_win_rate_last": 0.4, "jax_version": "x", "jaxlib_version": "x",
        "jaxmarl_version": "x", "flax_version": "x", "commit": "x",
    }
    row.update(kw)
    return row


def test_validate_row():
    assert L.validate_row(_row()) == []
    assert L.validate_row(_row(method="mappo", scenario="2s3z", training_seed=3,
                               evaluation_key=10000 + 140 + 13)) == []
    assert L.validate_row(_row(method="random", scenario="3s5z", training_seed=-1,
                               evaluation_key=20003)) == []
    for bad in (_row(evaluation_key=10001), _row(scenario="nope"), _row(win_rate=1.5),
                _row(crash_nan_flag="maybe"), _row(crash_nan_flag="crash", win_rate=0.3),
                _row(training_seed=77), _row(episodes=10), _row(method="qmix")):
        assert L.validate_row(bad)
    assert L.validate_row({"method": "ippo"})


def _full_rows(mappo_edge=0.0):
    rng = np.random.default_rng(5)
    rows = []
    for r in L.run_plan():
        edge = mappo_edge if r["method"] == "mappo" else 0.0
        wr = float(np.clip(rng.normal(0.5 + edge, 0.1), 0, 1))
        rows.append(_row(method=r["method"], scenario=r["scenario"],
                         training_seed=r["training_seed"], evaluation_key=r["evaluation_key"],
                         win_rate=wr))
    for r in L.c1_plan():
        rows.append(_row(method="random", scenario=r["scenario"], training_seed=-1,
                         evaluation_key=r["evaluation_key"], win_rate=0.0))
    return rows


def test_summarise_and_fail_closed():
    rows = _full_rows(0.3)
    assert all(L.validate_row(r) == [] for r in rows)
    s = L.summarise(rows)
    assert s["h1_supported"] and s["poi_mappo_over_ippo"][1] > 0.5
    assert not s["K1_triggered"] and not s["K2_triggered"]
    with pytest.raises(ValueError):
        L.summarise(rows[1:])  # a missing run is not silently dropped


def test_summarise_k1_and_k2():
    rows = _full_rows()
    for r in rows[:20]:
        r.update(crash_nan_flag="nan", win_rate=0.0)  # 20 of 280 runs
    assert L.summarise(rows)["K1_triggered"]
    rows = _full_rows()
    for r in rows:
        if r["method"] == "random":
            r["win_rate"] = 1.0
    assert L.summarise(rows)["K2_triggered"]


@pytest.fixture
def vendor(tmp_path):
    d = tmp_path / "v"
    shutil.copytree(VENDOR, d, ignore=shutil.ignore_patterns("__pycache__"))
    return d


def test_vendor_ok_and_recorded_hashes():
    assert L.check_vendor(VENDOR) == []
    readme = (VENDOR / "README.md").read_text(encoding="utf-8")
    assert L.SOURCE_COMMIT in readme
    assert all(h in readme for h in L.UPSTREAM_SHA256.values())
    assert "Apache-2.0" in readme


def test_vendor_detects_tampering_and_missing(vendor):
    (vendor / "ippo_rnn_smax.orig.py").write_text("changed", encoding="utf-8")
    assert any("sha256" in m for m in L.check_vendor(vendor))
    (vendor / "mappo_rnn_smax.py").unlink()
    assert any("edited trainer missing" in m for m in L.check_vendor(vendor))


def test_vendor_detects_extra_edit(vendor):
    p = vendor / "mappo_rnn_smax.py"
    p.write_text(p.read_text(encoding="utf-8").replace("GAMMA", "GAMMX", 1), encoding="utf-8")
    assert any("more than the registered edits" in m for m in L.check_vendor(vendor))


def test_freeze_gate(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    ok = GOOD_TITLE + "\n\nbody\n"
    assert L.freeze_problems(ok, vendor, pilot) == ["pilot evidence (P0 and C3) does not exist"]
    pilot.write_text("P0 done\n", encoding="utf-8")
    assert L.freeze_problems(ok, vendor, pilot) == []
    draft = "# B0: smax_ippo_vs_mappo. PRE-REGISTRATION (DRAFT, NOT FROZEN)\n- x: TBD-AT-FREEZE\n"
    msgs = L.freeze_problems(draft, vendor, pilot)
    assert any("not frozen" in m for m in msgs) and any("TBD-AT-FREEZE" in m for m in msgs)
    assert any("TBD-AT-FREEZE" in m for m in L.freeze_problems(ok + "TBD-AT-FREEZE", vendor, pilot))
    relaxed = L.freeze_problems(draft, vendor, None, require_frozen=False, require_pilot=False)
    assert len(relaxed) == 1 and "TBD-AT-FREEZE" in relaxed[0]


@pytest.mark.parametrize("title,good", [
    ("# B0: x (FROZEN 2026-12-02)", True),
    ("# B0: x (FROZEN 2026-12-02) ", False),
    ("# B0: x (FROZEN 26-12-02)", False),
    ("# A1: x (FROZEN 2026-12-02)", False),
    ("# B0: x (DRAFT, NOT FROZEN)", False),
])
def test_title_regex(title, good):
    assert bool(L.TITLE_RE.match(title)) is good


def test_draft_prereg_refuses_today():
    text = (ROOT / "experiments" / "b" / "b0_smax_ippo_vs_mappo.md").read_text(encoding="utf-8")
    if L.TITLE_RE.match(text.splitlines()[0]) is None:
        assert L.freeze_problems(text, VENDOR, ROOT / "no_such_file")
