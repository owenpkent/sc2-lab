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
    assert [r["role"] for r in p] == ["P0"] * 4 + ["C3"]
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
        "win_rate": 0.5, "episodes": 1024, "wins": 512, "losses": 400, "draws": 12,
        "timeouts": 100, "mean_episode_length": 40.0, "crash_nan_flag": "ok", "restarts": 0,
        "wallclock_s": 1.0, "train_win_rate_last": 0.4, "backend": "gpu", "device_name": "x",
        "driver": "x",
        "mem_fraction": "0.5", "jax_version": "x", "jaxlib_version": "x",
        "jaxmarl_version": "x", "flax_version": "x", "optax_version": "x",
        "distrax_version": "x", "numpy_version": "x", "trainer_sha256": "x",
        "config_sha256": "x", "commit": "x", "head_commit": "x",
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
                _row(training_seed=77), _row(episodes=10), _row(method="qmix"),
                _row(wins=500), _row(draws=13), _row(restarts=3), _row(restarts=-1),
                _row(restarts=""), _row(restarts="1.5"), _row(head_commit=""),
                _row(crash_nan_flag="nan", win_rate=0.0, wins=1)):
        assert L.validate_row(bad)
    assert L.validate_row({"method": "ippo"})
    assert all(L.validate_row(_row(restarts=n)) == [] for n in (0, 1, 2, "2"))
    old = _row()
    del old["restarts"], old["head_commit"]
    assert L.validate_row(old) == ["missing column restarts", "missing column head_commit"]


def test_result_columns_match_the_registration_order():
    cols = list(L.RESULT_COLUMNS)
    assert cols.index("restarts") == cols.index("crash_nan_flag") + 1
    assert cols[-2:] == ["commit", "head_commit"] and len(cols) == len(set(cols))


def _full_rows(mappo_edge=0.0):
    rng = np.random.default_rng(5)
    rows = []
    for r in L.run_plan():
        edge = mappo_edge if r["method"] == "mappo" else 0.0
        wins = int(np.clip(rng.normal(0.5 + edge, 0.1), 0, 1) * 1024)
        rows.append(_row(method=r["method"], scenario=r["scenario"],
                         training_seed=r["training_seed"], evaluation_key=r["evaluation_key"],
                         win_rate=wins / 1024, wins=wins, losses=1024 - wins, draws=0,
                         timeouts=0))
    for r in L.c1_plan():
        rows.append(_row(method="random", scenario=r["scenario"], training_seed=-1,
                         evaluation_key=r["evaluation_key"], win_rate=0.0, wins=0, losses=1024,
                         draws=0, timeouts=0))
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


def _set_wr(rows, method, scenario, wr):
    for r in rows:
        if r["method"] == method and r["scenario"] == scenario:
            r["win_rate"] = wr


def test_k2_is_judged_on_2s3z_only():
    rows = _full_rows()  # trained ~0.5 everywhere, random 0.0 everywhere
    assert not L.summarise(rows)["K2_triggered"]
    _set_wr(rows, "random", "2s3z", 0.95)  # both methods at or below random on 2s3z only
    s = L.summarise(rows)
    assert s["K2_triggered"]
    assert s["flagged_not_above_random"]["ippo"] == ["2s3z"]  # descriptive output kept
    rows = _full_rows()
    _set_wr(rows, "random", "2s3z", 0.95)
    _set_wr(rows, "mappo", "2s3z", 0.99)  # one method above random: not triggered
    assert not L.summarise(rows)["K2_triggered"]
    rows = _full_rows()
    for m in ("ippo", "mappo"):
        _set_wr(rows, m, "2s3z", 0.3)
    _set_wr(rows, "random", "2s3z", 0.3)  # exactly at random counts as not beating it
    assert L.summarise(rows)["K2_triggered"]


