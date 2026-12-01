"""Pure-logic tests for the A1 harness. No game, no sc2 data."""
import importlib.util
import sys
from pathlib import Path

import pytest

_p = Path(__file__).resolve().parents[1] / "experiments" / "a" / "a1_macro_vs_builtin.py"
_spec = importlib.util.spec_from_file_location("a1_harness", _p)
h = importlib.util.module_from_spec(_spec)
sys.modules["a1_harness"] = h
_spec.loader.exec_module(h)


def test_result_mapping_real_enum():
    from sc2.data import Result

    assert h.map_result(Result.Victory) == h.WIN
    assert h.map_result(Result.Defeat) == h.LOSS
    assert h.map_result(Result.Tie) == h.TIE
    assert h.map_result(Result.Undecided) == h.UNDECIDED
    assert h.map_result(None) == h.CRASH
    with pytest.raises(ValueError):
        h.map_result("Bogus")


def test_seed_plan():
    plan = h.eval_plan()
    assert [g.seed for g in plan] == list(range(1000, 1350))
    assert plan[24].map_name == "Simple64" and plan[25].map_name == "AcropolisLE"
    assert plan[50].level == 2 and plan[-1].level == 7
    assert [g.seed for g in h.control_plan()] == list(range(1350, 1355))
    assert {g.level for g in h.control_plan()} == {1}
    assert [g.seed for g in h.c1b_plan()] == [1355, 1356, 1357]


def test_ties_crashes_are_losses_but_counted():
    outs = [h.WIN] * 10 + [h.TIE] * 5 + [h.CRASH] * 5
    assert h.level_interval(outs) == h.wilson_interval(10, 20)
    t = h.tally(outs)
    assert t[h.TIE] == 5 and t[h.CRASH] == 5 and t["games"] == 20


def test_l_star_and_early_stop():
    assert h.l_star({1: [h.WIN] * 50, 2: [h.WIN] * 40 + [h.LOSS] * 10, 3: [h.LOSS] * 50}) == 2
    assert h.l_star({1: [h.LOSS] * 50}) == 0
    kept, skipped = h.apply_early_stop({1: [h.WIN] * 50, 2: [h.LOSS] * 50, 3: [h.WIN] * 50})
    assert sorted(kept) == [1, 2] and skipped == [3, 4, 5, 6, 7]
    assert not h.early_stop([h.WIN] * 10 + [h.LOSS] * 40)


def test_kill_checks():
    assert h.kill_k1([h.CRASH] * 3 + [h.LOSS] * 47)
    assert not h.kill_k1([h.CRASH] * 2 + [h.LOSS] * 38)  # exactly 5 per cent is not above
    assert h.kill_k2([h.LOSS] * 4 + [h.WIN]) and not h.kill_k2([h.LOSS] * 5)


@pytest.mark.parametrize(
    "title",
    [
        "# A1: x (NOT FROZEN)",
        "# A1 (NOT YET FROZEN)",
        "# A1 UNFROZEN",
        "# A1 (DRAFT, to be FROZEN)",
        "# A1: x (FROZEN)",
    ],
)
def test_title_refused(title):
    assert not h.title_is_frozen(title + "\nbody")


def test_title_valid():
    assert h.title_is_frozen("# A1: x. PRE-REGISTRATION (FROZEN 2026-12-10)\nbody")


def test_frozen_values_parsing():
    hx, hy, cm = "a" * 64, "b" * 64, "c" * 40
    text = (
        f"## Map pool\n- Simple64 sha256: {'d' * 64}\n\n## Frozen values\n"
        f"- Simple64 sha256: {hx}\n- AcropolisLE sha256: {hy}\n"
        f"- StarCraft II game version: 5.0\nCommit at freeze: {cm}\n\n## Next\n"
    )
    assert h.frozen_map_hashes(text) == {"Simple64": hx, "AcropolisLE": hy}
    assert h.frozen_commit(text) == cm
    assert h.frozen_map_hashes(f"- Simple64 sha256: {hx}\n") == {}
    assert h.frozen_commit("## Frozen values\nCommit at freeze: TBD-AT-FREEZE\n") == ""


def test_controls_and_c3():
    assert not h.c1_void([h.LOSS] * 5)
    for bad in (h.TIE, h.UNDECIDED, h.CRASH, h.WIN):
        assert h.c1_void([h.LOSS] * 4 + [bad])
    assert not h.c1b_void([h.WIN] * 3)
    assert h.c1b_void([h.WIN] * 2 + [h.LOSS]) and h.c1b_void([h.WIN] * 2 + [h.CRASH])
    s = h.sample_c3_wins(list(range(40)))
    assert len(s) == 10 and len(set(s)) == 10 and s == h.sample_c3_wins(list(range(39, -1, -1)))
    assert sorted(h.sample_c3_wins([1, 2, 3])) == [1, 2, 3] and h.sample_c3_wins([]) == []
    assert 0 <= h.DEV_DETERMINISM_SEED < h.EVAL_SEED_START


def test_dirty_paths_and_determinism_compare():
    out = h.dirty_paths(
        f" M bots/x.py\n?? experiments/a/{h.RESULTS_CSV.name}\n"
        "?? experiments/a/_evidence/z.txt\n?? experiments/a/new.py\n M README.md\n"
    )
    assert out == ["bots/x.py", "experiments/a/new.py"]
    a = {"result": h.WIN, "game_length_s": 1.0, "enemy_start_pos": [(1.0, 2.0)]}
    assert h.compare_determinism(a, dict(a))["reproducible"]
    assert not h.compare_determinism(a, {**a, "game_length_s": 2.0})["reproducible"]
    assert h.compare_determinism(a, {**a, "game_length_s": 2.0})["completed"]
    crashed = h.compare_determinism({**a, "result": h.CRASH}, {**a, "result": h.CRASH})
    assert not crashed["completed"] and not crashed["reproducible"]


