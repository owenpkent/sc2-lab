"""Unit tests for experiments/b/b0_logic.py (pure logic; no jax, no GPU)."""
import shutil
import sys
import types
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments" / "b"))

import b0_logic as L  # noqa: E402

VENDOR = ROOT / L.VENDOR_REL
ARGS = types.SimpleNamespace(mem_fraction=0.5)  # the pilot evidence below probes at 0.5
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
        "config_sha256": "x", "commit": "c" * 40, "head_commit": "d" * 40,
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
        r.update(crash_nan_flag="nan", win_rate=0.0, wins=0, losses=0, episodes=0)  # 20 of 280
    assert L.summarise(rows)["K1_triggered"]
    rows = _full_rows()
    for scen in L.SCENARIOS:
        _set_wr(rows, "random", scen, 1.0)
    assert L.summarise(rows)["K2_triggered"]


def _set_wr(rows, method, scenario, wr):
    for r in rows:
        if r["method"] == method and r["scenario"] == scenario:
            wins = round(wr * 1024)
            r.update(win_rate=wins / 1024, wins=wins, losses=1024 - wins, draws=0, timeouts=0)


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
            r.update(crash_nan_flag="crash", episodes=0, win_rate=0.0, wins=0, losses=0)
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
    assert _fp(_frozen(), vendor, pilot) == []
    assert any("Registration sha256" in m for m in
               _fp(_frozen(sign=False), vendor, pilot))
    assert any("edited after the freeze" in m for m in
               _fp(_frozen().replace("123.4", "99.9"), vendor, pilot))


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


HOOK_OK = f"hook validation, backend cpu, commit {HEX}\nline\noverall: PASS\n"


def _fp(text, vendor, pilot, hook=HOOK_OK, same=lambda c: True, **kw):
    """freeze_problems with a hook-validation file written next to the pilot file."""
    if "require_pilot" in kw or "require_frozen" in kw:
        return L.freeze_problems(text, vendor, pilot, **kw)
    hf = Path(pilot).parent / L.HOOK_VALIDATION_NAME if pilot is not None else None
    if hook is not None and hf is not None:
        hf.write_text(hook, encoding="utf-8")
    return L.freeze_problems(text, vendor, pilot, hook_file=hf, same_code=same, **kw)


def _pilot_text(flag="ok", commit=HEX, n_p0=4, c3=True, repeats="exactly", m0=True,
                estimate="123.4", edit=None):
    """Evidence lines written with the harness's own writer (`pilot_line`) and the plan's own
    role strings, so the writer and the parser cannot drift apart unnoticed. `edit(role, i, f)`
    may change the fields of the i-th line of a role before it is written."""
    out, n = [], {"P0": 0, "C3": 0, "M0": 0}
    for r in L.pilot_plan() + L.m0_plan():
        role = r["role"]
        if (role == "C3" and not c3) or (role == "M0" and not m0) \
                or (role == "P0" and n["P0"] >= n_p0):
            continue
        f = {"method": r["method"], "scenario": r["scenario"], "seed": r["training_seed"],
             "key": r["evaluation_key"], "flag": flag, "backend": "gpu", "driver": "1",
             "mem_fraction": "0.5", "commit": commit}
        if role != "M0":
            f["win_rate"] = "0.5000"
        if role == "C3" and repeats:
            f["repeats"] = repeats
        if edit:
            edit(role, n[role], f)
        n[role] += 1
        out.append(L.pilot_line(role, **f))
    if estimate is not None:
        out.append(f"ESTIMATE per_run_s={estimate} total_h=1.0")
    return "\n".join(out) + "\n"


def test_pilot_roundtrip_writer_to_parser():
    text = _pilot_text()
    assert L.pilot_problems(text) == []
    assert [d["role"] for d in L.parse_pilot(text)] == [
        r["role"] for r in L.pilot_plan() + L.m0_plan()]
    assert L.pilot_plan()[-1]["role"] == "C3" and len(L.pilot_plan()) == 5  # unchanged by M0


def test_freeze_gate(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    ok = _frozen()
    assert _fp(ok, vendor, pilot) == ["pilot evidence (P0 and C3) does not exist"]
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert _fp(ok, vendor, pilot) == []
    draft = "# B0: smax_ippo_vs_mappo. PRE-REGISTRATION (DRAFT, NOT FROZEN)\n- x: TBD-AT-FREEZE\n"
    msgs = _fp(draft, vendor, pilot)
    assert any("not frozen" in m for m in msgs) and any("TBD-AT-FREEZE" in m for m in msgs)
    assert any("TBD-AT-FREEZE" in m for m in _fp(ok + "TBD-AT-FREEZE", vendor, pilot))
    relaxed = L.freeze_problems(draft, vendor, None, require_frozen=False, require_pilot=False)
    assert len(relaxed) == 1 and "TBD-AT-FREEZE" in relaxed[0]


@pytest.mark.parametrize("kw", [{"c": "x"}, {"c": "A" * 40}, {"h": "x"}, {"d": "yes"},
                                {"w": "soon"}, {"d": "2026-99-99"}, {"d": "2026-02-30"},
                                {"w": "0"}, {"w": "0.0"}, {"w": "200"}, {"w": "124.5"}])
def test_frozen_junk_is_rejected(tmp_path, vendor, kw):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert _fp(_frozen(**kw), vendor, pilot)


def test_frozen_missing_field_is_rejected(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    text = GOOD_TITLE + "\n- Commit at freeze: " + HEX + "\n"
    assert any("missing" in m for m in _fp(text, vendor, pilot))


@pytest.mark.parametrize("kw", [{"flag": "crash"}, {"flag": "hook_mismatch"}, {"n_p0": 3},
                                {"c3": False}, {"commit": "x"},
                                {"repeats": "not_compared"}, {"repeats": None},
                                {"repeats": "maybe"}])
def test_pilot_evidence_must_be_complete_and_ok(tmp_path, vendor, kw):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(**kw), encoding="utf-8")
    assert _fp(_frozen(), vendor, pilot)
    pilot.write_text("some other file\n", encoding="utf-8")
    assert _fp(_frozen(), vendor, pilot)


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

    (tmp_path / "pilot.txt").write_text(_pilot_text(), encoding="utf-8")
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
    monkeypatch.setattr(H, "RESTART_LOG", tmp_path / "restart.txt")
    assert H.full(ARGS) == 3
    out = capsys.readouterr().out
    assert "2s3z" in out and "no training run is started" in out
    assert len(calls) == len(L.SCENARIOS)  # the 14 controls ran; none of the 280 training runs
    assert len(H.read_rows()) == len(L.SCENARIOS)
    assert H.full(ARGS) == 3  # a resume stops at the same place and plays nothing more
    assert len(calls) == len(L.SCENARIOS) and len(H.read_rows()) == len(L.SCENARIOS)


# ---------- pilot exit status (mocked training; no jax, no GPU) ----------


def _mock_pilot(monkeypatch, tmp_path, c3_crashes, m0_abort=None, hook=HOOK_OK, rows=None):
    import b0_smax_ippo_vs_mappo as H

    commit = HEX
    calls = []

    def fake_run(**kw):
        calls.append(kw)
        if m0_abort and kw.get("budget_updates"):
            raise H.EnvironmentAbort(m0_abort)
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
    if hook is not None:
        (tmp_path / L.HOOK_VALIDATION_NAME).write_text(hook, encoding="utf-8")
    H.calls = calls
    return H


def test_pilot_exit_status_matches_the_freeze_gate(tmp_path, monkeypatch, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False)
    assert H.pilot(None) == 0
    text = (tmp_path / "b0_pilot.txt").read_text(encoding="utf-8")
    assert L.pilot_problems(text) == [] and "repeats=exactly" in text
    assert text.count("\nM0 ") == 4 and "win_rate" not in " ".join(
        ln for ln in text.splitlines() if ln.startswith("M0 "))
    m0 = [c for c in H.calls if c.get("budget_updates")]
    assert [(c["method"], c["scenario"]) for c in m0] == [
        (m, sc) for m in L.METHODS for sc in L.M0_SCENARIOS]
    # Two updates, but the registered evaluation: the probe must cover that phase's memory too.
    assert all(c["budget_updates"] == 2 and c["episodes"] == L.EVAL_EPISODES for c in m0)
    assert all(c["eval_key"] not in L.key_ranges()["eval_keys"] | L.key_ranges()["c1_keys"]
               for c in m0)
    assert len(H.calls) == 9  # P0 x4, C3, M0 x4: the probe runs after P0 and C3


def test_pilot_fails_when_c3_could_not_compare(tmp_path, monkeypatch, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=True)
    assert H.pilot(None) == 1  # four good P0 runs do not make a passed pilot
    out = capsys.readouterr().out
    assert "PILOT FAILED" in out and "repeats='not_compared'" in out
    text = (tmp_path / "b0_pilot.txt").read_text(encoding="utf-8")
    assert "repeats=not_compared" in text and L.pilot_problems(text)


# ---------- R2: hook validation is a gate ----------


def test_hook_validation_problems():
    good = f"hook validation, backend cpu, commit {HEX}\nmappo: x -> PASS\noverall: PASS\n"
    assert L.hook_validation_problems(good, lambda c: True) == []
    seen = []
    L.hook_validation_problems(good, lambda c: seen.append(c) or True)
    assert seen == [HEX]
    assert L.hook_validation_problems(good, lambda c: False)  # code changed since that commit
    for text in (good.replace(HEX, "a" * 39), good.replace("overall: PASS", "overall: FAIL"),
                 good + "overall: PASS\n", good.replace("overall: PASS\n", ""),
                 "first line\n" + good, "", good + "overall: FAIL\n",
                 good.replace(f"commit {HEX}", f"commit {HEX} extra")):
        assert L.hook_validation_problems(text, lambda c: True), text


def test_freeze_gate_needs_a_passing_hook_validation_at_the_same_code(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert _fp(_frozen(), vendor, pilot) == []
    hook = tmp_path / L.HOOK_VALIDATION_NAME
    assert any("code changed" in m for m in _fp(_frozen(), vendor, pilot, same=lambda c: False))
    assert _fp(_frozen(), vendor, pilot, hook=HOOK_OK.replace("PASS", "FAIL"))
    # no way to check the code state: fail closed
    assert L.freeze_problems(_frozen(), vendor, pilot, hook_file=hook)
    hook.unlink()
    assert any("hook validation" in m for m in L.freeze_problems(
        _frozen(), vendor, pilot, hook_file=hook, same_code=lambda c: True))
    assert any("hook validation" in m for m in L.freeze_problems(
        _frozen(), vendor, pilot, hook_file=None, same_code=lambda c: True))


def test_pilot_refuses_without_a_passing_hook_validation(tmp_path, monkeypatch, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False, hook=None)
    assert H.pilot(None) == 2 and H.calls == []
    assert "hook validation" in capsys.readouterr().out
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False, hook=HOOK_OK.replace("PASS", "FAIL"))
    assert H.pilot(None) == 2 and H.calls == []
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False)
    monkeypatch.setattr(H, "code_problems",
                        lambda commit, check_dirty=True: [] if check_dirty else ["changed"])
    assert H.pilot(None) == 2 and H.calls == []  # code changed since the validated commit
    assert "code changed" in capsys.readouterr().out