def test_k2_needs_a_measured_2s3z_control():
    rows = _full_rows()  # trained ~0.5 on 2s3z
    for r in rows:
        if r["method"] == "random" and r["scenario"] == "2s3z":
            # the control crashed after its restarts: zero episodes, win rate 0
            r.update(crash_nan_flag="crash", episodes=0, win_rate=0.0, wins=0, losses=0)
    with pytest.raises(ValueError, match="no measured C1 random control for 2s3z"):
        L.summarise(rows)
    rows = _full_rows()
    for r in rows:
        if r["method"] == "random" and r["scenario"] == "2s3z":
            r.update(episodes=512)  # ran, but not the registered 1,024 episodes
    with pytest.raises(ValueError, match="2s3z"):
        L.summarise(rows)
    rows = _full_rows()
    for r in rows:
        if r["method"] == "random" and r["scenario"] == "3m":
            r.update(crash_nan_flag="crash", episodes=0, win_rate=0.0)
    s = L.summarise(rows)  # another scenario's failed control is reported, not used as a floor
    assert s["c1_failed"] == ["3m"] and "3m" not in s["c1_random"] and not s["K2_triggered"]


def test_registered_effect_size_and_reading():
    rng = np.random.default_rng(3)
    x = np.clip(rng.normal(0.70, 0.05, (10, 14)), 0, 1)
    y = np.clip(rng.normal(0.50, 0.05, (10, 14)), 0, 1)
    pt, lo, hi = L.boot_mean_difference(x, y)
    assert pt == pytest.approx(float(x.mean() - y.mean())) and lo < pt < hi
    assert L.boot_mean_difference(y, x)[0] == pytest.approx(-pt)
    assert L.boot_mean_difference(x, y) == L.boot_mean_difference(x, y)  # seeded
    assert L.effect_reading(True, 0.06, 0.20) == "meaningful_difference"
    assert L.effect_reading(True, -0.20, -0.06) == "meaningful_difference"
    assert L.effect_reading(False, 0.06, 0.20) == "small_or_uncertain"  # H1 must hold too
    assert L.effect_reading(True, 0.02, 0.20) == "small_or_uncertain"  # straddles the margin
    assert L.effect_reading(True, 0.01, 0.04) == "practically_equivalent"  # whatever PoI says
    assert L.effect_reading(False, -0.05, 0.05) == "practically_equivalent"
    s = L.summarise(_full_rows(0.3))
    d = s["d_mappo_minus_ippo"]
    assert d[1] > L.MARGIN and s["reading"] == "meaningful_difference"
    s = L.summarise(_full_rows(0.0))
    assert s["reading"] in ("practically_equivalent", "small_or_uncertain")
    assert abs(s["d_mappo_minus_ippo"][0]) < 0.05


def _rows_by(wins_for):
    """A full, valid results file where wins_for(method, seed) gives wins out of 1,024."""
    rows = []
    for r in L.run_plan():
        wins = wins_for(r["method"], r["training_seed"])
        rows.append(_row(method=r["method"], scenario=r["scenario"],
                         training_seed=r["training_seed"], evaluation_key=r["evaluation_key"],
                         win_rate=wins / 1024, wins=wins, losses=1024 - wins, draws=0,
                         timeouts=0))
    for r in L.c1_plan():
        rows.append(_row(method="random", scenario=r["scenario"], training_seed=-1,
                         evaluation_key=r["evaluation_key"], win_rate=0.0, wins=0, losses=1024,
                         draws=0, timeouts=0))
    return rows


def test_trainer_is_chosen_by_d_when_poi_points_the_other_way():
    # Every IPPO seed wins 707 of 1,024. Eight MAPPO seeds win 717 and two win none: MAPPO beats
    # IPPO in most pairings and is far worse on average.
    rows = _rows_by(lambda m, seed: 707 if m == "ippo" else (717 if seed < 8 else 0))
    assert all(L.validate_row(r) == [] for r in rows)
    s = L.summarise(rows)
    assert not s["K1_triggered"] and not s["K2_triggered"]
    assert s["reading"] == "meaningful_difference"
    assert s["poi_mappo_over_ippo"][0] == pytest.approx(0.80)
    assert s["d_mappo_minus_ippo"][0] == pytest.approx(-0.130, abs=0.001)
    d = s["decision"]
    assert d["pipeline_fit"] and d["default_trainer"] == "ippo"
    assert d["poi_favours"] == "mappo" and d["d_favours"] == "ippo"
    assert not d["directions_agree"]
    assert s["below_half"] == {"ippo": [], "mappo": []}  # means 0.69 and 0.56


