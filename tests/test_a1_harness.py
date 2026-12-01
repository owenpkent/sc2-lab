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
        out.append({"kind": g.kind, "seed": str(g.seed), "map": g.map_name,
                    "level": str(g.level), "result": res, "sc2_base_build": "Base1",
                    "sc2_ping_build": "9", "burnysc2_version": "7", "bot_commit": CM})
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


def _gates_open(monkeypatch, tmp_path):
    monkeypatch.setattr(h, "RESULTS_CSV", tmp_path / "r.csv")
    monkeypatch.setattr(h, "EVIDENCE_DIR", tmp_path / "ev")
    monkeypatch.setattr(h, "RESTART_LOG", tmp_path / "ev" / "log.txt")
    monkeypatch.setattr(h, "DETERMINISM_FILE", tmp_path / "ev" / "d.txt")
    monkeypatch.setattr(h, "preflight", lambda *a, **k: None)
    monkeypatch.setattr(h, "determinism_problem", lambda *a, **k: None)
    monkeypatch.setattr(h, "_setup", lambda require_title: (None, None, HERE_META, {}))


def test_full_restart_refusals_move_nothing(tmp_path, monkeypatch, capsys):
    _gates_open(monkeypatch, tmp_path)
    csv_path = tmp_path / "r.csv"
    assert h.full(restart=True) == 2 and "needs a partial" in capsys.readouterr().out
    csv_path.write_text("kind,seed\nC1,1350\n", encoding="utf-8")
    assert h.full() == 2 and "--full --restart" in capsys.readouterr().out
    before = csv_path.read_text(encoding="utf-8")
    assert h.full(restart=True) == 2  # a one-column row cannot be matched to the plan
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

    def fake_play(g, cls, meta, map_path, opp=None):
        played.append((g.kind, g.seed))
        res = h.WIN if g.kind == "C1b" else h.LOSS
        return {**{k: "" for k in h.CSV_FIELDS}, "kind": g.kind, "seed": g.seed,
                "map": g.map_name, "level": g.level, "result": res, **meta}

    monkeypatch.setattr(h, "play_one", fake_play)
    partial = [{**{k: "" for k in h.CSV_FIELDS}, **r} for r in _demo(7)]
    with (tmp_path / "r.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=h.CSV_FIELDS)
        w.writeheader()
        w.writerows(partial)
    assert h.full(restart=True) == 0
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
    assert h.full(restart=True) == 2  # level 1 early-stopped: finished, nothing to restart
    assert not (tmp_path / "ev" / "a1_partial_2.csv").exists()


def _restartable(tmp_path, monkeypatch, n_rows=7):
    """Gates open, a mocked game, and a partial results file of the first n planned games."""
    import csv

    _gates_open(monkeypatch, tmp_path)
    monkeypatch.setattr(h, "_setup", lambda require_title: (
        None, None, HERE_META, {"Simple64": None, "AcropolisLE": None}))
    monkeypatch.setattr(h, "make_bots", lambda: (object, object))
    played = []

    def fake_play(g, cls, meta, map_path, opp=None):
        played.append((g.kind, g.seed))
        res = h.WIN if g.kind == "C1b" else h.LOSS
        return {**{k: "" for k in h.CSV_FIELDS}, "kind": g.kind, "seed": g.seed,
                "map": g.map_name, "level": g.level, "result": res, **meta}

    monkeypatch.setattr(h, "play_one", fake_play)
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
    assert h.full(restart=True) == 2 and "could not be recorded" in capsys.readouterr().out
    # Nothing moved: the active file is the partial file, no archive, no game played.
    assert (tmp_path / "r.csv").read_bytes() == before and played == []
    assert not list((tmp_path / "ev").glob("a1_partial_*.csv"))
    (tmp_path / "ev" / "missing_dir").mkdir()
    assert h.full(restart=True) == 0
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
    assert h.full(restart=True) == 2
    # The active file still holds every row, completed stages included; nothing was played.
    assert (tmp_path / "r.csv").read_bytes() == before and played == []
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == ""
    assert h.full(restart=True) == 0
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
    assert h.full(restart=True) == 2
    # The swap went through: 5 kept rows are active, the 7 original rows are in archive 1,
    # the log has no entry yet, and the pending record remembers what is owed.
    assert len(_rows(tmp_path / "r.csv")) == 5 and played == []
    assert (tmp_path / "ev" / "a1_partial_1.csv").read_bytes() == before
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == ""
    assert (tmp_path / "ev" / h.PENDING_NAME).exists()
    assert h.full(restart=True) == 0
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
    assert h.full(restart=True) == 2  # swapped, log entry owed, pending record on disk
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
    assert h.full(restart=True) == 2 and "could not be recorded" in capsys.readouterr().out
    # The record was not readable, so it was left alone: nothing archived, logged or played.
    assert pending.read_bytes() == saved and played == []
    assert (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8") == ""
    assert [p.name for p in (tmp_path / "ev").glob("a1_partial_*.csv")] == ["a1_partial_1.csv"]
    assert h.full(restart=True) == 0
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
    assert h.full(restart=True) == 2
    saved = json.loads((tmp_path / "ev" / h.PENDING_NAME).read_text(encoding="utf-8"))["line"]
    torn = (tmp_path / "ev" / "log.txt").read_text(encoding="utf-8")
    assert torn.startswith("an earlier restart entry\n") and not torn.endswith("\n")
    assert h.full(restart=True) == 0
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
    assert h.full(restart=True) == 2 and "matches neither" in capsys.readouterr().out
    assert (tmp_path / "r.csv").read_bytes() == before and played == []


@pytest.mark.parametrize("restart", [False, True])
def test_empty_results_file_is_an_unstarted_batch(tmp_path, monkeypatch, capsys, restart):
    played = _restartable(tmp_path, monkeypatch)
    (tmp_path / "r.csv").write_bytes(b"")  # the run stopped before writing its header
    assert h.full(restart=restart) == 0
    assert "is empty" in capsys.readouterr().out
    assert played[0] == ("C1", 1350) and len(_rows(tmp_path / "r.csv")) == 5 + 3 + 50
    assert not (tmp_path / "ev").exists()  # no games were discarded: nothing archived or logged


def test_restart_refuses_a_file_with_other_columns(tmp_path, monkeypatch, capsys):
    _restartable(tmp_path, monkeypatch)
    text = (tmp_path / "r.csv").read_text(encoding="utf-8")
    (tmp_path / "r.csv").write_text(text.replace("kind,", "kind,extra,", 1), encoding="utf-8")
    assert h.full(restart=True) == 2 and "columns" in capsys.readouterr().out
    assert not (tmp_path / "ev").exists()


def test_full_restart_refuses_while_gates_fail(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "RESULTS_CSV", tmp_path / "r.csv")
    (tmp_path / "r.csv").write_text("x\n", encoding="utf-8")
    assert h.full(restart=True) == 2  # the draft is not frozen: preflight refuses first
    assert (tmp_path / "r.csv").read_text(encoding="utf-8") == "x\n"


def test_l_star_needs_every_level_below():
    by_level = {1: [h.WIN] * 50, 2: [h.LOSS] * 50, 3: [h.WIN] * 50}
    assert h.l_star(by_level) == 1
    assert h.l_star({2: [h.WIN] * 50}) == 0