# ---------- R1: evidence writers name their commit ----------


def test_quick_and_cpu_smoke_print_their_commit_first(monkeypatch, capsys):
    import b0_smax_ippo_vs_mappo as H

    commit = "d" * 40
    monkeypatch.setattr(H, "git_commit", lambda: commit)
    dirty = []
    monkeypatch.setattr(H, "tree_dirty", lambda: bool(dirty))

    def stop(*a, **k):
        raise KeyboardInterrupt("stop after the first line")

    monkeypatch.setattr(L, "check_key_separation", stop)
    with pytest.raises(KeyboardInterrupt):
        H.quick()
    assert capsys.readouterr().out.splitlines()[0] == f"quick, commit {commit}"

    monkeypatch.setenv("JAX_PLATFORMS", "cpu")
    monkeypatch.setitem(sys.modules, "jax", types.SimpleNamespace(
        default_backend=lambda: "cpu", devices=lambda: ["cpu0"]))
    monkeypatch.setattr(H, "run_one", stop)
    with pytest.raises(KeyboardInterrupt):
        H.cpu_smoke(types.SimpleNamespace(smoke_key=1, smoke_episodes=1))
    assert capsys.readouterr().out.splitlines()[0] == f"cpu smoke, backend cpu, commit {commit}"

    # A dirty tree is named on the first line; neither mode is a gate, so both still run.
    dirty.append(1)
    label = f"{commit} (DIRTY: uncommitted changes under experiments/b)"
    with pytest.raises(KeyboardInterrupt):
        H.quick()
    assert capsys.readouterr().out.splitlines()[0] == f"quick, commit {label}"
    with pytest.raises(KeyboardInterrupt):
        H.cpu_smoke(types.SimpleNamespace(smoke_key=1, smoke_episodes=1))
    assert capsys.readouterr().out.splitlines()[0] == f"cpu smoke, backend cpu, commit {label}"


# ---------- R3: NaN and inconsistent-hook runs restart ----------


def test_hook_problem_rejects_non_finite_rates():
    for bad in (float("nan"), float("inf"), float("-inf")):
        assert L.hook_problem(0.5, bad) and L.hook_problem(bad, 0.5)
    assert L.hook_problem(0.5, 0.5) is None


def _restart_env(monkeypatch, tmp_path, outcomes):
    import b0_smax_ippo_vs_mappo as H

    monkeypatch.setattr(H, "EVIDENCE", tmp_path)
    monkeypatch.setattr(H, "RESTART_LOG", tmp_path / "restart.txt")
    monkeypatch.setattr(H, "backend_info", lambda require_gpu: {"backend": "gpu"})
    monkeypatch.setattr(H, "versions", lambda: {})
    monkeypatch.setattr(H, "git_commit", lambda: HEX)
    calls = []

    def fake_run_one(**kw):
        calls.append(kw)
        o = outcomes[len(calls) - 1]
        if isinstance(o, Exception):
            raise o
        return {"crash_nan_flag": o, "attempt_marker": len(calls)}

    monkeypatch.setattr(H, "run_one", fake_run_one)
    return H, calls


KW = dict(method="ippo", scenario="3m", seed=3, eval_key=10003, episodes=1024)


def test_nan_that_clears_on_the_second_attempt_is_an_ok_row(monkeypatch, tmp_path):
    H, calls = _restart_env(monkeypatch, tmp_path, ["nan", "ok"])
    row = H.run_with_restarts(**KW)
    assert row["crash_nan_flag"] == "ok" and row["restarts"] == 1 and len(calls) == 2
    assert all(c["seed"] == 3 for c in calls)  # same seed
    assert "flag nan" in (tmp_path / "restart.txt").read_text(encoding="utf-8")


def test_nan_after_every_attempt_is_kept_as_nan_with_max_restarts(monkeypatch, tmp_path):
    H, calls = _restart_env(monkeypatch, tmp_path, ["nan", "nan", "nan"])
    row = H.run_with_restarts(**KW)
    assert row["crash_nan_flag"] == "nan" and row["restarts"] == L.MAX_RESTARTS == 2
    assert len(calls) == 3
    H, calls = _restart_env(monkeypatch, tmp_path, ["crash", "ok"])  # inconsistent hook count
    assert H.run_with_restarts(**KW)["restarts"] == 1
    H, calls = _restart_env(monkeypatch, tmp_path, ["crash", "crash", "crash"])
    row = H.run_with_restarts(**KW)
    assert row["crash_nan_flag"] == "crash" and row["restarts"] == 2 and len(calls) == 3
    assert row["attempt_marker"] == 3  # the last attempt's row is the one kept
    # An exception on a restart attempt aborts like any other: no crash row is made up for it.
    H, calls = _restart_env(monkeypatch, tmp_path, ["nan", "nan", RuntimeError("boom")])
    with pytest.raises(H.EnvironmentAbort):
        H.run_with_restarts(**KW)
    assert len(calls) == 3


def _fake_run_one_env(monkeypatch, tmp_path, params, evals):
    """The real run_one and run_with_restarts with jax, the trainer and the hook faked: `params`
    are the final parameters every attempt trains, `evals` the hook result of each attempt."""
    import b0_smax_ippo_vs_mappo as H

    monkeypatch.setattr(H, "EVIDENCE", tmp_path)
    monkeypatch.setattr(H, "RESTART_LOG", tmp_path / "restart.txt")
    monkeypatch.setattr(H, "git_commit", lambda: HEX)
    monkeypatch.setattr(H, "backend_info", lambda require_gpu: {
        "backend": "gpu", "device_name": "x", "driver": "1", "mem_fraction": "0.5"})
    monkeypatch.setitem(sys.modules, "jax", types.SimpleNamespace(
        jit=lambda f: f, random=types.SimpleNamespace(PRNGKey=lambda k: k),
        block_until_ready=lambda x: x, tree=types.SimpleNamespace(leaves=lambda t: t), numpy=np))
    monkeypatch.setitem(sys.modules, "jax.numpy", np)
    smax = types.ModuleType("jaxmarl.environments.smax")
    smax.map_name_to_scenario = lambda name: name
    for name, mod in (("jaxmarl", types.ModuleType("jaxmarl")),
                      ("jaxmarl.environments", types.ModuleType("jaxmarl.environments")),
                      ("jaxmarl.environments.smax", smax)):
        monkeypatch.setitem(sys.modules, name, mod)
    trained = []

    def make_train(cfg):
        def train(key):
            trained.append(key)
            return {"final_params": params}
        return train

    stub = types.SimpleNamespace(win_rates=[])
    monkeypatch.setattr(H, "load_trainer", lambda method: (
        types.SimpleNamespace(make_train=make_train), {}, stub))
    evaluated = []

    def fake_eval(mod, cfg, p, episodes, eval_key, random_control=False, policy_fn=None):
        evaluated.append(eval_key)
        return dict(evals[len(evaluated) - 1])

    monkeypatch.setattr(H, "evaluate_episodes", fake_eval)
    return H, trained, evaluated


GOOD_EVAL = {"win_rate": 0.5, "episodes": 1024, "wins": 512, "losses": 512, "draws": 0,
             "timeouts": 0, "mean_episode_length": 40.0, "episode_arrays": None,
             "consistent": True}


@pytest.mark.parametrize("why,params,bad_eval,flag", [
    ("NaN final parameters", [np.array([1.0, float("nan")])], None, "nan"),
    ("positive infinity in one parameter leaf", [np.zeros(2), np.array([float("inf")])], None,
     "nan"),
    ("negative infinity in the final parameters", [np.array([float("-inf"), 0.0])], None, "nan"),
    ("inconsistent hook count", [np.zeros(2)], dict(GOOD_EVAL, consistent=False), "crash"),
    ("hook played too few episodes", [np.zeros(2)], dict(GOOD_EVAL, episodes=1000), "crash"),
    ("NaN evaluation win rate", [np.zeros(2)], dict(GOOD_EVAL, win_rate=float("nan")), "crash"),
])
def test_a_completed_run_with_a_bad_outcome_restarts_twice_then_scores_zero(
        why, params, bad_eval, flag, monkeypatch, tmp_path):
    H, trained, evaluated = _fake_run_one_env(monkeypatch, tmp_path, params, [bad_eval] * 3)
    row = H.run_with_restarts(**KW, commit=HEX)
    assert len(trained) == 3 and trained == [3, 3, 3], why  # restarted twice, same seed
    assert len(evaluated) == (0 if bad_eval is None else 3)
    assert row["crash_nan_flag"] == flag and row["restarts"] == L.MAX_RESTARTS == 2
    assert row["win_rate"] == 0.0 and row["wins"] == 0 and row["episodes"] == 0
    assert L.validate_row({k: row[k] for k in L.RESULT_COLUMNS}) == []
    log = (tmp_path / "restart.txt").read_text(encoding="utf-8")
    assert log.count(f"ippo 3m seed 3 flag {flag}") == 3 and "ABORT" not in log
    assert L.abort_counts(log, HEX) == {}  # a crash is never counted as an abort


def test_a_bad_outcome_that_clears_on_a_restart_is_an_ok_row(monkeypatch, tmp_path):
    H, trained, evaluated = _fake_run_one_env(
        monkeypatch, tmp_path, [np.zeros(2)],
        [dict(GOOD_EVAL, win_rate=float("nan")), dict(GOOD_EVAL)])
    row = H.run_with_restarts(**KW, commit=HEX)
    assert row["crash_nan_flag"] == "ok" and row["restarts"] == 1 and row["win_rate"] == 0.5
    assert L.validate_row({k: row[k] for k in L.RESULT_COLUMNS}) == []


# ---------- R7: resource errors abort ----------


@pytest.mark.parametrize("text", [
    "RESOURCE_EXHAUSTED: Out of memory while trying to allocate", "out of memory",
    "Out Of Memory", "XLA OOM", "oom: x", "device lost", "CUDA_ERROR_ILLEGAL_ADDRESS",
    "a cuda error occurred", "Failed to allocate 4GB"])
def test_is_resource_error_matches(text):
    assert L.is_resource_error(text)


@pytest.mark.parametrize("text", ["shapes do not match", "room for improvement", "zoom",
                                  "NaN encountered", ""])
def test_is_resource_error_does_not_match_other_errors(text):
    assert not L.is_resource_error(text)


UNLISTED = ["INTERNAL: cuBLAS error", "DNN library initialization failed",
            "Failed to execute XLA Runtime executable", "the GPU has fallen off the bus",
            "shape mismatch"]


