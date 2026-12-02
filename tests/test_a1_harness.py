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
    a = {"result": h.WIN, "game_length_s": 1.0, "start_pos": (3.0, 4.0),
         "enemy_start_pos": [(1.0, 2.0)]}
    assert h.compare_determinism(a, dict(a))["reproducible"]
    own = h.compare_determinism(a, {**a, "start_pos": (5.0, 6.0)})
    assert not own["reproducible"] and not own["start_pos"] and own["enemy_start_pos"]
    enemy = h.compare_determinism(a, {**a, "enemy_start_pos": [(9.0, 9.0)]})
    assert not enemy["reproducible"] and not enemy["enemy_start_pos"] and enemy["start_pos"]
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
REASON = "harness failure: the SC2 process was killed"


def _restart():
    return h.full(restart=True, reason=REASON)


def _det(rep="True", commit=CM, done="True", ping="9"):
    ping_line = f"sc2_ping_build: {ping}\n" if ping else ""
    return (f"A1 check\nrun 0: {{}}\nresult: True\nreproducible: {rep}\ncompleted: {done}\n"
            f"{ping_line}commit: {commit}\n")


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
    assert "ping" in h.determinism_problem(_det(ping=""), CM, same)  # no ping build recorded
    assert h.determinism_problem(_det() + "sc2_ping_build: 10\n", CM, same)  # two of them
    assert h.d0_ping_build(_det()) == "9" and h.d0_ping_build(_det(ping="")) == ""
    assert h.d0_ping_build(None) == "" and h.d0_ping_build("run 0: sc2_ping_build: 3\n") == ""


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


FLAT = [g for _, games in h.batch_stages() for g in games]
HERE_META = {"sc2_base_build": "Base1", "burnysc2_version": "7", "bot_commit": CM}


def _demo(n, bad_at=-1, level_result=None):
    """First n planned games as CSV-style rows; controls behave, levels win unless told."""
    out = []
    for i, g in enumerate(FLAT[:n]):
        res = h.LOSS if g.kind == "C1" else h.WIN
        if g.kind == "eval" and level_result:
            res = level_result
        if i == bad_at:
            res = h.WIN if res == h.LOSS else h.LOSS
        out.append({**{c: "" for c in h.CSV_FIELDS}, "kind": g.kind, "seed": str(g.seed),
                    "map": g.map_name, "level": str(g.level), "result": res, "crash": "0",
                    "sc2_base_build": "Base1", "sc2_ping_build": "9", "burnysc2_version": "7",
                    "bot_commit": CM})
    return out


def _split(rows, same=lambda a, b: False, meta=HERE_META):
    return h.restart_split(rows, meta, same)


def test_stage_order_is_controls_then_levels():
    assert [n for n, _ in h.batch_stages()] == ["C1", "C1b"] + [f"L{i}" for i in range(1, 8)]
    assert len(FLAT) == 5 + 3 + 350


def test_restart_nothing_complete():
    for n in (0, 3):
        assert _split(_demo(n)) == ([], "C1", None)


def test_restart_c1_complete_c1b_partial():
    kept, nxt, why = _split(_demo(7))
    assert why is None and nxt == "C1b" and kept == _demo(5)


def test_restart_two_levels_complete_third_partial():
    rows = _demo(8 + 100 + 13)
    kept, nxt, why = _split(rows)
    assert why is None and nxt == "L3"
    assert kept == _demo(8 + 100) and [r["kind"] for r in kept].count("eval") == 100


def test_restart_on_a_stage_boundary_drops_nothing():
    for n, stage in ((5, "C1b"), (8, "L1"), (58, "L2")):
        kept, nxt, why = _split(_demo(n))
        assert why is None and nxt == stage and kept == _demo(n)


def _refused(rows, **kw):
    kept, nxt, why = _split(rows, **kw)
    assert kept == [] and nxt is None and why
    return why


def test_restart_refuses_rows_that_do_not_match_the_plan():
    assert "does not match" in _refused(list(reversed(_demo(58))))
    assert "duplicate" in _refused(_demo(8) + _demo(8)[:1])
    assert "does not match" in _refused([{**_demo(1)[0], "seed": "9999"}])
    assert "does not match" in _refused(_demo(8)[:7] + _demo(60)[8:])  # a game missing
    assert "unreadable" in _refused([{**_demo(1)[0], "seed": ""}])
    # a row of a later stage after an incomplete stage
    assert _refused(_demo(3) + _demo(10)[8:9])
    assert "only" in _refused(_demo(len(FLAT)) + _demo(1))


def test_restart_refuses_void_controls_and_finished_batches():
    assert "void" in _refused(_demo(8, bad_at=2))  # a win in C1
    assert "void" in _refused(_demo(8, bad_at=6))  # a loss in C1b
    assert "early stop" in _refused(_demo(58, level_result=h.LOSS))
    assert "finished" in _refused(_demo(len(FLAT)))


