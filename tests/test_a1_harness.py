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


def test_freeze_gate_and_hashes():
    text = h.PREREG.read_text(encoding="utf-8")
    assert not h.title_is_frozen(text)
    assert h.title_is_frozen("# A1: x. PRE-REGISTRATION (FROZEN)\nbody")
    assert h.frozen_map_hashes(text) == {}
    hx = "a" * 64
    sample = (
        f"## Map pool\n\n- Simple64, x\n  file hash {hx}.\n"
        "- AcropolisLE, y\n  TBD\n\n## Next\n"
    )
    assert h.frozen_map_hashes(sample) == {"Simple64": hx}


def test_full_refuses_today(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "RESULTS_CSV", tmp_path / "r.csv")
    msg = h.preflight()
    assert msg and "FROZEN" in msg
    assert h.full() == 2
    assert not (tmp_path / "r.csv").exists()


def test_l_star_needs_every_level_below():
    by_level = {1: [h.WIN] * 50, 2: [h.LOSS] * 50, 3: [h.WIN] * 50}
    assert h.l_star(by_level) == 1
    assert h.l_star({2: [h.WIN] * 50}) == 0