@pytest.mark.parametrize("exc,kind", [
    (RuntimeError("RESOURCE_EXHAUSTED: out of memory"), "resource_error"),
    (MemoryError("cannot allocate"), "resource_error"),
    *[(RuntimeError(text), "abort") for text in UNLISTED],
    (ArithmeticError("overflow in the update"), "abort"),
    (ValueError("bad shape"), "abort"),
    (KeyError("NUM_ENVS"), "abort"),
    (ModuleNotFoundError("No module named 'wandb'"), "missing_dependency"),
])
def test_any_exception_from_a_run_aborts_and_writes_no_row(exc, kind, monkeypatch, tmp_path):
    if kind == "abort":
        assert not L.is_resource_error(f"{type(exc).__name__}: {exc}")  # not on the list
    H, calls = _restart_env(monkeypatch, tmp_path, [exc, "ok", "ok"])
    with pytest.raises(H.EnvironmentAbort) as info:
        H.run_with_restarts(**KW, commit=HEX)
    assert len(calls) == 1  # never restarted, so nothing was returned and no row exists
    assert info.value.__cause__ is exc and info.value.kind == kind
    assert info.value.run == ("ippo", "3m", "3", "10003")
    msg = str(info.value)  # names the run, the exception type and its text
    assert "run ippo 3m seed 3 (evaluation key 10003)" in msg
    assert f"{type(exc).__name__}: {exc}" in msg
    log = (tmp_path / "restart.txt").read_text(encoding="utf-8")
    line = [ln for ln in log.splitlines() if ln.startswith("ABORT ")]
    assert line == [L.abort_line(HEX, "ippo", "3m", 3, 10003, kind,
                                 f"{type(exc).__name__}: {exc}")]
    assert line[0].startswith(f"ABORT freeze={HEX} method=ippo scenario=3m seed=3 key=10003 ")
    assert "Traceback" in log and L.abort_counts(log, HEX) == {("ippo", "3m", "3", "10003"): 1}
    assert L.abort_counts(log, "b" * 40) == {}  # counted under its own freeze only
    assert L.abort_log_problems(log) == []


def test_an_abort_line_without_a_freeze_commit_fails_closed(monkeypatch, tmp_path):
    H, calls = _restart_env(monkeypatch, tmp_path, [RuntimeError("boom")])
    with pytest.raises(H.EnvironmentAbort):
        H.run_with_restarts(**KW)  # no commit was given: the line cannot name a freeze
    log = (tmp_path / "restart.txt").read_text(encoding="utf-8")
    assert "\nABORT freeze=None method=ippo scenario=3m seed=3 key=10003 " in log
    assert L.abort_counts(log, HEX) == {}
    bad = L.abort_limit_problems(log, HEX)
    assert len(bad) == 1 and "restart log line 2 is an ABORT line that cannot be read" in bad[0]
    assert "freeze commit" in bad[0] and "ABORT freeze=None method=ippo scenario=3m" in bad[0]


def test_a_precondition_abort_is_logged_names_the_run_and_is_not_counted(monkeypatch, tmp_path):
    import b0_smax_ippo_vs_mappo as H

    # The text looks like a resource error on purpose: the type decides, never the message.
    inner = H.EnvironmentAbort("jax backend is 'cpu', not 'gpu' (CUDA error: out of memory)")
    H, calls = _restart_env(monkeypatch, tmp_path, [inner, "ok"])
    with pytest.raises(H.EnvironmentAbort) as info:
        H.run_with_restarts(method="ippo", scenario="2s3z", seed=-1, eval_key=20001,
                            episodes=1024, random_control=True)
    assert len(calls) == 1  # not restarted, so no row
    assert info.value is inner and inner.kind == "precondition"  # re-raised as it is
    assert inner.run == ("random", "2s3z", "-1", "20001")
    assert "run random 2s3z seed -1 (evaluation key 20001) was not executed" in str(inner)
    assert "jax backend is 'cpu', not 'gpu'" in str(inner)
    log = (tmp_path / "restart.txt").read_text(encoding="utf-8")
    lines = [ln for ln in log.splitlines() if ln.startswith("PRECONDITION ")]
    assert lines == [L.precondition_line("random", "2s3z", -1, 20001,
                                         "jax backend is 'cpu', not 'gpu' (CUDA error: out of "
                                         "memory)")]
    assert not any(ln.startswith("ABORT ") for ln in log.splitlines())
    assert L.abort_counts(log, HEX) == {} and L.abort_limit_problems(log * 5, HEX) == []


@pytest.mark.parametrize("why", ["scenario not registered", "backend is not the GPU",
                                 "scenario missing from jaxmarl"])
def test_run_one_precondition_checks_are_not_counted_and_train_nothing(
        why, monkeypatch, tmp_path):
    H, trained, evaluated = _fake_run_one_env(monkeypatch, tmp_path, [np.zeros(2)],
                                              [dict(GOOD_EVAL)])
    kw = dict(KW)
    if why == "scenario not registered":
        kw["scenario"] = "nope"
    elif why == "backend is not the GPU":
        def cpu(require_gpu):
            raise H.EnvironmentAbort("jax backend is 'cpu', not 'gpu'; refusing to run")
        monkeypatch.setattr(H, "backend_info", cpu)
    else:
        def missing(name):
            raise KeyError(name)
        monkeypatch.setattr(sys.modules["jaxmarl.environments.smax"], "map_name_to_scenario",
                            missing)
    with pytest.raises(H.EnvironmentAbort) as info:
        H.run_with_restarts(**kw, commit=HEX)
    assert trained == [] and evaluated == [], why  # nothing ran
    assert info.value.kind == "precondition"
    assert f"run ippo {kw['scenario']} seed 3 (evaluation key 10003) was not executed" in str(
        info.value)
    log = (tmp_path / "restart.txt").read_text(encoding="utf-8")
    assert log.count("\nPRECONDITION method=ippo ") == 1 and L.abort_counts(log, HEX) == {}


def test_an_operator_stop_is_not_an_abort(monkeypatch, tmp_path):
    H, calls = _restart_env(monkeypatch, tmp_path, ["ok"])

    def stop(**kw):
        raise KeyboardInterrupt

    monkeypatch.setattr(H, "run_one", stop)
    with pytest.raises(KeyboardInterrupt):
        H.run_with_restarts(**KW)
    assert not (tmp_path / "restart.txt").exists()  # no ABORT line, so it is never counted


def test_abort_kind_is_a_label_only():
    assert L.abort_kind(MemoryError("x")) == "resource_error"
    assert L.abort_kind(RuntimeError("the GPU has fallen off the bus")) == "abort"
    carried = RuntimeError("run ippo 3m seed 3 raised ModuleNotFoundError: No module named 'x'")
    carried.kind = "missing_dependency"
    assert L.abort_kind(carried) == "missing_dependency"


def _abort_log(*idents, noise=True, freeze=HEX):
    out = []
    for method, scenario, seed, key in idents:
        if noise:
            out.append(f"2026-12-04 10:00:00 attempt 0 {method} {scenario} seed {seed} aborted")
        out.append(L.abort_line(freeze, method, scenario, seed, key, "abort",
                                "RuntimeError: a\n  b"))
        if noise:
            out += ["Traceback (most recent call last):", '  File "x.py", line 1, in f',
                    "RuntimeError: a", "  b"]
    return "\n".join(out) + "\n"


def test_abort_line_round_trip_and_counts():
    line = L.abort_line(HEX, "mappo", "27m_vs_30m", 4, 10214, "resource_error", "X: a\n  b\tc")
    assert line == (f"ABORT freeze={HEX} method=mappo scenario=27m_vs_30m seed=4 key=10214 "
                    "kind=resource_error error=X: a b c")
    run = ("mappo", "27m_vs_30m", 4, 10214)
    log = _abort_log(run, ("ippo", "3m", 0, 10000), run)
    assert L.abort_counts(log, HEX) == {("mappo", "27m_vs_30m", "4", "10214"): 2,
                                        ("ippo", "3m", "0", "10000"): 1}
    assert L.abort_counts("", HEX) == {}
    assert L.abort_counts("x ABORT method=a scenario=b\n", HEX) == {}
    # a failed precondition check is logged under its own prefix and never counted
    pre = L.precondition_line("mappo", "27m_vs_30m", 4, 10214, "backend is 'cpu'\n not 'gpu'")
    assert pre.startswith("PRECONDITION method=mappo scenario=27m_vs_30m seed=4 key=10214 ")
    assert "\n" not in pre and L.abort_counts((pre + "\n") * 5, HEX) == {}
    # two aborts, five preconditions
    assert L.abort_limit_problems(log + (pre + "\n") * 5, HEX) == []
    # a restart line for a crash is not an abort
    assert L.abort_counts("2026-12-04 10:00:00 attempt 0 ippo 3m seed 3 flag nan\n", HEX) == {}


def test_abort_counts_are_scoped_to_the_freeze_commit():
    a, b = "a" * 40, "b" * 40
    run = ("random", "3m", -1, 20000)  # the first C1 control: the same identity in every freeze
    log = _abort_log(run, run, run, freeze=a) + _abort_log(run, freeze=b)
    assert L.abort_counts(log, a) == {("random", "3m", "-1", "20000"): 3}
    assert L.abort_counts(log, b) == {("random", "3m", "-1", "20000"): 1}
    assert L.abort_counts(log, "d" * 40) == {}
    bad = L.abort_limit_problems(log, a)
    assert len(bad) == 1 and "3 separate starts of freeze aaaaaaa" in bad[0]
    assert L.abort_limit_problems(log, b) == []  # freeze A's aborts do not block freeze B
    assert L.abort_limit_problems(log, "d" * 40) == []


@pytest.mark.parametrize("line", [
    "ABORT method=ippo scenario=3m seed=0 key=10000 kind=abort error=RuntimeError: x",  # none
    "ABORT freeze=None method=ippo scenario=3m seed=0 key=10000 kind=abort error=X: x",
    "ABORT freeze=abc1234 method=ippo scenario=3m seed=0 key=10000 kind=abort error=X: x",
    "ABORT freeze=" + "A" * 40 + " method=ippo scenario=3m seed=0 key=10000 kind=abort error=x",
    "ABORT freeze=" + "a" * 40 + " method=ippo scenario=3m seed=x key=10000 kind=abort error=x",
    "ABORT freeze=" + "a" * 40 + " method=ippo scenario=3m seed=0 kind=abort error=x",
    "ABORT something else",
])
def test_an_unreadable_abort_line_makes_full_refuse_and_is_named(line):
    good = _abort_log(("ippo", "3m", 0, 10000))
    log = good + "2026-12-04 10:00:00 attempt 0 ippo 3m seed 0 aborted\n" + line + "\n"
    n = len(log.splitlines())
    for freeze in (HEX, "b" * 40):  # whatever the current freeze is: it cannot be given to one
        bad = L.abort_limit_problems(log, freeze)
        assert len(bad) == 1, line
        assert f"restart log line {n} is an ABORT line that cannot be read" in bad[0]
        assert line[:100] in bad[0] and "freeze commit" in bad[0]
    assert L.abort_log_problems(good) == [] and L.abort_limit_problems(good, HEX) == []