def test_decision_rule():
    fit = dict(k1=False, k2=False, above_floor=True)
    assert L.decide("meaningful_difference", 0.2, 0.9, **fit)["default_trainer"] == "mappo"
    assert L.decide("meaningful_difference", -0.2, 0.1, **fit)["default_trainer"] == "ippo"
    assert L.decide("practically_equivalent", 0.01, 0.6, **fit)["default_trainer"] == "ippo"
    assert L.decide("small_or_uncertain", 0.04, 0.7, **fit)["default_trainer"] == "ippo"
    # No trainer is named unless the pipeline is fit.
    for broken in (dict(k1=True, k2=False, above_floor=True),
                   dict(k1=False, k2=True, above_floor=False),
                   dict(k1=False, k2=False, above_floor=False)):
        out = L.decide("meaningful_difference", 0.2, 0.9, **broken)
        assert not out["pipeline_fit"] and out["default_trainer"] is None


def test_k2_fails_closed_without_2s3z_control_row():
    rows = [r for r in _full_rows() if not (r["method"] == "random" and r["scenario"] == "2s3z")]
    with pytest.raises(ValueError, match="2s3z"):
        L.summarise(rows)


SPAN = "## Question\nWhat?\n\n## Kill criteria\n- K1\n"


def _reg(header="# B0: x\n\nStatus: draft\n", span=SPAN, tail="", nl="\n"):
    text = header + span + ("\n## Post-freeze record\n" + tail if tail is not None else "")
    return text.replace("\n", nl)


def test_registration_hash_normalisation_and_scope():
    base = L.registration_hash(_reg())
    assert len(base) == 64
    assert L.registration_hash(_reg(nl="\r\n")) == base
    assert L.registration_hash(_reg(span="## Question  \nWhat?\t\n\n## Kill criteria\n- K1\n\n\n")
                               ) == base
    assert L.registration_hash(_reg(header="# other title\n\nFrozen on: today\n")) == base
    assert L.registration_hash(_reg(tail="2026-12-05 amendment: x\n")) == base
    assert L.registration_hash(_reg(header="# B0: x\n\nRegistration sha256: " + "a" * 64 + "\n")
                               ) == base
    for i in range(len(SPAN)):
        changed = SPAN[:i] + ("Z" if SPAN[i] != "Z" else "Y") + SPAN[i + 1:]
        if SPAN[i] == "\n":
            continue  # newline swaps are covered by the whitespace test above
        assert L.registration_hash(_reg(span=changed)) != base, i
    assert L.registration_hash(_reg(span=SPAN + "- K2\n")) != base
    assert L.registered_span("no headings") == ""


def test_registration_hash_problem():
    def signed(h=None, **kw):
        h = h or L.registration_hash(_reg(**kw))
        return _reg(header=f"# B0: x\n\nRegistration sha256: {h}\n", **kw)

    assert L.registration_hash_problem(signed()) is None
    assert L.registration_hash_problem(signed(tail="2026-12-05 results\n")) is None
    assert L.registration_hash_problem(_reg()) is not None  # missing
    for bad in ("abc", "A" * 64, "a" * 63, "a" * 64):
        assert L.registration_hash_problem(signed(bad)) is not None, bad
    edited = signed().replace("- K1", "- K1 (relaxed)")
    assert "edited after the freeze" in L.registration_hash_problem(edited)