def test_restart_refuses_version_and_code_disagreements():
    assert "burnysc2_version" in _refused([{**r, "burnysc2_version": "8"} for r in _demo(8)])
    assert "sc2_base_build" in _refused([{**r, "sc2_base_build": "Base2"} for r in _demo(8)])
    mixed = _demo(8)
    mixed[1]["sc2_ping_build"] = "10"
    assert "sc2_ping_build" in _refused(mixed)
    other = [{**r, "bot_commit": OTHER} for r in _demo(8)]
    assert "bots/ or harness differ" in _refused(other)
    assert _split(other, same=lambda a, b: True)[2] is None  # identical code: accepted
    # a stage that will be replayed is not checked
    assert _split([{**r, "burnysc2_version": "8"} for r in _demo(3)])[2] is None


def test_restart_count_counts_log_lines():
    assert h.restart_count(None) == 0 and h.restart_count("") == 0
    assert h.restart_count("a\n\nb\n") == 2


def _fake_play(played, ping=lambda g: "9", result=None):
    """A stand-in for play_one: C1b wins, everything else loses, one ping build per game."""

    def fake_play(g, cls, meta, map_path, opp=None):
        played.append((g.kind, g.seed))
        res = result(g) if result else (h.WIN if g.kind == "C1b" else h.LOSS)
        return {**{k: "" for k in h.CSV_FIELDS}, "kind": g.kind, "seed": g.seed,
                "map": g.map_name, "level": g.level, "result": res,
                "crash": int(res == h.CRASH), "sc2_ping_build": ping(g), **meta}

    return fake_play


def _gates_open(monkeypatch, tmp_path):
    monkeypatch.setattr(h, "RESULTS_CSV", tmp_path / "r.csv")
    monkeypatch.setattr(h, "EVIDENCE_DIR", tmp_path / "ev")
    monkeypatch.setattr(h, "RESTART_LOG", tmp_path / "ev" / "log.txt")
    monkeypatch.setattr(h, "DETERMINISM_FILE", tmp_path / "ev" / "d.txt")
    monkeypatch.setattr(h, "preflight", lambda *a, **k: None)
    monkeypatch.setattr(h, "determinism_problem", lambda *a, **k: None)
    monkeypatch.setattr(h, "d0_ping_build", lambda text: "9")
    monkeypatch.setattr(h, "_setup", lambda require_title: (None, None, HERE_META, {}))


def test_full_restart_refusals_move_nothing(tmp_path, monkeypatch, capsys):
    _gates_open(monkeypatch, tmp_path)
    csv_path = tmp_path / "r.csv"
    assert _restart() == 2 and "needs a partial" in capsys.readouterr().out
    csv_path.write_text("kind,seed\nC1,1350\n", encoding="utf-8")
    assert h.full() == 2 and "--full --restart" in capsys.readouterr().out
    before = csv_path.read_text(encoding="utf-8")
    assert _restart() == 2  # a one-column row cannot be matched to the plan
    assert csv_path.read_text(encoding="utf-8") == before
    assert not (tmp_path / "ev").exists()