def test_three_aborts_of_one_planned_run_refuse_and_name_it():
    run = ("mappo", "27m_vs_30m", 4, 10000 + 140 + 7 * 10 + 4)
    assert run[3] == [r["evaluation_key"] for r in L.run_plan() if (
        r["method"], r["scenario"], r["training_seed"]) == run[:3]][0]
    assert L.ABORT_LIMIT == 3
    assert L.abort_limit_problems("", HEX) == []
    # two starts: may start again
    assert L.abort_limit_problems(_abort_log(run, run), HEX) == []
    # two aborts each on two different runs is not three on one
    assert L.abort_limit_problems(_abort_log(run, run, ("ippo", "3m", 0, 10000),
                                             ("ippo", "3m", 0, 10000)), HEX) == []
    bad = L.abort_limit_problems(_abort_log(run, run, run), HEX)
    assert len(bad) == 1
    assert "run mappo 27m_vs_30m seed 4 (evaluation key 10214)" in bad[0]
    assert "aborted on 3 separate starts" in bad[0] and "dated amendment" in bad[0]
    assert "a run at that limit is not scored or skipped by the harness" in bad[0]
    control = ("random", "2s3z", -1, 20001)  # a C1 control is a planned run too
    assert "run random 2s3z seed -1" in L.abort_limit_problems(
        _abort_log(*[control] * 4), HEX)[0]
    # pilot and M0 runs are not planned runs: their keys never match, whatever the count
    pilot = [(r["method"], r["scenario"], r["training_seed"], r["evaluation_key"])
             for r in L.pilot_plan() + L.m0_plan()]
    assert L.abort_limit_problems(_abort_log(*(pilot * 3)), HEX) == []
    # the planned run's identity under a different key is not that run
    assert L.abort_limit_problems(
        _abort_log(*[("mappo", "27m_vs_30m", 4, 40001)] * 3), HEX) == []


def _mock_full(monkeypatch, tmp_path, commit, real_c4=False):
    import b0_smax_ippo_vs_mappo as H

    monkeypatch.setattr(L, "freeze_problems", lambda *a, **k: [])
    monkeypatch.setattr(L, "frozen_value", lambda text, i: commit)
    monkeypatch.setattr(L, "env_problem", lambda *a, **k: None)
    monkeypatch.setattr(L, "pilot_commit", lambda text: commit)
    monkeypatch.setattr(H, "live_env_hash", lambda: "e" * 64)
    monkeypatch.setattr(H, "code_problems", lambda *a, **k: [])
    monkeypatch.setattr(H, "gpu_gate", lambda args: None)
    monkeypatch.setattr(H, "set_gpu_env", lambda args: None)
    if not real_c4:
        monkeypatch.setattr(H, "write_c4", lambda row: None)
    (tmp_path / "pilot.txt").write_text(_pilot_text(), encoding="utf-8")
    monkeypatch.setattr(H, "PILOT_FILE", tmp_path / "pilot.txt")
    monkeypatch.setattr(H, "RESULTS_CSV", tmp_path / "results.csv")
    monkeypatch.setattr(H, "EVIDENCE", tmp_path / "ev")
    monkeypatch.setattr(H, "RESTART_LOG", tmp_path / "ev" / "restart.txt")
    monkeypatch.setattr(H, "C4_DIR", tmp_path / "ev" / "c4")
    return H


def _planned_row_lookup(commit):
    rows = {}
    for r in _full_rows():
        rows[(r["method"], r["scenario"], int(r["training_seed"]))] = dict(r, commit=commit)
    return rows


def test_resource_error_stops_full_with_no_row_for_that_run(monkeypatch, tmp_path, capsys):
    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)
    lookup = _planned_row_lookup(commit)
    calls = []

    def fake_run_one(**kw):
        calls.append(kw)
        if len(calls) == len(L.SCENARIOS) + 6:  # the sixth training run
            raise RuntimeError("RESOURCE_EXHAUSTED: Out of memory")
        control = kw.get("random_control", False)
        return dict(lookup[("random" if control else kw["method"], kw["scenario"],
                            -1 if control else kw["seed"])])

    monkeypatch.setattr(H, "run_one", fake_run_one)
    assert H.full(ARGS) == 4
    assert len(calls) == len(L.SCENARIOS) + 6  # not restarted
    assert len(H.read_rows()) == len(L.SCENARIOS) + 5  # no row for the failed run
    out = capsys.readouterr().out
    assert "no row was written" in out and "run ippo 3m seed 5 (evaluation key 10005)" in out
    assert "RuntimeError: RESOURCE_EXHAUSTED: Out of memory" in out
    log = (tmp_path / "ev" / "restart.txt").read_text(encoding="utf-8")
    assert (f"ABORT freeze={commit} method=ippo scenario=3m seed=5 key=10005 "
            "kind=resource_error") in log


def _full_with_one_failing_run(monkeypatch, tmp_path, fails, target=("ippo", "3m", 5)):
    """Mocked --full through the real run_with_restarts: run `target` raises while `fails` is
    non-empty (one exception is popped per attempt); every other run is ok. Rows carry the
    freeze commit the batch passes, so a test may switch freezes."""
    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)
    lookup = _planned_row_lookup(commit)
    calls = []

    def fake_run_one(**kw):
        control = kw.get("random_control", False)
        rid = ("random" if control else kw["method"], kw["scenario"],
               -1 if control else kw["seed"])
        calls.append(rid)
        if rid == target and fails:
            raise fails.pop(0)
        return dict(lookup[rid], commit=kw["commit"])

    monkeypatch.setattr(H, "run_one", fake_run_one)
    return H, calls


def test_an_unlisted_exception_stops_full_with_no_row_and_resume_repeats_the_run(
        monkeypatch, tmp_path, capsys):
    exc = RuntimeError("INTERNAL: cuSolver internal error")
    assert not L.is_resource_error(exc)
    H, calls = _full_with_one_failing_run(monkeypatch, tmp_path, [exc])
    target = ("ippo", "3m", 5)
    assert H.full(ARGS) == 4
    assert calls.count(target) == 1 and calls[-1] == target  # not restarted, nothing after it
    rows = H.read_rows()
    assert len(rows) == len(L.SCENARIOS) + 5  # the controls and seeds 0 to 4: no row for seed 5
    assert target not in {L.row_id(r) for r in rows}
    assert all(r["crash_nan_flag"] == "ok" for r in rows)  # and no zero row in its place
    out = capsys.readouterr().out
    assert "run ippo 3m seed 5 (evaluation key 10005)" in out and "no row was written" in out
    assert "RuntimeError: INTERNAL: cuSolver internal error" in out
    assert "aborted on 1 of 3 starts" in out and "dated amendment" in out
    log = (tmp_path / "ev" / "restart.txt").read_text(encoding="utf-8")
    assert ("ABORT freeze=" + "c" * 40 + " method=ippo scenario=3m seed=5 key=10005 "
            "kind=abort") in log
    # The resume skips the rows already written and repeats the aborted run, same seed.
    before = len(calls)
    assert H.full(ARGS) == 0
    assert calls[before] == target and calls.count(target) == 2
    assert len(calls) == before + (L.TOTAL_RUNS - 5)
    rows = H.read_rows()
    assert len(rows) == L.TOTAL_RUNS + len(L.SCENARIOS)
    mine = [r for r in rows if L.row_id(r) == target]
    assert len(mine) == 1 and mine[0]["crash_nan_flag"] == "ok" and mine[0]["restarts"] == "0"


def test_a_run_that_aborted_on_three_starts_blocks_every_further_start(
        monkeypatch, tmp_path, capsys):
    fails = [RuntimeError("INTERNAL: cuBLAS error"), ValueError("bad shape"),
             RuntimeError("RESOURCE_EXHAUSTED: Out of memory"), RuntimeError("never raised")]
    H, calls = _full_with_one_failing_run(monkeypatch, tmp_path, fails)
    target = ("ippo", "3m", 5)
    for n in (1, 2, 3):  # three separate starts, each aborting on the same run
        assert H.full(ARGS) == 4
        assert calls.count(target) == n
        assert f"aborted on {n} of 3 starts" in capsys.readouterr().out
    rows_before, calls_before = H.read_rows(), len(calls)
    assert len(rows_before) == len(L.SCENARIOS) + 5
    assert H.full(ARGS) == 2  # the fourth start refuses before any run
    out = capsys.readouterr().out
    assert "run ippo 3m seed 5 (evaluation key 10005) has aborted on 3 separate starts" in out
    assert "dated amendment to the registration before any further run" in out
    assert "a run at that limit is not scored or skipped by the harness" in out
    assert "of freeze ccccccc" in out and "Nothing played." in out
    assert len(calls) == calls_before and H.read_rows() == rows_before  # no run, no row
    assert len(fails) == 1  # the run was not tried a fourth time
    assert H.full(ARGS) == 2 and len(calls) == calls_before  # and it keeps refusing


def test_three_aborts_under_one_freeze_do_not_block_the_next_freeze(
        monkeypatch, tmp_path, capsys):
    """PR 16 review: the plan reuses method, scenario, seed and key, so aborts of the first C1
    control under freeze A must not stop freeze B before its first control runs."""
    freeze_a, freeze_b = "c" * 40, "b" * 40
    target = ("random", "3m", -1)  # the first C1 control: the first run of every batch
    fails = [RuntimeError("INTERNAL: cuBLAS error") for _ in range(4)]
    H, calls = _full_with_one_failing_run(monkeypatch, tmp_path, fails, target=target)
    log_file = tmp_path / "ev" / "restart.txt"

    def use(freeze):
        monkeypatch.setattr(L, "frozen_value", lambda text, i: freeze)
        monkeypatch.setattr(L, "pilot_commit", lambda text: freeze)

    for n in (1, 2, 3):
        assert H.full(ARGS) == 4
        assert f"aborted on {n} of 3 starts of this freeze" in capsys.readouterr().out
    assert calls == [target] * 3 and not (tmp_path / "results.csv").exists()
    assert H.full(ARGS) == 2  # a fourth start under freeze A stays blocked
    out = capsys.readouterr().out
    assert "run random 3m seed -1 (evaluation key 20000) has aborted on 3 separate starts" in out
    assert "of freeze ccccccc" in out and calls == [target] * 3
    # Freeze B, an empty results file, every other gate passing: the first start runs.
    use(freeze_b)
    assert H.full(ARGS) == 4  # it ran the control, which aborted once more
    out = capsys.readouterr().out
    assert "aborted on 1 of 3 starts of this freeze" in out  # freeze B's own count, not 4
    assert calls == [target] * 4 and fails == []
    log = log_file.read_text(encoding="utf-8")
    assert L.abort_counts(log, freeze_a) == {("random", "3m", "-1", "20000"): 3}
    assert L.abort_counts(log, freeze_b) == {("random", "3m", "-1", "20000"): 1}
    use(freeze_a)
    assert H.full(ARGS) == 2 and len(calls) == 4  # freeze A is still blocked
    capsys.readouterr()
    use(freeze_b)
    assert H.full(ARGS) == 0  # and freeze B runs to the end
    rows = H.read_rows()
    assert len(rows) == L.TOTAL_RUNS + len(L.SCENARIOS)
    assert {r["commit"] for r in rows} == {freeze_b}