def test_registration_hash_enforced_by_freeze_gate(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert L.freeze_problems(_frozen(), vendor, pilot) == []
    assert any("Registration sha256" in m for m in
               L.freeze_problems(_frozen(sign=False), vendor, pilot))
    assert any("edited after the freeze" in m for m in
               L.freeze_problems(_frozen().replace("123.4", "99.9"), vendor, pilot))


def test_draft_registration_has_one_post_freeze_heading():
    text = (ROOT / "experiments" / "b" / "b0_smax_ippo_vs_mappo.md").read_text(encoding="utf-8")
    assert text.splitlines().count(L.POST_FREEZE_HEADING) == 1
    assert L.registered_span(text).startswith("## ")
    assert L.registration_hash(text) == L.registration_hash(text + "\n2026-12-09 note\n")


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
    assert any("pinned sha256" in m for m in L.check_vendor(vendor))


HEX = "a" * 40
FROZEN = (
    "- Commit at freeze: {c}\n- Python packages: x; environment hash (printed by `--env-hash`:\n"
    "  sha256 of the sorted `name==version` list of every installed distribution) {h}\n"
    "- GPU and driver: RTX, driver 1; confirmed {d}\n"
    "- Pilot wall-clock per run (from P0): {w}\n"
)


def _frozen(c=HEX, h="b" * 64, d="2026-12-02", w="123.4", sign=True):
    body = "## Frozen values\n\n" + FROZEN.format(c=c, h=h, d=d, w=w)
    if not sign:
        return GOOD_TITLE + "\n\n" + body
    text = GOOD_TITLE + "\n\nRegistration sha256: {}\n\n" + body
    return text.format(L.registration_hash(text.format("0" * 64)))


def _pilot_text(flag="ok", commit=HEX, n_p0=4, c3=True, repeats="exactly"):
    """Evidence lines written with the harness's own writer (`pilot_line`) and the plan's own
    role strings, so the writer and the parser cannot drift apart unnoticed."""
    plan = L.pilot_plan()
    out = []
    for r in plan:
        if r["role"] == "C3" and not c3:
            continue
        if r["role"] == "P0" and sum(1 for ln in out if ln.startswith("P0")) >= n_p0:
            continue
        extra = {"repeats": repeats} if r["role"] == "C3" and repeats else {}
        out.append(L.pilot_line(r["role"], method=r["method"], scenario=r["scenario"],
                                seed=r["training_seed"], key=r["evaluation_key"], flag=flag,
                                commit=commit, **extra))
    return "\n".join(out) + "\n"


def test_pilot_roundtrip_writer_to_parser():
    lines = [L.pilot_line(r["role"], method=r["method"], flag="ok", commit=HEX,
                          **({"repeats": "exactly"} if r["role"] == "C3" else {}))
             for r in L.pilot_plan()]
    assert L.pilot_problems("\n".join(lines) + "\n") == []
    assert L.pilot_problems(_pilot_text()) == []
    assert [d["role"] for d in L.parse_pilot("\n".join(lines))] == [r["role"]
                                                                    for r in L.pilot_plan()]


def test_freeze_gate(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    ok = _frozen()
    assert L.freeze_problems(ok, vendor, pilot) == ["pilot evidence (P0 and C3) does not exist"]
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert L.freeze_problems(ok, vendor, pilot) == []
    draft = "# B0: smax_ippo_vs_mappo. PRE-REGISTRATION (DRAFT, NOT FROZEN)\n- x: TBD-AT-FREEZE\n"
    msgs = L.freeze_problems(draft, vendor, pilot)
    assert any("not frozen" in m for m in msgs) and any("TBD-AT-FREEZE" in m for m in msgs)
    assert any("TBD-AT-FREEZE" in m for m in L.freeze_problems(ok + "TBD-AT-FREEZE", vendor, pilot))
    relaxed = L.freeze_problems(draft, vendor, None, require_frozen=False, require_pilot=False)
    assert len(relaxed) == 1 and "TBD-AT-FREEZE" in relaxed[0]


@pytest.mark.parametrize("kw", [{"c": "x"}, {"c": "A" * 40}, {"h": "x"}, {"d": "yes"},
                                {"w": "soon"}])
def test_frozen_junk_is_rejected(tmp_path, vendor, kw):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert L.freeze_problems(_frozen(**kw), vendor, pilot)


def test_frozen_missing_field_is_rejected(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    text = GOOD_TITLE + "\n- Commit at freeze: " + HEX + "\n"
    assert any("missing" in m for m in L.freeze_problems(text, vendor, pilot))


@pytest.mark.parametrize("kw", [{"flag": "crash"}, {"flag": "hook_mismatch"}, {"n_p0": 3},
                                {"c3": False}, {"commit": "x"},
                                {"repeats": "not_compared"}, {"repeats": None},
                                {"repeats": "maybe"}])
def test_pilot_evidence_must_be_complete_and_ok(tmp_path, vendor, kw):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(**kw), encoding="utf-8")
    assert L.freeze_problems(_frozen(), vendor, pilot)
    pilot.write_text("some other file\n", encoding="utf-8")
    assert L.freeze_problems(_frozen(), vendor, pilot)


def test_c3_repeats_is_required_but_need_not_be_exact():
    assert L.pilot_problems(_pilot_text(repeats="exactly")) == []
    assert L.pilot_problems(_pilot_text(repeats="approximately")) == []
    for bad in ("not_compared", None, "maybe"):
        why = L.pilot_problems(_pilot_text(repeats=bad))
        assert len(why) == 1 and "repeats" in why[0] and "C3" in why[0]
    # a repeats field on a P0 line does not stand in for the C3 one
    text = _pilot_text(repeats=None).replace("P0 method", "P0 repeats=exactly method", 1)
    assert L.pilot_problems(text)


def test_repeat_verdict_values():
    assert L.repeat_verdict(0.0, True) == "exactly"
    assert L.repeat_verdict(0.0, False) == "approximately"
    assert L.repeat_verdict(1e-7, True) == "approximately"
    assert L.repeat_verdict(None, True) == "not_compared"
    assert {L.repeat_verdict(0.0, True), L.repeat_verdict(1.0, True)} <= set(L.C3_REPEATS_OK)


def test_env_hash_is_order_free_and_normalised():
    a = [("Flax", "0.12.12"), ("jax_lib", "1.0"), ("ruamel.yaml", "2")]
    b = [("ruamel-yaml", "2"), ("flax", "0.12.12"), ("jax-lib", "1.0")]
    assert L.env_hash(a) == L.env_hash(b) == L.env_hash(a + a)
    assert L.HEX64.match(L.env_hash(a))
    assert L.env_hash(a) != L.env_hash(a + [("extra", "1")])
    assert L.env_hash(a) != L.env_hash([("Flax", "0.12.13")] + a[1:])
    assert L.env_hash([]) == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"


def test_env_problem():
    h = L.env_hash([("a", "1")])
    assert L.env_problem(h, h) is None
    assert "differs" in L.env_problem(h, L.env_hash([("a", "2")]))
    assert L.env_problem(None, h) and L.env_problem("TBD-AT-FREEZE", h) and L.env_problem("", h)


def test_env_hash_is_a_frozen_field_with_the_registered_wording(tmp_path, vendor):
    assert L.frozen_value(_frozen(h="c" * 64), L.ENV_FIELD) == "c" * 64
    assert L.frozen_value(_frozen(h="c" * 64).replace("environment hash", "pip hash"),
                          L.ENV_FIELD) is None
    prereg = (ROOT / "experiments" / "b" / "b0_smax_ippo_vs_mappo.md").read_text(encoding="utf-8")
    assert "uv pip freeze" not in prereg and "--env-hash" in prereg
    if L.PLACEHOLDER in prereg:  # the draft: the field is found and still a placeholder
        assert L.frozen_value(prereg, L.ENV_FIELD) == L.PLACEHOLDER


def test_pilot_lines_from_two_commits_rejected():
    text = _pilot_text() + "P0 method=mappo flag=ok commit=" + "c" * 40 + "\n"
    assert any("different commits" in m for m in L.pilot_problems(text))


def test_pinned_trainer_hashes_catch_any_edit(vendor):
    p = vendor / "ippo_rnn_smax.py"
    s = p.read_text(encoding="utf-8")
    key = 'config["NUM_UPDATES"]'
    assert key in s
    p.write_text(s.replace(key, 'config["NUM_UPDATES"]  # x\n        config["LR"] = 0.1', 1),
                 encoding="utf-8")
    assert any("pinned sha256" in m for m in L.check_vendor(vendor))


def test_tree_problems():
    head, old = "a" * 40, "b" * 40
    assert L.tree_problems(head, head, False, []) == []
    assert L.tree_problems("x", head, True, []) and L.tree_problems(old, head, False, [])
    assert L.tree_problems(old, head, True, ["experiments/b/b0_logic.py"])
    assert L.tree_problems(old, head, True, ["experiments/b/vendor/jaxmarl_3f4f3d3/x.py"])
    ok = ["experiments/b/_evidence/b0_pilot.txt", L.RESULTS_REL, "experiments/b/foo.md",
          "tests/test_b0_logic.py"]
    assert L.tree_problems(old, head, True, ok) == []


def test_dirty_problems():
    assert L.dirty_problems([]) == []
    assert L.dirty_problems([f" M {L.RESULTS_REL}", "?? experiments/b/_evidence/c4/x.csv",
                             " M tests/test_b0_logic.py"]) == []
    assert L.dirty_problems([" M experiments/b/b0_logic.py"])
    assert L.dirty_problems(["?? experiments/b/new_file.py"])


def test_resume_refuses_other_commit():
    rows = [{"commit": HEX}, {"commit": HEX}]
    assert L.resume_problems(rows, HEX) == []
    assert L.resume_problems(rows + [{"commit": "c" * 40}], HEX)
    assert L.resume_problems([], HEX) == []


def test_hook_tolerance():
    assert L.HOOK_TOL == 0.15
    assert L.hook_problem(0.50, 0.40) is None
    assert L.hook_problem(0.50, 0.66) is not None
    assert L.hook_problem(0.0, 0.0) is None
    assert L.hook_problem(0.5, "") is not None


def test_outcome_counts_from_end_states():
    allies = [2, 0, 0, 1, 3]
    enemies = [0, 1, 0, 2, 0]
    fin = [True, True, True, True, False]
    c = L.outcome_counts(allies, enemies, fin)
    assert c == {"wins": 1, "losses": 1, "draws": 1, "timeouts": 1}


def test_c4_csv_and_names():
    s = L.c4_csv([1, 0], [0, 2], [10, 20], [0, 1], [0, 0])
    assert s.splitlines()[0] == ",".join(L.C4_COLUMNS) and len(s.splitlines()) == 3
    assert L.c4_sidecar_name("ippo", "3m", 0, 10000) == "ippo_3m_seed0_key10000.csv"
    assert set(L.C4_SCENARIOS) == {"3m", "5m_vs_6m", "27m_vs_30m"}


def test_batch_estimate():
    e = L.batch_estimate([100.0, 300.0], [10.0, 20.0])
    assert e["per_run_s"] == 200.0 and e["total_s"] == 280 * 200.0 + 14 * 15.0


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


# ---------- batch stops before training on a failed K2 control (mocked) ----------


def test_k2_control_problem():
    rows = _full_rows()
    assert L.k2_control_problem(rows) is None
    for r in rows:
        if r["method"] == "random" and r["scenario"] == "2s3z":
            r.update(crash_nan_flag="crash", episodes=0, win_rate=0.0, wins=0, losses=0)
    assert "measured nothing" in L.k2_control_problem(rows)
    gone = [r for r in rows if not (r["method"] == "random" and r["scenario"] == "2s3z")]
    assert "missing" in L.k2_control_problem(gone)
    other = _full_rows()
    for r in other:
        if r["method"] == "random" and r["scenario"] == "3m":
            r.update(crash_nan_flag="crash", episodes=0, win_rate=0.0, wins=0, losses=0)
    assert L.k2_control_problem(other) is None  # only the K2 scenario blocks the batch


def test_full_stops_before_training_when_the_2s3z_control_failed(tmp_path, monkeypatch, capsys):
    import b0_smax_ippo_vs_mappo as H

    commit = "c" * 40
    calls = []

    def fake_run(**kw):
        calls.append(kw)
        control = kw.get("random_control", False)
        failed = control and kw["scenario"] == "2s3z"
        return _row(method="random" if control else kw["method"], scenario=kw["scenario"],
                    training_seed=kw["seed"], evaluation_key=kw["eval_key"],
                    win_rate=0.0 if failed else 0.5, episodes=0 if failed else 1024,
                    wins=0 if failed else 512, losses=0 if failed else 512, draws=0, timeouts=0,
                    crash_nan_flag="crash" if failed else "ok", commit=commit,
                    restarts=2 if failed else 0)

    (tmp_path / "pilot.txt").write_text("x", encoding="utf-8")
    monkeypatch.setattr(L, "freeze_problems", lambda *a, **k: [])
    monkeypatch.setattr(L, "frozen_value", lambda text, i: commit)
    monkeypatch.setattr(L, "env_problem", lambda *a, **k: None)
    monkeypatch.setattr(L, "pilot_commit", lambda text: commit)
    monkeypatch.setattr(H, "live_env_hash", lambda: "e" * 64)
    monkeypatch.setattr(H, "code_problems", lambda *a, **k: [])
    monkeypatch.setattr(H, "gpu_gate", lambda args: None)
    monkeypatch.setattr(H, "set_gpu_env", lambda args: None)
    monkeypatch.setattr(H, "write_c4", lambda row: None)
    monkeypatch.setattr(H, "run_with_restarts", fake_run)
    monkeypatch.setattr(H, "PILOT_FILE", tmp_path / "pilot.txt")
    monkeypatch.setattr(H, "RESULTS_CSV", tmp_path / "results.csv")
    assert H.full(None) == 3
    out = capsys.readouterr().out
    assert "2s3z" in out and "no training run is started" in out
    assert len(calls) == len(L.SCENARIOS)  # the 14 controls ran; none of the 280 training runs
    assert len(H.read_rows()) == len(L.SCENARIOS)
    assert H.full(None) == 3  # a resume stops at the same place and plays nothing more
    assert len(calls) == len(L.SCENARIOS) and len(H.read_rows()) == len(L.SCENARIOS)


# ---------- pilot exit status (mocked training; no jax, no GPU) ----------


def _mock_pilot(monkeypatch, tmp_path, c3_crashes):
    import types

    import b0_smax_ippo_vs_mappo as H

    commit = "c" * 40
    calls = []

    def fake_run(**kw):
        calls.append(kw)
        crashed = c3_crashes and len(calls) == len(L.pilot_plan())
        return {
            "method": kw["method"], "scenario": kw["scenario"], "training_seed": kw["seed"],
            "evaluation_key": kw["eval_key"], "win_rate": 0.0 if crashed else 0.5,
            "train_win_rate_last": "" if crashed else 0.5, "wins": 0 if crashed else 512,
            "losses": 0 if crashed else 512, "draws": 0, "timeouts": 0,
            "mean_episode_length": 0.0 if crashed else 40.0,
            "crash_nan_flag": "crash" if crashed else "ok", "wallclock_s": 1.0, "_eval_s": 0.5,
            "backend": "gpu", "device_name": "x", "driver": "1", "mem_fraction": "0.5",
            "commit": commit, "_params": None if crashed else [np.zeros(2)],
        }

    monkeypatch.setitem(sys.modules, "jax", types.SimpleNamespace(
        tree=types.SimpleNamespace(leaves=lambda params: params)))
    monkeypatch.setattr(H, "gpu_gate", lambda args: None)
    monkeypatch.setattr(H, "code_problems", lambda *a, **k: [])
    monkeypatch.setattr(H, "set_gpu_env", lambda args: None)
    monkeypatch.setattr(H, "git_commit", lambda: commit)
    monkeypatch.setattr(H, "versions", lambda: {"jax_version": "x"})
    monkeypatch.setattr(H, "run_with_restarts", fake_run)
    monkeypatch.setattr(H, "EVIDENCE", tmp_path)
    monkeypatch.setattr(H, "PILOT_FILE", tmp_path / "b0_pilot.txt")
    return H


def test_pilot_exit_status_matches_the_freeze_gate(tmp_path, monkeypatch, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False)
    assert H.pilot(None) == 0
    text = (tmp_path / "b0_pilot.txt").read_text(encoding="utf-8")
    assert L.pilot_problems(text) == [] and "repeats=exactly" in text


def test_pilot_fails_when_c3_could_not_compare(tmp_path, monkeypatch, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=True)
    assert H.pilot(None) == 1  # four good P0 runs do not make a passed pilot
    out = capsys.readouterr().out
    assert "PILOT FAILED" in out and "repeats='not_compared'" in out
    text = (tmp_path / "b0_pilot.txt").read_text(encoding="utf-8")
    assert "repeats=not_compared" in text and L.pilot_problems(text)