def test_full_and_determinism_refuse_today(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "RESULTS_CSV", tmp_path / "r.csv")
    monkeypatch.setattr(h, "EVIDENCE_DIR", tmp_path / "ev")
    monkeypatch.setattr(h, "DETERMINISM_FILE", tmp_path / "ev" / "d.txt")
    msg = h.preflight()
    assert msg and "FROZEN" in msg
    assert h.full() == 2
    assert h.determinism() == 2
    assert not (tmp_path / "r.csv").exists() and not (tmp_path / "ev").exists()


CM, OTHER = "c" * 40, "d" * 40


def _det(rep="True", commit=CM, done="True"):
    return (f"A1 check\nrun 0: {{}}\nresult: True\nreproducible: {rep}\ncompleted: {done}\n"
            f"commit: {commit}\n")


def test_determinism_gate():
    same, differ = (lambda a, b: True), (lambda a, b: False)
    assert h.determinism_problem(_det(), CM, differ) is None  # recorded at the freeze commit
    assert h.determinism_problem(_det(commit=OTHER), CM, same) is None  # code identical
    assert "missing" in h.determinism_problem(None, CM, same)
    # The registration reports a D0 that differs (seeds become labels); it is not a refusal.
    assert h.determinism_problem(_det(rep="False"), CM, same) is None
    # A D0 where a run crashed compared nothing, so it does not count as recorded.
    assert "crashed" in h.determinism_problem(_det(rep="False", done="False"), CM, same)
    assert h.determinism_problem(_det().replace("completed: True\n", ""), CM, same)
    assert h.determinism_problem(_det().replace("reproducible: True\n", ""), CM, same)
    assert h.determinism_problem(_det(commit=OTHER), CM, differ)  # code changed since D0
    assert h.determinism_problem(_det(commit="abc"), CM, same)  # malformed commit
    assert h.determinism_problem(_det().replace(f"commit: {CM}\n", ""), CM, same)  # no commit
    assert h.determinism_problem(_det() + f"commit: {OTHER}\n", CM, same)  # two commits
    assert h.determinism_problem(_det(rep="True") + "reproducible: False\n", CM, same)


SPAN = "## Question\nWhat?\n\n## Kill criteria\n- K1\n"


def _reg(header="# A1: x\n\nStatus: draft\n", span=SPAN, tail="", nl="\n"):
    return (header + span + "\n## Post-freeze record\n" + tail).replace("\n", nl)


def test_registration_hash_normalisation_and_scope():
    base = h.registration_hash(_reg())
    assert len(base) == 64
    assert h.registration_hash(_reg(nl="\r\n")) == base
    assert h.registration_hash(_reg(span="## Question  \nWhat?\t\n\n## Kill criteria\n- K1\n\n\n")
                               ) == base
    assert h.registration_hash(_reg(header="# other\n\nFrozen on: today\n")) == base
    assert h.registration_hash(_reg(tail="2026-12-05 amendment: x\n")) == base
    assert h.registration_hash(_reg(header="# A1\n\nRegistration sha256: " + "a" * 64 + "\n")
                               ) == base
    for i, ch in enumerate(SPAN):
        if ch != "\n":
            changed = SPAN[:i] + ("Z" if ch != "Z" else "Y") + SPAN[i + 1:]
            assert h.registration_hash(_reg(span=changed)) != base, i
    assert h.registration_hash(_reg(span=SPAN + "- K2\n")) != base
    assert h.registered_span("no headings") == ""


def test_registration_hash_problem():
    def signed(value=None, **kw):
        value = value or h.registration_hash(_reg(**kw))
        return _reg(header=f"# A1: x\n\nRegistration sha256: {value}\n", **kw)

    assert h.registration_hash_problem(signed()) is None
    assert h.registration_hash_problem(signed(tail="2026-12-05 results\n")) is None
    assert h.registration_hash_problem(_reg()) is not None  # missing
    for bad in ("abc", "A" * 64, "a" * 63, "a" * 64):
        assert h.registration_hash_problem(signed(bad)) is not None, bad
    assert "edited after the freeze" in h.registration_hash_problem(
        signed().replace("- K1", "- K1 (relaxed)"))


def test_draft_registration_has_one_post_freeze_heading():
    text = h.PREREG.read_text(encoding="utf-8")
    assert text.splitlines().count(h.POST_FREEZE_HEADING) == 1
    assert h.registered_span(text).startswith("## ")
    assert h.registration_hash(text) == h.registration_hash(text + "\n2026-12-09 note\n")
    tmpl = (Path(__file__).resolve().parents[1] / "experiments"
            / "TEMPLATE_preregistration.md").read_text(encoding="utf-8")
    assert tmpl.splitlines().count(h.POST_FREEZE_HEADING) == 1


def test_l_star_needs_every_level_below():
    by_level = {1: [h.WIN] * 50, 2: [h.LOSS] * 50, 3: [h.WIN] * 50}
    assert h.l_star(by_level) == 1
    assert h.l_star({2: [h.WIN] * 50}) == 0