def test_full_refuses_on_an_abort_line_without_a_freeze_commit(monkeypatch, tmp_path, capsys):
    H, calls = _full_with_one_failing_run(monkeypatch, tmp_path, [])
    log_file = tmp_path / "ev" / "restart.txt"
    log_file.parent.mkdir(parents=True)
    old = "ABORT method=random scenario=3m seed=-1 key=20000 kind=abort error=RuntimeError: x"
    log_file.write_text("2026-12-04 10:00:00 attempt 0 ippo 3m seed -1 aborted\n" + old + "\n",
                        encoding="utf-8")
    assert H.full(ARGS) == 2 and calls == []
    out = capsys.readouterr().out
    assert "restart log line 2 is an ABORT line that cannot be read" in out and old in out
    assert "Nothing played." in out and not (tmp_path / "results.csv").exists()


def test_three_precondition_aborts_do_not_block_but_a_resource_error_still_counts(
        monkeypatch, tmp_path, capsys):
    import b0_smax_ippo_vs_mappo as H0

    fails = [H0.EnvironmentAbort("jax backend is 'cpu', not 'gpu'; refusing to run")
             for _ in range(4)]
    fails.append(RuntimeError("RESOURCE_EXHAUSTED: Out of memory"))
    H, calls = _full_with_one_failing_run(monkeypatch, tmp_path, fails)
    target = ("ippo", "3m", 5)
    log_file = tmp_path / "ev" / "restart.txt"
    for n in (1, 2, 3, 4):  # four mistaken starts on the wrong backend
        assert H.full(ARGS) == 4
        out = capsys.readouterr().out
        assert "run ippo 3m seed 5 (evaluation key 10005) was not executed" in out
        assert "no row was written" in out and "not counted" in out
        assert calls.count(target) == n  # the start was not refused: the run was tried again
        log = log_file.read_text(encoding="utf-8")
        assert log.count("\nPRECONDITION method=ippo scenario=3m seed=5 key=10005 ") == n
        assert L.abort_counts(log, "c" * 40) == {}
        assert L.abort_limit_problems(log, "c" * 40) == []
        rows = H.read_rows()
        assert len(rows) == len(L.SCENARIOS) + 5 and target not in {L.row_id(r) for r in rows}
    assert H.full(ARGS) == 4  # a resource error once the run is executing is counted
    assert "aborted on 1 of 3 starts" in capsys.readouterr().out
    log = log_file.read_text(encoding="utf-8")
    assert L.abort_counts(log, "c" * 40) == {("ippo", "3m", "5", "10005"): 1}
    assert "kind=resource_error" in log
    assert H.full(ARGS) == 0 and calls.count(target) == 6  # the resume repeats the run
    assert len(H.read_rows()) == L.TOTAL_RUNS + len(L.SCENARIOS)


# ---------- R7: the M0 memory probe ----------


def test_m0_plan():
    p = L.m0_plan()
    assert [(r["method"], r["scenario"]) for r in p] == [
        (m, s) for m in L.METHODS for s in ("27m_vs_30m", "smacv2_20_units")]
    assert all(r["role"] == "M0" for r in p) and len({r["evaluation_key"] for r in p}) == 4
    assert L.m0_total_timesteps(128, 128) == 2 * 128 * 128
    assert L.check_key_separation() == [] and "m0_eval_keys" in L.key_ranges()
    assert [r["role"] for r in L.pilot_plan()] == ["P0"] * 4 + ["C3"]


def test_pilot_fails_clearly_on_a_resource_error_in_m0_and_still_writes_evidence(
        tmp_path, monkeypatch, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False,
                    m0_abort="resource error, batch aborted: RESOURCE_EXHAUSTED")
    assert H.pilot(None) == 1
    out = capsys.readouterr().out
    assert "MEMORY PROBE (M0) FAILED" in out and "resource_error" in out
    text = (tmp_path / "b0_pilot.txt").read_text(encoding="utf-8")
    assert "M0 method=ippo scenario=27m_vs_30m" in text and "flag=resource_error" in text
    assert L.pilot_problems(text)  # would not pass the freeze gate


# ---------- R4: the pilot gate checks content ----------


@pytest.mark.parametrize("why,edit,needle", [
    ("four identical P0 lines", lambda r, i, f: r == "P0" and f.update(
        method="ippo", seed=100, key=30000), "planned runs"),
    ("wrong key", lambda r, i, f: r == "P0" and i == 1 and f.update(key=99999), "planned runs"),
    ("wrong scenario", lambda r, i, f: r == "P0" and i == 2 and f.update(scenario="3m"),
     "planned runs"),
    ("C3 not the first run", lambda r, i, f: r == "C3" and f.update(method="mappo", seed=100,
                                                                    key=30002), "C3 line"),
    ("cpu backend", lambda r, i, f: f.update(backend="cpu"), "backend"),
    ("missing win rate", lambda r, i, f: r == "P0" and i == 0 and f.pop("win_rate"), "win_rate"),
    ("win rate 5", lambda r, i, f: r == "P0" and i == 0 and f.update(win_rate="5.0"), "outside"),
    ("win rate nan", lambda r, i, f: r == "C3" and f.update(win_rate="nan"), "outside"),
    ("win rate junk", lambda r, i, f: r == "P0" and i == 3 and f.update(win_rate="x"),
     "parseable"),
    ("mixed drivers", lambda r, i, f: r == "P0" and i == 2 and f.update(driver="2"), "driver"),
    ("no driver", lambda r, i, f: f.pop("driver"), "driver"),
    ("M0 wrong scenario", lambda r, i, f: r == "M0" and i == 0 and f.update(scenario="3m"),
     "memory probes"),
    ("M0 flag", lambda r, i, f: r == "M0" and i == 1 and f.update(flag="resource_error"),
     "not ok"),
    ("M0 with win rate", lambda r, i, f: r == "M0" and i == 0 and f.update(win_rate="0.5"),
     "probe is not a result"),
])
def test_pilot_problems_refuses_fake_or_wrong_content(why, edit, needle):
    why_not = L.pilot_problems(_pilot_text(edit=edit))
    assert why_not and any(needle in m for m in why_not), (why, why_not)


def test_pilot_problems_needs_the_m0_lines():
    assert any("M0" in m for m in L.pilot_problems(_pilot_text(m0=False)))


def test_pilot_frozen_cross_checks(tmp_path, vendor):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(), encoding="utf-8")
    assert _fp(_frozen(w="124.2"), vendor, pilot) == []  # within one second
    assert any("disagrees" in m for m in _fp(_frozen(w="124.5"), vendor, pilot))
    assert any("positive" in m for m in _fp(_frozen(w="0"), vendor, pilot))
    assert any("calendar" in m for m in _fp(_frozen(d="2026-99-99"), vendor, pilot))
    pilot.write_text(_pilot_text(edit=lambda r, i, f: f.update(driver="2")), encoding="utf-8")
    assert any("frozen driver" in m for m in _fp(_frozen(), vendor, pilot))
    pilot.write_text(_pilot_text(estimate=None), encoding="utf-8")
    assert any("ESTIMATE" in m for m in _fp(_frozen(), vendor, pilot))


# ---------- R5: rows are validated before they are trusted ----------


def _bad_files():
    good = _full_rows()
    return {
        "win rate 5": [dict(r, win_rate=5.0) if i == 3 else r for i, r in enumerate(good)],
        "wrong key": [dict(r, evaluation_key=10099) if i == 3 else r for i, r in enumerate(good)],
        "duplicate": good + [dict(good[3])],
        "unknown seed": good + [dict(good[0], training_seed=10)],
        "no commit": [dict(r, commit="") if i == 3 else r for i, r in enumerate(good)],
        "no commit column": [{k: v for k, v in r.items() if k != "commit"} if i == 3 else r
                             for i, r in enumerate(good)],
    }


def test_results_problems_accepts_a_good_and_a_partial_file():
    assert L.results_problems(_full_rows()) == []
    assert L.results_problems(_full_rows()[:7]) == [] and L.results_problems([]) == []


@pytest.mark.parametrize("name", list(_bad_files()))
def test_summarise_refuses_invalid_results(name):
    rows = _bad_files()[name]
    assert L.results_problems(rows)
    with pytest.raises(ValueError, match="invalid results file"):
        L.summarise(rows)