def test_full_restart_keeps_stages_moves_partial_and_logs(tmp_path, monkeypatch, capsys):
    import csv

    _gates_open(monkeypatch, tmp_path)
    monkeypatch.setattr(h, "_setup", lambda require_title: (
        None, None, HERE_META, {"Simple64": None, "AcropolisLE": None}))
    monkeypatch.setattr(h, "make_bots", lambda: (object, object))
    monkeypatch.setattr(h, "same_code", lambda a, b: False)
    played = []
    monkeypatch.setattr(h, "play_one", _fake_play(played))
    partial = [{**{k: "" for k in h.CSV_FIELDS}, **r} for r in _demo(7)]
    with (tmp_path / "r.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=h.CSV_FIELDS)
        w.writeheader()
        w.writerows(partial)
    assert _restart() == 0
    # C1 was kept; C1b and level 1 were played; level 1 all losses stops the batch early.
    assert played[0] == ("C1b", 1355) and ("C1", 1350) not in played
    assert len(played) == 3 + 50
    moved = tmp_path / "ev" / "a1_partial_1.csv"
    assert len(moved.read_text(encoding="utf-8").splitlines()) == 1 + 7
    log = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8").splitlines()
    assert len(log) == 1 and "kept_rows=5" in log[0] and "replayed_stage=C1b" in log[0]
    with (tmp_path / "r.csv").open(newline="", encoding="utf-8") as fh:
        new = list(csv.DictReader(fh))
    assert [r["seed"] for r in new[:5]] == ["1350", "1351", "1352", "1353", "1354"]
    assert len(new) == 5 + 3 + 50
    assert "restarts: 1" in capsys.readouterr().out
    # the early-stopped batch is finished: a second restart refuses and moves nothing
    assert _restart() == 2  # level 1 early-stopped: finished, nothing to restart
    assert not (tmp_path / "ev" / "a1_partial_2.csv").exists()


def _restartable(tmp_path, monkeypatch, n_rows=7):
    """Gates open, a mocked game, and a partial results file of the first n planned games."""
    import csv

    _gates_open(monkeypatch, tmp_path)
    monkeypatch.setattr(h, "_setup", lambda require_title: (
        None, None, HERE_META, {"Simple64": None, "AcropolisLE": None}))
    monkeypatch.setattr(h, "make_bots", lambda: (object, object))
    played = []
    monkeypatch.setattr(h, "play_one", _fake_play(played))
    partial = [{**{k: "" for k in h.CSV_FIELDS}, **r} for r in _demo(n_rows)]
    with (tmp_path / "r.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=h.CSV_FIELDS)
        w.writeheader()
        w.writerows(partial)
    return played


def _rows(path):
    import csv

    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def test_restart_survives_an_unwritable_log_and_retries(tmp_path, monkeypatch, capsys):
    played = _restartable(tmp_path, monkeypatch)
    monkeypatch.setattr(h, "RESTART_LOG", tmp_path / "ev" / "missing_dir" / "log.txt")
    before = (tmp_path / "r.csv").read_bytes()
    assert _restart() == 2 and "could not be recorded" in capsys.readouterr().out
    # Nothing moved: the active file is the partial file, no archive, no game played.
    assert (tmp_path / "r.csv").read_bytes() == before and played == []
    assert not list((tmp_path / "ev").glob("a1_partial_*.csv"))
    (tmp_path / "ev" / "missing_dir").mkdir()
    assert _restart() == 0
    assert played[0] == ("C1b", 1355) and ("C1", 1350) not in played  # same stages kept
    assert (tmp_path / "ev" / "a1_partial_1.csv").read_bytes() == before
    assert len(_rows(tmp_path / "r.csv")) == 5 + 3 + 50
    log = (tmp_path / "ev" / "missing_dir" / "log.txt").read_text(encoding="utf-8")
    assert h.restart_count(log) == 1


def test_restart_interrupted_while_writing_back_keeps_the_partial_file(tmp_path, monkeypatch):
    played = _restartable(tmp_path, monkeypatch)
    before = (tmp_path / "r.csv").read_bytes()
    real_replace, calls = h.os.replace, []

    def flaky(src, dst):
        calls.append(src)
        if len(calls) == 1:
            raise OSError("interrupted")
        return real_replace(src, dst)

    monkeypatch.setattr(h.os, "replace", flaky)
    assert _restart() == 2
    # The active file still holds every row, completed stages included; nothing was played.
    assert (tmp_path / "r.csv").read_bytes() == before and played == []
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == ""
    assert _restart() == 0
    # The retry reused the archive the failed attempt left, and counted one restart.
    assert [p.name for p in (tmp_path / "ev").glob("a1_partial_*.csv")] == ["a1_partial_1.csv"]
    assert (tmp_path / "ev" / "a1_partial_1.csv").read_bytes() == before
    assert h.restart_count((tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")) == 1
    assert played[0] == ("C1b", 1355) and [r["seed"] for r in _rows(tmp_path / "r.csv")[:5]] == [
        "1350", "1351", "1352", "1353", "1354"]


def test_restart_log_failure_after_the_swap_keeps_the_archive_in_the_audit_trail(
        tmp_path, monkeypatch):
    played = _restartable(tmp_path, monkeypatch)
    before = (tmp_path / "r.csv").read_bytes()
    real_log, calls = h._log_restart, []

    def flaky(lf, line, offset):
        calls.append(line)
        if len(calls) == 1:
            raise OSError("disk full")
        return real_log(lf, line, offset)

    monkeypatch.setattr(h, "_log_restart", flaky)
    assert _restart() == 2
    # The swap went through: 5 kept rows are active, the 7 original rows are in archive 1,
    # the log has no entry yet, and the pending record remembers what is owed.
    assert len(_rows(tmp_path / "r.csv")) == 5 and played == []
    assert (tmp_path / "ev" / "a1_partial_1.csv").read_bytes() == before
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == ""
    assert (tmp_path / "ev" / h.PENDING_NAME).exists()
    assert _restart() == 0
    # The retry finished that same entry: one restart, naming the archive with all 7 rows.
    log = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8").splitlines()
    assert len(log) == 1 and "partial_file=a1_partial_1.csv" in log[0]
    assert "partial_rows=7" in log[0] and "kept_rows=5" in log[0]
    assert [p.name for p in (tmp_path / "ev").glob("a1_partial_*.csv")] == ["a1_partial_1.csv"]
    assert not (tmp_path / "ev" / h.PENDING_NAME).exists()
    assert played[0] == ("C1b", 1355) and len(_rows(tmp_path / "r.csv")) == 5 + 3 + 50


def _fail_log_after_swap(monkeypatch, write_prefix=False):
    """Make the first restart-log write fail, after the results file has been swapped."""
    real_log, calls = h._log_restart, []

    def flaky(lf, line, offset):
        calls.append(line)
        if len(calls) == 1:
            if write_prefix:  # part of the entry reaches the disk before the error
                lf.write(line[:25])
                lf.flush()
            raise OSError("disk full")
        return real_log(lf, line, offset)

    monkeypatch.setattr(h, "_log_restart", flaky)
    return calls


def test_pending_record_survives_a_transient_read_error(tmp_path, monkeypatch, capsys):
    played = _restartable(tmp_path, monkeypatch)
    before = (tmp_path / "r.csv").read_bytes()
    _fail_log_after_swap(monkeypatch)
    assert _restart() == 2  # swapped, log entry owed, pending record on disk
    pending = tmp_path / "ev" / h.PENDING_NAME
    saved = pending.read_bytes()
    real_read, reads = Path.read_text, []

    def locked_once(self, *a, **k):
        if self.name == h.PENDING_NAME:
            reads.append(self)
            if len(reads) == 1:
                raise PermissionError("locked by another process")
        return real_read(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", locked_once)
    capsys.readouterr()
    assert _restart() == 2 and "could not be recorded" in capsys.readouterr().out
    # The record was not readable, so it was left alone: nothing archived, logged or played.
    assert pending.read_bytes() == saved and played == []
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == ""
    assert [p.name for p in (tmp_path / "ev").glob("a1_partial_*.csv")] == ["a1_partial_1.csv"]
    assert _restart() == 0
    log = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8").splitlines()
    assert len(log) == 1 and "partial_file=a1_partial_1.csv" in log[0]
    assert "partial_rows=7" in log[0]  # the archive with all seven original rows, once
    assert (tmp_path / "ev" / "a1_partial_1.csv").read_bytes() == before
    assert not (tmp_path / "ev" / "a1_partial_2.csv").exists() and not pending.exists()


def test_partly_written_log_entry_is_repaired_on_retry(tmp_path, monkeypatch):
    import json

    _restartable(tmp_path, monkeypatch)
    (tmp_path / "ev").mkdir()
    (tmp_path / "ev" / "log.txt").write_bytes(b"an earlier restart entry\n")
    _fail_log_after_swap(monkeypatch, write_prefix=True)
    assert _restart() == 2
    saved = json.loads((tmp_path / "ev" / h.PENDING_NAME).read_text(encoding="utf-8"))["line"]
    torn = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")
    assert torn.startswith("an earlier restart entry\n") and not torn.endswith("\n")
    assert _restart() == 0
    log = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")
    # Exactly the earlier entry and the saved line: one timestamp, one head=, no torn prefix.
    assert log == "an earlier restart entry\n" + saved
    assert log.count("head=") == 1 and h.restart_count(log) == 2


def test_missing_and_incomplete_pending_records_are_absence(tmp_path):
    assert h._read_pending(tmp_path / "nope.json") is None
    (tmp_path / "half.json").write_text('{"line": "x', encoding="utf-8")
    assert h._read_pending(tmp_path / "half.json") is None
    (tmp_path / "short.json").write_text('{"line": "x"}', encoding="utf-8")
    assert h._read_pending(tmp_path / "short.json") is None


def test_per_map_table_shows_a_split_the_pooled_level_hides():
    rows = [{"kind": "eval", "level": "1", "map": m, "result": h.WIN if k < w else h.LOSS}
            for m, w in zip(h.MAPS, (25, 7)) for k in range(25)]
    rows += [{"kind": "eval", "level": 2, "map": m, "result": h.WIN if k < w else h.LOSS}
             for m, w in zip(h.MAPS, (20, 17)) for k in range(25)]
    rows += [{"kind": "C1", "level": 1, "map": "Simple64", "result": h.LOSS}]
    t1, t2 = h.per_map_table(rows)
    assert (t1["pooled"]["wins"], t1["pooled"]["games"]) == (32, 50)
    assert t1["pooled"]["lo"] > h.LSTAR_LOWER  # the level passes pooled
    assert t1["maps"]["AcropolisLE"]["wins"] == 7 and t1["maps"]["AcropolisLE"]["hi"] < 0.5
    assert t1["map_dependent"] and not t2["map_dependent"]
    lines = h.format_per_map([t1, t2], lstar=2)
    assert "pooled 32/50 [0.501, 0.759]" in lines[0] and "AcropolisLE 7/25" in lines[0]
    assert lines[0].endswith("MAP-DEPENDENT") and "MAP-DEPENDENT" not in lines[1]
    assert "rests on map-dependent levels [1]" in lines[2]
    assert len(h.format_per_map([t2], lstar=2)) == 1  # nothing flagged, no extra line
    assert h.per_map_table([]) == []


def test_pending_record_that_matches_nothing_refuses(tmp_path, monkeypatch, capsys):
    import json

    played = _restartable(tmp_path, monkeypatch)
    (tmp_path / "ev").mkdir()
    (tmp_path / "ev" / h.PENDING_NAME).write_text(json.dumps({
        "line": "x\n", "n": 1, "archive": "a1_partial_1.csv",
        "original_sha256": "0" * 64, "staged_sha256": "1" * 64, "log_offset": 0}),
        encoding="utf-8")
    before = (tmp_path / "r.csv").read_bytes()
    assert _restart() == 2 and "matches neither" in capsys.readouterr().out
    assert (tmp_path / "r.csv").read_bytes() == before and played == []


@pytest.mark.parametrize("restart", [False, True])
def test_empty_results_file_is_an_unstarted_batch(tmp_path, monkeypatch, capsys, restart):
    played = _restartable(tmp_path, monkeypatch)
    (tmp_path / "r.csv").write_bytes(b"")  # the run stopped before writing its header
    assert h.full(restart=restart, reason=REASON if restart else "") == 0
    assert "is empty" in capsys.readouterr().out
    assert played[0] == ("C1", 1350) and len(_rows(tmp_path / "r.csv")) == 5 + 3 + 50
    assert not (tmp_path / "ev").exists()  # no games were discarded: nothing archived or logged


def test_restart_refuses_a_file_with_other_columns(tmp_path, monkeypatch, capsys):
    _restartable(tmp_path, monkeypatch)
    text = (tmp_path / "r.csv").read_text(encoding="utf-8")
    (tmp_path / "r.csv").write_text(text.replace("kind,", "kind,extra,", 1), encoding="utf-8")
    assert _restart() == 2 and "columns" in capsys.readouterr().out
    assert not (tmp_path / "ev").exists()


def test_full_restart_refuses_while_gates_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "RESULTS_CSV", tmp_path / "r.csv")
    (tmp_path / "r.csv").write_text("x\n", encoding="utf-8")
    assert _restart() == 2  # the draft is not frozen: preflight refuses first
    assert (tmp_path / "r.csv").read_text(encoding="utf-8") == "x\n"


def test_l_star_needs_every_level_below():
    by_level = {1: [h.WIN] * 50, 2: [h.LOSS] * 50, 3: [h.WIN] * 50}
    assert h.l_star(by_level) == 1
    assert h.l_star({2: [h.WIN] * 50}) == 0


# ---------------------------------------------------------------- fix 1: restart accounting


def test_reason_rules():
    assert h.reason_problem("harness failure x") is None
    assert h.reason_problem("  0123456789  ") is None
    for bad in (None, "", "   ", "too short", "   short   ", "line one\nline two is long",
                "long enough reason\r"):
        assert h.reason_problem(bad), bad
    assert h.clean_reason('  the "bad" thing ') == "the 'bad' thing"


def test_restart_line_has_discarded_counts_torn_rows_and_a_quoted_reason():
    discarded = [{"result": r} for r in
                 (h.WIN, h.WIN, h.LOSS, h.TIE, h.UNDECIDED, h.CRASH, h.CRASH, h.CRASH)]
    line = h.restart_line("T", "abc", 12, 5, "C1b", "a1_partial_1.csv", 1, discarded, 1,
                          'it said "boom" twice')
    fields = dict(f.split("=", 1) for f in line.split()[1:] if "=" in f and '"' not in f)
    assert fields["discarded_rows"] == "9" and fields["discarded_wins"] == "2"
    assert fields["discarded_losses"] == "1" and fields["discarded_ties"] == "1"
    assert fields["discarded_undecided"] == "1" and fields["discarded_crashes"] == "3"
    assert fields["discarded_stage"] == "C1b" and fields["torn_rows"] == "1"
    assert fields["partial_rows"] == "12" and fields["kept_rows"] == "5"
    assert line.endswith("reason=\"it said 'boom' twice\"\n") and line.count("\n") == 1


def test_log_line_written_by_a_restart_has_the_discarded_win_count_and_reason(
        tmp_path, monkeypatch):
    _restartable(tmp_path, monkeypatch)  # C1 complete, two C1b wins in the partial file
    assert h.full(restart=True, reason='C1b "game 3" hung the client') == 0
    (line,) = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8").splitlines()
    assert "discarded_wins=2" in line and "discarded_losses=0" in line
    assert "discarded_rows=2" in line and "torn_rows=0" in line and "discarded_stage=C1b" in line
    assert line.endswith("reason=\"C1b 'game 3' hung the client\"")


@pytest.mark.parametrize("reason", ["", "short", "a valid long reason\nsecond line", None])
def test_restart_without_a_usable_reason_refuses_and_changes_nothing(
        tmp_path, monkeypatch, capsys, reason):
    played = _restartable(tmp_path, monkeypatch)
    before = (tmp_path / "r.csv").read_bytes()
    assert h.full(restart=True, reason=reason) == 2
    assert "--reason" in capsys.readouterr().out
    assert (tmp_path / "r.csv").read_bytes() == before and played == []
    assert not (tmp_path / "ev").exists()


def test_reason_without_restart_is_a_usage_error_and_restart_alone_refuses(
        monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["a1", "--full", "--reason", "a long enough reason"])
    with pytest.raises(SystemExit) as exc:
        h.main()
    assert exc.value.code == 2
    assert "--reason is only valid with --restart" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", ["a1", "--full", "--restart"])
    assert h.main() == 2
    assert "--reason" in capsys.readouterr().out


def test_fourth_restart_is_refused_and_moves_nothing(tmp_path, monkeypatch, capsys):
    played = _restartable(tmp_path, monkeypatch)
    (tmp_path / "ev").mkdir()
    (tmp_path / "ev" / "log.txt").write_text("e1\ne2\ne3\n", encoding="utf-8")
    before = (tmp_path / "r.csv").read_bytes()
    assert h.MAX_BATCH_RESTARTS == 3
    assert _restart() == 2
    assert "Post-freeze record" in capsys.readouterr().out
    assert (tmp_path / "r.csv").read_bytes() == before and played == []
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == "e1\ne2\ne3\n"
    assert not list((tmp_path / "ev").glob("a1_partial_*.csv"))
    assert not (tmp_path / "ev" / h.PENDING_NAME).exists()


def test_third_restart_is_allowed(tmp_path, monkeypatch):
    _restartable(tmp_path, monkeypatch)
    (tmp_path / "ev").mkdir()
    (tmp_path / "ev" / "log.txt").write_text("e1\ne2\n", encoding="utf-8")
    assert _restart() == 0
    assert h.restart_count((tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")) == 3


def test_finishing_a_pending_entry_at_the_cap_is_not_a_new_restart(tmp_path, monkeypatch):
    played = _restartable(tmp_path, monkeypatch)
    (tmp_path / "ev").mkdir()
    (tmp_path / "ev" / "log.txt").write_text("e1\ne2\n", encoding="utf-8")
    _fail_log_after_swap(monkeypatch)
    assert _restart() == 2  # the third restart: swapped, log owed
    assert (tmp_path / "ev" / h.PENDING_NAME).exists() and played == []
    assert _restart() == 0  # finishes that entry, is not blocked
    log = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")
    assert h.restart_count(log) == 3 and "discarded_wins=2" in log.splitlines()[2]
    assert not (tmp_path / "ev" / h.PENDING_NAME).exists() and played[0] == ("C1b", 1355)


def test_pending_entry_already_in_a_full_log_is_finished_without_a_second_line(
        tmp_path, monkeypatch):
    import json

    _restartable(tmp_path, monkeypatch)
    (tmp_path / "ev").mkdir()
    (tmp_path / "ev" / "log.txt").write_text("e1\ne2\n", encoding="utf-8")
    _fail_log_after_swap(monkeypatch)
    assert _restart() == 2
    saved = json.loads((tmp_path / "ev" / h.PENDING_NAME).read_text(encoding="utf-8"))["line"]
    with (tmp_path / "ev" / "log.txt").open("a", encoding="utf-8") as fh:
        fh.write(saved)  # the entry reached the log; only the pending record was left behind
    assert _restart() == 0
    log = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")
    assert log == "e1\ne2\n" + saved and not (tmp_path / "ev" / h.PENDING_NAME).exists()


def test_end_report_prints_every_restart_line(tmp_path, monkeypatch, capsys):
    _restartable(tmp_path, monkeypatch)
    assert _restart() == 0
    out = capsys.readouterr().out
    assert "restarts: 1" in out and "restart log: " in out
    assert "discarded_wins=2" in out and REASON in out
    assert h.restart_lines(None) == [] and h.restart_lines("a\n\n b \n") == ["a", "b"]


# ------------------------------------------------------------- fix 2: row validation


def _without(row, col):
    return {k: v for k, v in row.items() if k != col}


BAD_ROWS = {
    "garbage": lambda r: {**r, "result": "garbage"},
    "none result": lambda r: {**r, "result": None},
    "missing column": lambda r: _without(r, "bot_commit"),
    "none cell": lambda r: {**r, "map": None},
    "extra cells": lambda r: {**r, None: ["x"]},
}


@pytest.mark.parametrize("name", list(BAD_ROWS))
def test_invalid_row_in_the_middle_refuses_and_is_named(name):
    rows = _demo(58)
    rows[20] = BAD_ROWS[name](rows[20])
    why = _refused(rows)
    assert "row 21 is invalid" in why


def test_crash_column_must_agree_with_the_result():
    rows = _demo(58)
    rows[3] = {**rows[3], "crash": "1"}
    assert "crash column" in _refused(rows)
    rows = _demo(58)
    rows[9] = {**rows[9], "result": h.CRASH, "crash": "0"}
    assert "crash column" in _refused(rows)
    rows[9] = {**rows[9], "crash": "1"}
    assert "row 10" not in (_split(rows)[2] or "")  # a consistent crash row is valid


@pytest.mark.parametrize("name", ["garbage", "none result", "missing column", "none cell",
                                  "extra cells"])
def test_torn_last_row_is_dropped_and_its_stage_replayed(name):
    rows = _demo(58)  # level 1 complete
    rows[-1] = BAD_ROWS[name](rows[-1])
    assert h.is_torn(rows[-1])
    usable, torn = h.drop_torn_last(rows)
    assert torn == 1 and len(usable) == 57 and usable == _demo(57)
    kept, nxt, why = _split(usable)
    assert why is None and nxt == "L1" and kept == _demo(8)
    assert _refused(rows)  # handed to restart_split undropped, it refuses


def test_drop_torn_last_leaves_good_rows_and_an_inconsistent_crash_column_alone():
    rows = _demo(58)
    assert h.drop_torn_last(rows) == (rows, 0) and h.drop_torn_last([]) == ([], 0)
    rows[-1] = {**rows[-1], "crash": "1"}  # complete but inconsistent: refused, not torn
    assert h.drop_torn_last(rows)[1] == 0 and "row 58 is invalid" in _refused(rows)


def test_full_restart_with_a_torn_last_line_replays_the_stage_and_logs_it(
        tmp_path, monkeypatch):
    import csv

    played = _restartable(tmp_path, monkeypatch, n_rows=57)
    with (tmp_path / "r.csv").open("a", newline="", encoding="utf-8") as fh:
        fh.write("eval,1049,Simple64\n")  # the 58th game's row was cut short
    assert _restart() == 0
    assert played[0] == ("eval", 1000) and ("C1b", 1355) not in played  # L1 replayed in full
    (line,) = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8").splitlines()
    assert "torn_rows=1" in line and "partial_rows=58" in line and "kept_rows=8" in line
    assert "discarded_rows=50" in line and "discarded_wins=49" in line
    assert "replayed_stage=L1" in line
    with (tmp_path / "ev" / "a1_partial_1.csv").open(newline="", encoding="utf-8") as fh:
        assert len(list(csv.reader(fh))) == 1 + 58  # the archive keeps the torn line too


# ------------------------------------------------------ fix 3: game version and ping build


def _frozen_text(version):
    return (f"## Frozen values\n\n- Commit at freeze: {CM}\n"
            f"- StarCraft II game version: {version}\n- Simple64 sha256: {'a' * 64}\n\n## Next\n")


def test_frozen_game_version_parse_missing_malformed_mismatch_match():
    assert h.frozen_game_version(_frozen_text("Base91115")) == "Base91115"
    assert h.game_version_problem(_frozen_text("Base91115"), "Base91115") is None
    assert "differs" in h.game_version_problem(_frozen_text("Base91115"), "Base91116")
    assert "differs" in h.game_version_problem(_frozen_text("Base91115"), "")
    for bad in ("TBD-AT-FREEZE", "5.0", "base91115", "Base", "Base91115 extra", "91115", ""):
        assert h.frozen_game_version(_frozen_text(bad)) == "", bad
        assert "missing or malformed" in h.game_version_problem(_frozen_text(bad), "Base91115")
    no_line = "## Frozen values\n\n- Commit at freeze: x\n\n## Next\n"
    assert "missing or malformed" in h.game_version_problem(no_line, "Base1")
    outside = "- StarCraft II game version: Base1\n## Frozen values\n- x\n"
    assert h.frozen_game_version(outside) == ""  # only the Frozen values section counts


def _fake_install(tmp_path, build):
    import hashlib

    root = tmp_path / "sc2"
    (root / "Versions" / build).mkdir(parents=True)
    (root / "maps").mkdir()
    hashes = {}
    for name in h.MAPS:
        data = name.encode()
        (root / "maps" / f"{name}.SC2Map").write_bytes(data)
        hashes[name] = hashlib.sha256(data).hexdigest()
    return root, hashes


def test_preflight_enforces_the_frozen_game_version(tmp_path, monkeypatch):
    root, hashes = _fake_install(tmp_path, "Base200")
    monkeypatch.setattr(h, "sc2_root", lambda: root)

    def prereg(version_line):
        text = (f"## Frozen values\n\n- Commit at freeze: {CM}\n{version_line}"
                f"- Simple64 sha256: {hashes['Simple64']}\n"
                f"- AcropolisLE sha256: {hashes['AcropolisLE']}\n\n## Next\n")
        (tmp_path / "prereg.md").write_text(text, encoding="utf-8")
        monkeypatch.setattr(h, "PREREG", tmp_path / "prereg.md")

    prereg("- StarCraft II game version: Base199\n")
    assert "installed StarCraft II build Base200 differs from frozen Base199" in (
        h.preflight(require_frozen_title=False))
    prereg("")
    assert "missing or malformed" in h.preflight(require_frozen_title=False)
    prereg("- StarCraft II game version: 5.0\n")
    assert "missing or malformed" in h.preflight(require_frozen_title=False)
    prereg("- StarCraft II game version: Base200\n")  # passes the version check
    assert "StarCraft II build" not in (h.preflight(require_frozen_title=False) or "")


def test_ping_build_comparison():
    assert h.ping_build_problem("9", None, "9") is None
    assert h.ping_build_problem("9", None, 9) is None
    assert "first game" in h.ping_build_problem("9", None, "8")
    assert "first game" in h.ping_build_problem("", None, "8")
    assert h.ping_build_problem("9", "9", "9") is None
    assert "differs from the first game's 9" in h.ping_build_problem("9", "9", "10")
    assert h.ping_build_problem("9", "9", "", crashed=True) is None
    assert h.ping_build_problem("9", None, "", crashed=True) is None
    assert "no sc2_ping_build" in h.ping_build_problem("9", "9", "")


def test_full_aborts_when_the_first_game_differs_from_d0(tmp_path, monkeypatch, capsys):
    played = []
    _gates_open(monkeypatch, tmp_path)
    monkeypatch.setattr(h, "_setup", lambda require_title: (
        None, None, HERE_META, {"Simple64": None, "AcropolisLE": None}))
    monkeypatch.setattr(h, "make_bots", lambda: (object, object))
    monkeypatch.setattr(h, "play_one", _fake_play(played, ping=lambda g: "8"))
    assert h.full() == 5
    assert "first game's ping build 8 differs from D0's 9" in capsys.readouterr().out
    assert played == [("C1", 1350)]  # nothing after the offending game
    assert [r["seed"] for r in _rows(tmp_path / "r.csv")] == ["1350"]  # left for --restart


def test_full_aborts_mid_batch_and_leaves_the_file_for_a_restart(tmp_path, monkeypatch, capsys):
    played = []
    _gates_open(monkeypatch, tmp_path)
    monkeypatch.setattr(h, "_setup", lambda require_title: (
        None, None, HERE_META, {"Simple64": None, "AcropolisLE": None}))
    monkeypatch.setattr(h, "make_bots", lambda: (object, object))
    monkeypatch.setattr(h, "same_code", lambda a, b: False)
    monkeypatch.setattr(h, "play_one", _fake_play(
        played, ping=lambda g: "10" if g.seed >= 1352 else "9"))
    assert h.full() == 5
    assert "differs from the first game's 9" in capsys.readouterr().out
    assert played == [("C1", 1350), ("C1", 1351), ("C1", 1352)]
    assert [r["seed"] for r in _rows(tmp_path / "r.csv")] == ["1350", "1351", "1352"]
    # The aborted stage is replayed in full by a restart (the ping builds now agree).
    played2 = []
    monkeypatch.setattr(h, "play_one", _fake_play(played2))
    assert _restart() == 0
    assert played2[0] == ("C1", 1350)
    (line,) = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8").splitlines()
    assert "discarded_rows=3" in line and "discarded_losses=3" in line


def test_a_crash_without_a_ping_build_does_not_abort(tmp_path, monkeypatch):
    played = []
    _gates_open(monkeypatch, tmp_path)
    monkeypatch.setattr(h, "_setup", lambda require_title: (
        None, None, HERE_META, {"Simple64": None, "AcropolisLE": None}))
    monkeypatch.setattr(h, "make_bots", lambda: (object, object))
    monkeypatch.setattr(h, "play_one", _fake_play(
        played, ping=lambda g: "" if g.seed == 1350 else "9",
        result=lambda g: h.CRASH if g.seed == 1350 else h.LOSS))
    assert h.full() == 3  # C1 has a crash, so the batch is void (K2), not a ping failure
    assert len(played) == 5


# ------------------------------------------------------------- fix 4: reporting and wording


def test_length_summary_median_and_wins_within_fifteen_minutes():
    def g(level, result, secs, kind="eval"):
        return {"kind": kind, "level": str(level), "map": "Simple64", "result": result,
                "game_length_s": secs}

    rows = [g(1, h.WIN, "300.0"), g(1, h.WIN, "900.0"), g(1, h.WIN, "900.2"),
            g(1, h.LOSS, "1200.0"), g(1, h.CRASH, "0.0"), g(2, h.WIN, "bad"),
            g(1, h.WIN, "5.0", kind="C1"), g(3, h.LOSS, "100.0")]
    t1, t2, t3 = h.length_summary(rows)
    assert t1["level"] == 1 and t1["games"] == 5 and t1["timed_games"] == 4
    assert t1["median_s"] == pytest.approx(900.1)
    assert t1["wins"] == 3 and t1["wins_within_15min"] == 2
    assert t2["median_s"] is None and t2["wins"] == 1 and t2["wins_within_15min"] == 0
    assert t3["median_s"] == 100.0 and t3["wins"] == 0
    lines = h.format_lengths([t1, t2])
    assert "median game length 900.1 s" in lines[0] and "wins within 15 min 2/3" in lines[0]
    assert "n/a" in lines[1]
    assert h.length_summary([]) == []