@pytest.mark.parametrize("name", list(_bad_files()))
def test_full_refuses_invalid_results_at_resume(name, monkeypatch, tmp_path, capsys):
    import csv

    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)
    rows = [dict(r, commit=commit) if r.get("commit") == "x" else r
            for r in _bad_files()[name]]
    with (tmp_path / "results.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=L.RESULT_COLUMNS, extrasaction="ignore", restval="")
        w.writeheader()
        w.writerows(rows)
    calls = []
    monkeypatch.setattr(H, "run_with_restarts", lambda **kw: calls.append(kw))
    assert H.full(ARGS) == 2 and calls == []
    assert "Nothing played" in capsys.readouterr().out


# ---------- R6: below-half split, margin boundaries ----------


def test_outnumbered_scenarios():
    assert L.OUTNUMBERED == ("5m_vs_6m", "10m_vs_11m", "27m_vs_30m", "3s5z_vs_3s6z",
                             "3s_vs_5z", "6h_vs_8z")
    assert len(L.MIRROR) == 8 and set(L.MIRROR) | set(L.OUTNUMBERED) == set(L.SCENARIOS)
    assert {"3m", "2s3z", "25m", "3s5z", "8m", "smacv2_5_units", "smacv2_10_units",
            "smacv2_20_units"} == set(L.MIRROR)


def test_below_half_failure_to_learn_only_in_mirror_scenarios():
    rows = _rows_by(lambda m, seed: 707)
    for r in rows:
        if r["method"] == "ippo" and r["scenario"] in ("3m", "5m_vs_6m"):
            r.update(win_rate=100 / 1024, wins=100, losses=924)
    s = L.summarise(rows)
    assert s["below_half"] == {"ippo": ["3m", "5m_vs_6m"], "mappo": []}
    assert s["below_half_failure_to_learn"] == {"ippo": ["3m"], "mappo": []}
    assert s["below_half_outnumbered"] == {"ippo": ["5m_vs_6m"], "mappo": []}


def test_margin_endpoint_convention():
    assert L.MARGIN == 0.05
    assert L.effect_reading(True, 0.05, 0.2) == "small_or_uncertain"  # touches from outside
    assert L.effect_reading(True, -0.2, -0.05) == "small_or_uncertain"
    assert L.effect_reading(True, -0.05, 0.05) == "practically_equivalent"  # endpoints inside
    assert L.effect_reading(False, -0.05, 0.05) == "practically_equivalent"
    assert L.effect_reading(True, 0.0500001, 0.2) == "meaningful_difference"
    assert L.effect_reading(True, -0.2, -0.0500001) == "meaningful_difference"
    assert L.effect_reading(True, -0.05, 0.0500001) == "small_or_uncertain"


# ---------- R8: C4 summary and the saved summary ----------


def test_c4_summary_from_sidecars():
    a = L.c4_csv([2, 0, 0, 3, 1], [0, 1, 0, 0, 2], [10, 20, 30, 40, 50], [0, 1, 0, 0, 0],
                 [1, 0, 0, 0, 0])
    b = L.c4_csv([4], [0], [12], [0], [0])
    rows = [_c4_row("ippo", "3m", 0, 10000, 5, 2), _c4_row("ippo", "3m", 1, 10001, 1, 1),
            _c4_row("mappo", "27m_vs_30m", 0, 10200, 1, 1)]
    out = L.c4_summary(rows, {"ippo_3m_seed0_key10000.csv": a, "ippo_3m_seed1_key10001.csv": b,
                              "mappo_27m_vs_30m_seed0_key10200.csv": b})
    assert not out["missing_sidecars"] and not out["mismatched_sidecars"]
    assert out["ignored_files"] == []
    x = out["3m"]["ippo"]
    assert (x["runs"], x["episodes"], x["wins"], x["losses"], x["draws"], x["timeouts"]) == (
        2, 6, 3, 1, 1, 1)
    assert x["win_margin_counts"] == {"2": 1, "3": 1, "4": 1}
    assert x["mean_allies_left_in_wins"] == pytest.approx(3.0)
    assert x["win_rate_from_sidecars"] == pytest.approx(0.5)
    assert x["wins_with_enemy_boundary_death"] == 1
    assert x["enemy_boundary_dead_per_episode"] == pytest.approx(1 / 6)
    assert x["ally_boundary_dead_per_episode"] == pytest.approx(1 / 6)
    assert out["27m_vs_30m"]["mappo"]["wins"] == 1 and "ippo" not in out["27m_vs_30m"]
    empty = L.c4_summary([], {})
    assert empty == {"missing_sidecars": [], "mismatched_sidecars": [], "mismatch_detail": {},
                     "ignored_files": []}
    # Nothing raises: an unknown name or unreadable columns is listed, not fatal.
    out = L.c4_summary(rows[:1], {"bad.csv": a, "ippo_3m_seed0_key10000.csv": "a,b\n1,2\n"})
    assert out["ignored_files"] == ["bad.csv"]
    assert out["mismatched_sidecars"] == ["ippo_3m_seed0_key10000.csv"] and "3m" not in out


def _c4_row(method, scenario, seed, key, episodes, wins, flag="ok"):
    return _row(method=method, scenario=scenario, training_seed=seed, evaluation_key=key,
                episodes=episodes, wins=wins, losses=episodes - wins, draws=0, timeouts=0,
                win_rate=wins / episodes, crash_nan_flag=flag)


def _episode_arrays(n, wins):
    return {"ep_allies_alive": np.array([2] * wins + [0] * (n - wins)),
            "ep_enemies_alive": np.array([0] * wins + [3] * (n - wins)),
            "ep_length": np.full(n, 30), "ep_ally_wall_dead": np.zeros(n, dtype=int),
            "ep_enemy_wall_dead": np.zeros(n, dtype=int)}


def test_write_c4_stores_what_the_summary_needs(monkeypatch, tmp_path):
    import b0_smax_ippo_vs_mappo as H

    monkeypatch.setattr(H, "C4_DIR", tmp_path / "c4")
    arr = {"ep_allies_alive": np.array([2, 0]), "ep_enemies_alive": np.array([0, 3]),
           "ep_length": np.array([30, 40]), "ep_ally_wall_dead": np.array([0, 1]),
           "ep_enemy_wall_dead": np.array([1, 0])}
    H.write_c4({"scenario": "3m", "method": "ippo", "training_seed": 4,
                "evaluation_key": 10004, "_episodes": arr})
    rows = [_c4_row("ippo", "3m", 4, 10004, 2, 1)]
    texts, names, errors = H.read_c4_files(L.expected_c4_sidecars(rows))
    assert names == ["ippo_3m_seed4_key10004.csv"] and errors == {}
    out = L.c4_summary(rows, texts, names, errors)
    assert out["3m"]["ippo"]["wins"] == 1 and out["3m"]["ippo"]["losses"] == 1


def test_c4_expected_sidecars_come_from_the_rows():
    rows = [_c4_row("ippo", "3m", 0, 10000, 4, 2), _c4_row("random", "27m_vs_30m", -1, 20007, 4, 0),
            _c4_row("mappo", "3m", 1, 10141, 4, 2, flag="nan"),  # not ok: no sidecar expected
            _c4_row("ippo", "8m", 0, 10040, 4, 2)]  # not a C4 scenario
    assert sorted(L.expected_c4_sidecars(rows)) == [
        "ippo_3m_seed0_key10000.csv", "random_27m_vs_30m_seed-1_key20007.csv"]


def test_c4_summary_sidecar_checks_against_rows():
    good = L.c4_csv([2, 0, 2, 2], [0, 3, 0, 0], [30] * 4, [0] * 4, [0] * 4)  # 3 wins of 4
    rows = [_c4_row("ippo", "3m", 0, 10000, 4, 3), _c4_row("ippo", "3m", 1, 10001, 4, 3),
            _c4_row("random", "3m", -1, 20000, 4, 3), _c4_row("mappo", "3m", 0, 10140, 4, 3),
            _c4_row("ippo", "3m", 2, 10002, 4, 3, flag="nan")]
    files = {
        "ippo_3m_seed0_key10000.csv": good,                              # fine
        "ippo_3m_seed1_key10001.csv": L.c4_csv([2, 0], [0, 3], [30] * 2, [0] * 2, [0] * 2),
        "random_3m_seed-1_key20000.csv": good.replace("2,0,", "2,1,", 1),  # wins disagree (2 vs 3)
        "ippo_3m_seed2_key10002.csv": good,                              # stale: the row is nan
        "notes.csv": "x",
    }
    out = L.c4_summary(rows, files)
    assert out["missing_sidecars"] == ["mappo_3m_seed0_key10140.csv"]
    assert out["mismatched_sidecars"] == ["ippo_3m_seed1_key10001.csv",
                                          "random_3m_seed-1_key20000.csv"]
    assert out["ignored_files"] == ["ippo_3m_seed2_key10002.csv", "notes.csv"]
    assert out["3m"]["ippo"]["runs"] == 1 and out["3m"]["ippo"]["episodes"] == 4
    assert "random" not in out["3m"] and "mappo" not in out["3m"]


def test_to_jsonable_converts_numpy_and_non_finite():
    import json

    obj = {"b": np.float64(0.5), "a": (np.int64(3), np.array([[1.0, float("nan")]])),
           "c": np.bool_(True), 4: float("inf")}
    out = L.to_jsonable(obj)
    assert out == {"b": 0.5, "a": [3, [[1.0, None]]], "c": True, "4": None}
    assert type(out["b"]) is float and type(out["a"][0]) is int
    json.dumps(out)
    s = L.summarise(_full_rows(0.3))
    text = L.summary_json(s, {})
    back = json.loads(text)
    assert back["summary"]["h1_supported"] is True and back["c4"] == {}
    assert text == json.dumps(back, sort_keys=True, indent=2) + "\n"


def test_full_saves_the_summary_json(monkeypatch, tmp_path, capsys):
    import json

    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit, real_c4=True)
    calls = _install_fake_run(monkeypatch, H, _planned_row_lookup(commit))
    assert H.full(ARGS) == 0
    summary = tmp_path / "ev" / L.SUMMARY_NAME
    saved = summary.read_text(encoding="utf-8")
    data = json.loads(saved)
    assert set(data) == {"c4", "summary"} and "poi_mappo_over_ippo" in data["summary"]
    c4 = data["c4"]
    # The C1 controls and the trained runs all went through the real write_c4.
    assert c4["3m"]["ippo"]["runs"] == 10 and c4["3m"]["mappo"]["runs"] == 10
    assert set(c4["3m"]) == {"ippo", "mappo", "random"} and c4["3m"]["random"]["runs"] == 1
    assert c4["27m_vs_30m"]["random"]["episodes"] == 1024
    assert c4["missing_sidecars"] == [] and c4["mismatched_sidecars"] == []
    assert c4["ignored_files"] == []
    assert len(list((tmp_path / "ev" / "c4").glob("*.csv"))) == 3 * 21
    assert saved == json.dumps(data, sort_keys=True, indent=2) + "\n"
    out = capsys.readouterr().out
    assert saved in out and "run 280/280 ok" in out
    assert len(H.read_rows()) == 294 and len(calls) == 294
    # A resume of a complete batch writes the summary again and runs nothing.
    summary.unlink()
    assert H.full(ARGS) == 0 and len(calls) == 294
    assert summary.read_text(encoding="utf-8") == saved


def _install_fake_run(monkeypatch, H, lookup, nan=(), short=()):
    """Mock run_with_restarts: rows from `lookup`, each with real episode arrays (so the real
    write_c4 writes real sidecars). `nan` run ids end as NaN rows with no arrays; `short` run
    ids pass 1000 episode arrays under a row that says 1024."""
    calls = []

    def fake_run(**kw):
        calls.append(kw)
        control = kw.get("random_control", False)
        rid = ("random" if control else kw["method"], kw["scenario"], -1 if control else kw["seed"])
        row = dict(lookup[rid], restarts=0)
        if rid in nan:
            row.update(crash_nan_flag="nan", win_rate=0.0, wins=0, losses=0, draws=0,
                       timeouts=0, episodes=0, mean_episode_length=0.0, restarts=2)
            row["_episodes"] = None
        else:
            n = 1000 if rid in short else int(row["episodes"])
            row["_episodes"] = _episode_arrays(n, int(row["wins"]))
        return row

    monkeypatch.setattr(H, "run_with_restarts", fake_run)
    return calls


def test_stale_and_wrong_sidecars_are_listed_and_never_stop_the_summary(
        monkeypatch, tmp_path):
    import json

    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit, real_c4=True)
    c4dir = tmp_path / "ev" / "c4"
    c4dir.mkdir(parents=True)
    lookup = _planned_row_lookup(commit)
    # A stale sidecar from an interrupted attempt of a run whose final row is NaN.
    stale = "ippo_3m_seed2_key10002.csv"
    (c4dir / stale).write_text(L.c4_csv([2] * 1024, [0] * 1024, [30] * 1024, [0] * 1024,
                                        [0] * 1024), encoding="utf-8")
    _install_fake_run(monkeypatch, H, lookup, nan={("ippo", "3m", 2)},
                      short={("mappo", "5m_vs_6m", 4)})
    assert H.full(ARGS) == 0
    c4 = json.loads((tmp_path / "ev" / L.SUMMARY_NAME).read_text(encoding="utf-8"))["c4"]
    assert c4["ignored_files"] == [stale]
    assert c4["mismatched_sidecars"] == [L.c4_sidecar_name("mappo", "5m_vs_6m", 4, 10000 + 140
                                                           + 5 * 10 + 4)]
    assert c4["3m"]["ippo"]["runs"] == 9 and c4["3m"]["ippo"]["episodes"] == 9 * 1024
    assert c4["5m_vs_6m"]["mappo"]["runs"] == 9


def test_registration_wording_of_the_fixes():
    text = (ROOT / "experiments" / "b" / "b0_smax_ippo_vs_mappo.md").read_text(encoding="utf-8")
    low = text.lower()
    assert "performance profile" not in low and "profiles" not in low
    for needle in ("Endpoint convention", "same freeze commit", "M0", "b0_summary.json",
                   "`--hook-validate` and `--cpu-smoke`", "judged once, after the batch",
                   "the pipeline is fit", "outnumbered", "RESOURCE_EXHAUSTED"):
        assert needle in text, needle
    assert text.isascii()
    assert text.splitlines().count(L.POST_FREEZE_HEADING) == 1
    for i in range(len(L.FROZEN_FIELDS)):
        assert L.frozen_value(text, i) is not None, i
    for needle in ("b0_pilot_prev_", "DIRTY", "at least as large", "manual, logged step",
                   "ABORT", "never stop it"):
        assert needle in text, needle
    # 2026-12-04: any exception aborts; a crash is only an outcome of a completed run.
    span = " ".join(text.split(L.POST_FREEZE_HEADING)[0].split())
    for needle in (
            "Any exception raised by a run, whatever its type or message, aborts the batch: it "
            "writes no row, is never restarted automatically and is never scored",
            "the run is repeated when the batch is resumed",
            "they are told apart by where the exception is raised and its type, never by its "
            "message text",
            "appends one `PRECONDITION` line to the restart log (method, scenario, seed, "
            "evaluation key, the message). It is not counted.",
            "`PRECONDITION` lines are never counted",
            "appends one `ABORT` line to the restart log",
            "A crash is an outcome of a run that completed without raising an exception: "
            "non-finite final parameters (NaN or infinity in any parameter; flag nan), or an "
            "evaluation whose hook count is inconsistent or whose win rate is NaN (flag crash)",
            "(non-finite final parameters (NaN or infinity), an inconsistent hook count or a NaN "
            "evaluation win rate, as defined under \"Stopping rule\") scores 0",
            "That score of 0 is automatic and needs no amendment",
            "The count is per freeze: only `ABORT` lines that record the current freeze commit "
            "are counted",
            "An `ABORT` line with no 40-hex freeze commit, or that cannot be read, makes `--full` "
            "refuse before any run, with a message naming the line",
            "Under the new freeze the count starts from zero by itself",
            "A run that has reached the three-abort limit is scored 0 or skipped only if such an "
            "amendment changes its registered treatment under (b)",
            "a run that returns a crash or nan flag on all three attempts of a start is scored 0 "
            "automatically",
            "restarts that run with the same seed, at most twice",
            "Every row flagged crash or nan is listed in the report with its method, scenario, "
            "seed and restart-log entry",
            "When the same run has aborted on three separate starts, every further `--full` "
            "start refuses before any run, with a message naming the run",
            "settled by a dated amendment under \"Post-freeze record\" before any further run",
            "never scores such a run 0 and never skips it",
            "only sets the kind label"):
        assert needle in span, needle
    assert "is not a crash: it aborts" not in span  # the old, narrower rule is gone
    tail = " ".join(text.split(L.POST_FREEZE_HEADING)[1].split())
    assert "Done (2026-12-04)" in tail and "pilot evidence is void" in tail


# ---------- review round 2: truncated results file (finding 2) ----------


def _csv_bytes(rows):
    import csv
    import io

    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=L.RESULT_COLUMNS)
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue().encode("utf-8")


def test_validate_row_needs_every_field_and_40_lowercase_hex_commits():
    assert L.validate_row(_row()) == []
    for col in L.RESULT_COLUMNS:
        assert L.validate_row(_row(**{col: None})), col  # what DictReader gives a short record
    for col in ("commit", "head_commit"):
        for bad in ("x", "", "A" * 40, "a" * 39, "a" * 41, "g" * 40):
            assert L.validate_row(_row(**{col: bad})), (col, bad)


def test_results_file_check_on_real_bytes():
    rows = [_row(), _row(training_seed=1, evaluation_key=10001)]
    good = _csv_bytes(rows)
    assert L.results_file_check(b"") == ([], False)
    assert L.results_file_check(good) == ([], False)
    body = good.rstrip(b"\r\n")
    assert L.results_file_check(body) == ([], True)  # complete last row, newline missing
    header_only = _csv_bytes([]).rstrip(b"\r\n")
    assert L.results_file_check(header_only) == ([], True)
    for cut in (20, 41, 150):  # inside head_commit, after commit, in the middle of the row
        bad, add = L.results_file_check(body[:-cut])
        assert add is False and any("incomplete" in m for m in bad), cut
    joined = good.replace(b"\r\n", b"", 2)  # two runs on one physical line (a header break too)
    assert L.results_file_check(joined)[0]
    first_nl = good.index(b"\r\n", good.index(b"\r\n") + 2)
    joined = good[:first_nl] + good[first_nl + 2:]  # rows 1 and 2 on one line, newline at end
    assert any("fields" in m for m in L.results_file_check(joined)[0])
    renamed = good.replace(b"method", b"mathod", 1)
    assert any("header" in m for m in L.results_file_check(renamed)[0])
    assert L.results_file_check(b"\xff\xfe")[0]


def _partial_results(H, lookup, n_train=3):
    """Real append_row writes: the 14 C1 rows and the first n_train IPPO runs."""
    for r in L.c1_plan():
        H.append_row(dict(lookup[("random", r["scenario"], -1)]))
    for r in L.run_plan()[:n_train]:
        H.append_row(dict(lookup[(r["method"], r["scenario"], r["training_seed"])]))


@pytest.mark.parametrize("cut", [20, 41, 150])
def test_full_refuses_a_truncated_last_record_and_runs_nothing(
        cut, monkeypatch, tmp_path, capsys):
    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)
    calls = []
    monkeypatch.setattr(H, "run_with_restarts", lambda **kw: calls.append(kw))
    _partial_results(H, _planned_row_lookup(commit))
    path = tmp_path / "results.csv"
    path.write_bytes(path.read_bytes().rstrip(b"\r\n")[:-cut])
    before = path.read_bytes()
    assert H.full(ARGS) == 2
    assert calls == [] and path.read_bytes() == before  # nothing ran, nothing appended
    out = capsys.readouterr().out
    assert "incomplete" in out and "must not be appended to" in out and "manual" in out


def test_full_appends_the_missing_newline_to_a_complete_last_record(
        monkeypatch, tmp_path, capsys):
    import csv

    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)
    lookup = _planned_row_lookup(commit)
    _partial_results(H, lookup)  # 17 rows
    path = tmp_path / "results.csv"
    path.write_bytes(path.read_bytes().rstrip(b"\r\n"))  # cut right after the last field
    calls = _install_fake_run(monkeypatch, H, lookup)
    assert H.full(ARGS) == 0
    assert "appended one" in capsys.readouterr().out
    assert len(calls) == 280 - 3  # the 14 controls and 3 runs were already done
    lines = path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 295 and all(len(next(csv.reader([ln]))) == 30 for ln in lines)
    assert len(H.read_rows()) == 294 and (tmp_path / "ev" / L.SUMMARY_NAME).is_file()


def test_a_write_cut_between_cr_and_lf_is_finished_without_a_blank_record(
        monkeypatch, tmp_path, capsys):
    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)
    lookup = _planned_row_lookup(commit)
    _partial_results(H, lookup)  # 17 rows
    path = tmp_path / "results.csv"
    data = path.read_bytes()
    assert data.endswith(b"\r\n")
    path.write_bytes(data[:-1])  # the write stopped between CR and LF
    calls = _install_fake_run(monkeypatch, H, lookup)
    assert H.full(ARGS) == 0
    assert len(calls) == 280 - 3
    after = path.read_bytes()
    assert b"\r\r\n" not in after and b"\n\n" not in after  # no blank record
    assert len(H.read_rows()) == 294
    # The next resume reads the same file without complaint and runs nothing more.
    assert H.full(ARGS) == 0 and len(calls) == 280 - 3
    assert L.results_file_check(path.read_bytes()) == ([], False)


def test_an_unreadable_stale_c4_file_is_never_opened(monkeypatch, tmp_path):
    import json

    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit, real_c4=True)
    c4dir = tmp_path / "ev" / "c4"
    c4dir.mkdir(parents=True)
    (c4dir / "old.csv").write_bytes(b"\xff")  # not UTF-8, and not named by any row
    lookup = _planned_row_lookup(commit)
    calls = _install_fake_run(monkeypatch, H, lookup)
    assert H.full(ARGS) == 0
    c4 = json.loads((tmp_path / "ev" / L.SUMMARY_NAME).read_text(encoding="utf-8"))["c4"]
    assert c4["ignored_files"] == ["old.csv"] and c4["mismatched_sidecars"] == []
    # An EXPECTED sidecar that cannot be decoded is reported, and the summary is still written.
    name = L.c4_sidecar_name("ippo", "3m", 0, 10000)
    (c4dir / name).write_bytes(b"\xff\xfe")
    (tmp_path / "ev" / L.SUMMARY_NAME).unlink()
    assert H.full(ARGS) == 0 and len(calls) == 294  # the resume ran nothing new
    c4 = json.loads((tmp_path / "ev" / L.SUMMARY_NAME).read_text(encoding="utf-8"))["c4"]
    assert c4["mismatched_sidecars"] == [name] and "unreadable" in c4["mismatch_detail"][name]
    assert c4["3m"]["ippo"]["runs"] == 9  # the unreadable one is excluded from the pooled numbers


def test_c4_summary_inventory_arguments():
    rows = [_c4_row("ippo", "3m", 4, 10004, 2, 1)]
    name = "ippo_3m_seed4_key10004.csv"
    out = L.c4_summary(rows, {}, [name, "old.csv"], {name: "UnicodeDecodeError: bad byte"})
    assert out["mismatched_sidecars"] == [name] and out["missing_sidecars"] == []
    assert out["ignored_files"] == ["old.csv"]
    assert L.c4_summary(rows, {}, ["old.csv"], {})["missing_sidecars"] == [name]
    assert L.abort_kind(ModuleNotFoundError("No module named 'wandb'")) == "missing_dependency"
    assert L.abort_kind(RuntimeError("RESOURCE_EXHAUSTED: oom")) == "resource_error"
    assert L.abort_kind(RuntimeError("backend is cpu")) == "abort"


def test_pilot_keeps_its_evidence_when_a_training_dependency_is_missing(
        monkeypatch, tmp_path, capsys):
    import b0_smax_ippo_vs_mappo as H

    real_run_with_restarts = H.run_with_restarts
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False)
    # The real run_with_restarts, so the dependency error takes the real abort path.
    monkeypatch.setattr(H, "run_with_restarts", real_run_with_restarts)
    monkeypatch.setattr(H, "RESTART_LOG", tmp_path / "restart.txt")
    pilot_file = tmp_path / "b0_pilot.txt"
    pilot_file.write_text(_pilot_text(), encoding="utf-8")
    old = pilot_file.read_bytes()

    def no_wandb(**kw):
        raise ModuleNotFoundError("No module named 'wandb'")

    monkeypatch.setattr(H, "run_one", no_wandb)
    assert H.pilot(None) == 1
    out = capsys.readouterr().out
    assert "PILOT ABORTED in P0 (missing_dependency): run ippo 2s3z seed 100" in out
    assert "ModuleNotFoundError: No module named 'wandb'" in out
    text = pilot_file.read_text(encoding="utf-8")
    assert "ABORT role=P0 method=ippo scenario=2s3z seed=100 reason=missing_dependency" in text
    assert L.pilot_problems(text) and (tmp_path / "b0_pilot_prev_1.txt").read_bytes() == old
    # The dependency fails on C3, after four good P0 runs: the four P0 lines must survive.
    seen = []

    def fails_on_c3(**kw):
        seen.append(kw)
        if len(seen) == 5:
            raise ImportError("cannot import name 'OmegaConf'")
        return _ok_pilot_row(kw)

    monkeypatch.setattr(H, "run_one", fails_on_c3)
    assert H.pilot(None) == 1
    text = pilot_file.read_text(encoding="utf-8")
    assert sum(ln.startswith("P0 ") for ln in text.splitlines()) == 4
    assert "ABORT role=C3 method=ippo scenario=2s3z seed=100 reason=missing_dependency" in text
    assert L.pilot_problems(text)


# ---------- review round 2: hook validation is bound to committed code (finding 4) ----------


def _hook_env(monkeypatch, tmp_path, dirty):
    import b0_smax_ippo_vs_mappo as H

    monkeypatch.setenv("JAX_PLATFORMS", "cpu")
    monkeypatch.setitem(sys.modules, "jax", types.SimpleNamespace(default_backend=lambda: "cpu"))
    monkeypatch.setattr(H, "EVIDENCE", tmp_path)
    monkeypatch.setattr(H, "git_commit", lambda: HEX)
    monkeypatch.setattr(H, "code_problems", lambda commit, check_dirty=True: (
        ["uncommitted files under experiments/b: ['b0_logic.py']"] if dirty else []))

    def no_trainer(method):
        raise AssertionError("the evaluator must not run")

    monkeypatch.setattr(H, "load_trainer", no_trainer)
    return H


def test_hook_validate_refuses_on_a_dirty_tree_and_keeps_the_evidence(
        monkeypatch, tmp_path, capsys):
    H = _hook_env(monkeypatch, tmp_path, dirty=True)
    f = tmp_path / L.HOOK_VALIDATION_NAME
    f.write_bytes(HOOK_OK.encode("utf-8"))
    before = f.read_bytes()
    args = types.SimpleNamespace(validate_scenario="3m", validate_episodes=2, smoke_key=1)
    assert H.hook_validate(args) != 0
    assert f.read_bytes() == before
    assert "uncommitted" in capsys.readouterr().out
    # vendored files that fail their pinned hashes refuse as well
    H = _hook_env(monkeypatch, tmp_path, dirty=False)
    monkeypatch.setattr(H, "VENDOR", tmp_path / "no_vendor")
    assert H.hook_validate(args) != 0 and f.read_bytes() == before
    assert "missing" in capsys.readouterr().out


def test_hook_validate_proceeds_on_a_clean_tree(monkeypatch, tmp_path):
    H = _hook_env(monkeypatch, tmp_path, dirty=False)
    arr = {"ep_allies_alive": np.array([1, 0]), "ep_enemies_alive": np.array([0, 1]),
           "ep_finished": np.array([True, True]), "ep_enemy_wall_dead": np.zeros(2),
           "ep_ally_wall_dead": np.zeros(2)}
    res = {"win_rate": 0.5, "wins": 1, "wins_state": 1, "losses": 1, "draws": 0, "timeouts": 0,
           "mean_episode_length": 10.0, "consistent": True, "episode_arrays": arr}

    class FakeEnv:
        num_movement_actions = 5

        def __init__(self, **kw):
            pass

    smax = types.ModuleType("jaxmarl.environments.smax")
    smax.HeuristicEnemySMAX = FakeEnv
    smax.map_name_to_scenario = lambda name: name
    for name, mod in (("jaxmarl", types.ModuleType("jaxmarl")),
                      ("jaxmarl.environments", types.ModuleType("jaxmarl.environments")),
                      ("jaxmarl.environments.smax", smax)):
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(H, "load_trainer", lambda m: (object(), {"ENV_KWARGS": {}}, None))
    monkeypatch.setattr(H, "scripted_attack_policy", lambda n: None)
    monkeypatch.setattr(H, "evaluate_episodes", lambda *a, **k: dict(res))
    args = types.SimpleNamespace(validate_scenario="3m", validate_episodes=2, smoke_key=1)
    assert H.hook_validate(args) == 0
    text = (tmp_path / L.HOOK_VALIDATION_NAME).read_text(encoding="utf-8")
    assert text.splitlines()[0].endswith(f"commit {HEX}") and "overall: PASS" in text


# ---------- review round 2: memory fraction (finding 5) ----------


def _m0_pilot(*fracs):
    def edit(role, i, f):
        if role == "M0" and fracs[i] is None:
            f.pop("mem_fraction")
        elif role == "M0":
            f["mem_fraction"] = fracs[i]
    return _pilot_text(edit=edit)


def test_memory_problems_requested_fraction_must_cover_the_probe():
    probed = _m0_pilot("0.8", "0.8", "0.8", "0.8")
    assert L.memory_problems(probed, 0.1)  # less memory than was probed
    assert L.memory_problems(probed, 0.79)
    assert L.memory_problems(probed, 0.8) == []
    assert L.memory_problems(probed, 0.9) == []
    assert L.memory_problems(probed, None) and L.memory_problems(probed, 1.5)
    for mixed in (("0.8", "0.8", "0.8", "0.9"), ("0.8", "0.8", None, "0.8"),
                  ("0.8", "0.8", "0.8", "nan"), ("0", "0", "0", "0"), ("2", "2", "2", "2"),
                  ("x", "x", "x", "x")):
        text = _m0_pilot(*mixed)
        assert L.memory_problems(text, 1.0), mixed
        assert any("mem_fraction" in m for m in L.pilot_problems(text)), mixed
    assert L.memory_problems(_pilot_text(m0=False), 0.9)
    assert L.pilot_problems(probed) == []


def test_full_refuses_a_memory_fraction_below_the_probe_on_a_fresh_start_and_a_resume(
        monkeypatch, tmp_path, capsys):
    commit = "c" * 40
    H = _mock_full(monkeypatch, tmp_path, commit)  # the pilot probed at 0.5
    calls = []
    monkeypatch.setattr(H, "run_with_restarts", lambda **kw: calls.append(kw))
    low = types.SimpleNamespace(mem_fraction=0.1)
    assert H.full(low) == 2 and calls == []
    assert "M0" in capsys.readouterr().out
    _partial_results(H, _planned_row_lookup(commit))
    assert H.full(low) == 2 and calls == []


# ---------- review round 2: an aborted pilot cannot leave the old evidence in place (6) ----------


def test_pilot_abort_in_p0_fails_the_gate_and_keeps_every_attempt(
        monkeypatch, tmp_path, capsys):
    H = _mock_pilot(monkeypatch, tmp_path, c3_crashes=False)
    pilot_file = tmp_path / "b0_pilot.txt"
    pilot_file.write_text(_pilot_text(), encoding="utf-8")
    old = pilot_file.read_bytes()
    assert L.pilot_problems(pilot_file.read_text(encoding="utf-8")) == []
    seen = []

    def boom(**kw):
        seen.append(kw)
        raise H.EnvironmentAbort("resource error, batch aborted: RESOURCE_EXHAUSTED: out of memory")

    monkeypatch.setattr(H, "run_with_restarts", boom)
    assert H.pilot(None) == 1 and len(seen) == 1
    new = pilot_file.read_text(encoding="utf-8")
    assert "ABORT role=P0 method=ippo scenario=2s3z seed=100 reason=resource_error" in new
    assert L.pilot_problems(new)  # the freeze gate would refuse it
    assert (tmp_path / "b0_pilot_prev_1.txt").read_bytes() == old
    assert "PILOT ABORTED" in capsys.readouterr().out
    # a second attempt keeps the first abort too; a non-resource abort says so
    first_abort = pilot_file.read_bytes()

    def second_attempt(**kw):
        if kw["seed"] == 101:
            raise H.EnvironmentAbort("jax backend is 'cpu', not 'gpu'")
        return _ok_pilot_row(kw)

    monkeypatch.setattr(H, "run_with_restarts", second_attempt)
    assert H.pilot(None) == 1
    assert (tmp_path / "b0_pilot_prev_2.txt").read_bytes() == first_abort
    assert "reason=abort" in pilot_file.read_text(encoding="utf-8")


def _ok_pilot_row(kw):
    return {"method": kw["method"], "scenario": kw["scenario"], "training_seed": kw["seed"],
            "evaluation_key": kw["eval_key"], "win_rate": 0.5, "train_win_rate_last": 0.5,
            "wins": 512, "losses": 512, "draws": 0, "timeouts": 0, "mean_episode_length": 40.0,
            "crash_nan_flag": "ok", "wallclock_s": 1.0, "_eval_s": 0.5, "backend": "gpu",
            "device_name": "x", "driver": "1", "mem_fraction": "0.5", "commit": HEX,
            "_params": None}


# ---------- review round 2: a NaN wall-clock estimate (finding 7) ----------


@pytest.mark.parametrize("est", ["nan", "inf", "-inf", "-5", "0"])
def test_a_non_finite_or_non_positive_pilot_estimate_is_refused(tmp_path, vendor, est):
    pilot = tmp_path / "pilot.txt"
    pilot.write_text(_pilot_text(estimate=est), encoding="utf-8")
    assert any("ESTIMATE" in m for m in _fp(_frozen(), vendor, pilot)), est


def test_a_non_finite_frozen_wall_clock_is_refused():
    for bad in ("inf", "nan", "-1"):
        prereg = _frozen(w=bad, sign=False)
        text = _pilot_text(estimate="inf" if bad == "inf" else "123.4")
        assert any("positive" in m for m in L.pilot_frozen_problems(prereg, text)), bad
