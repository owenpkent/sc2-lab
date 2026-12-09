"""Tests for scripts/dev_batch.py. No game: fake worktrees hold a fake scripts/run_local.py."""
from __future__ import annotations

import csv
import importlib.util
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from bots.helpers import wilson_interval

_spec = importlib.util.spec_from_file_location(
    "dev_batch", Path(__file__).resolve().parents[1] / "scripts" / "dev_batch.py"
)
db = importlib.util.module_from_spec(_spec)
sys.modules["dev_batch"] = db
_spec.loader.exec_module(db)

FAKE = '''\
import argparse, os, random, sys, time
p = argparse.ArgumentParser()
p.add_argument("--seed", type=int)
p.add_argument("--flavor", default="")
a, _ = p.parse_known_args()
mode = os.environ.get("FAKE_MODE", "")
if os.environ.get("FAKE_PIDFILE"):
    open(os.environ["FAKE_PIDFILE"], "w").write(str(os.getpid()))
if mode == "sleep":
    time.sleep(60)
if mode == "silent":
    print("no result here")
    sys.exit(0)
if mode == "fail":
    sys.exit(3)
res = "Victory" if a.seed % 2 == 0 else "Defeat"
name = f"r_{random.random():.6f}_{os.environ.get('PYTHONHASHSEED', 'x')}"
if os.environ.get("FAKE_SUMMARY"):
    os.makedirs("replays", exist_ok=True)
    open(f"replays/{name}.summary.json", "w").write('{"end": {"t": 321.5}}')
print(f"result=Result.{res} replay=C:\\\\secret\\\\dir/{name}.SC2Replay")
'''


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                   cwd=cwd, check=True, capture_output=True)


def make_wt(root: Path, name: str, extra: str = "") -> Path:
    wt = root / name
    (wt / "scripts").mkdir(parents=True)
    (wt / "scripts" / "run_local.py").write_text(FAKE + extra, encoding="utf-8")
    git(wt, "init", "-q")
    git(wt, "add", ".")
    git(wt, "commit", "-q", "-m", "x")
    return wt


@pytest.fixture
def env(tmp_path, monkeypatch):
    sc2 = tmp_path / "sc2"
    (sc2 / "Versions" / "Base123").mkdir(parents=True)
    (sc2 / "Versions" / "Base99").mkdir()
    monkeypatch.setenv("SC2PATH", str(sc2))
    monkeypatch.delenv("FAKE_MODE", raising=False)
    monkeypatch.delenv("FAKE_PIDFILE", raising=False)
    return tmp_path


def run(env_dir, *extra, wts=None, name="b", seeds="800-803"):
    wts = wts or {"a": make_wt(env_dir, "wa", "# a\n"), "b": make_wt(env_dir, "wb", "# b\n")}
    out = env_dir / "out.csv"
    argv = ["run", "--name", name, "--seeds", seeds, "--out", str(out), "--timeout", "30"]
    for label, wt in wts.items():
        argv += ["--arm", f"{label}={wt}"]
    return db.main(argv + list(extra)), out, wts


def rows(out):
    with out.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_parse_seeds_and_dev_rule():
    assert db.parse_seeds("801-803,815,802") == [801, 802, 803, 815]
    assert db.parse_seeds("801-820") == list(range(801, 821))
    assert db.parse_seeds("1350") == [1350] and db.parse_seeds("2186") == [2186]
    for bad in ("1000", "1349", "1", "999", "5-1", "x", "1200-1300"):
        with pytest.raises(db.Abstain):
            db.parse_seeds(bad)
    with pytest.raises(db.Abstain, match="SETUP.md"):
        db.parse_seeds("1000")


def test_reserved_seed_exit_code(env, capsys):
    code, out, _ = run(env, seeds="999")
    assert code == 2 and not out.exists()
    assert "SETUP.md" in capsys.readouterr().err


def test_plan_order_rotation():
    order = db.plan_order(["a", "b", "c"], [5, 6, 7, 8])
    assert order[:3] == [(5, "a"), (5, "b"), (5, "c")]
    assert [x[1] for x in order[3:6]] == ["b", "c", "a"]
    assert [x[1] for x in order[6:9]] == ["c", "a", "b"]
    assert [x[1] for x in order[9:12]] == ["a", "b", "c"]
    assert [x[0] for x in order] == sorted(x[0] for x in order)


def test_plan_id_changes():
    cfg = {"bot": "v5", "map": "m", "race": "r", "difficulty": "d", "build": "b",
           "timeout": 9, "pinned": 1, "wsl": 0}
    arms = [{"label": "a", "commit": "c1", "extra": ""}]
    base = db.plan_id(arms, [1], cfg)
    assert db.plan_id(arms, [1], cfg) == base and len(base) == 12
    assert db.plan_id([{"label": "a", "commit": "c2", "extra": ""}], [1], cfg) != base
    assert db.plan_id([{"label": "a", "commit": "c1", "extra": "--x"}], [1], cfg) != base
    assert db.plan_id(arms, [1], {**cfg, "pinned": 0}) != base
    assert db.plan_id(arms, [1], {**cfg, "wsl": 1}) != base


def test_full_run_rows(env, capsys):
    code, out, _ = run(env)
    assert code == 0
    rs = rows(out)
    assert list(rs[0]) == db.COLUMNS
    assert len(rs) == 8
    assert [(r["seed"], r["arm"]) for r in rs[:4]] == [
        ("800", "a"), ("800", "b"), ("801", "b"), ("801", "a")]
    assert all(r["game_version"] == "Base123" and r["pinned"] == "1" for r in rs)
    assert {r["result"] for r in rs if int(r["seed"]) % 2 == 0} == {"Victory"}
    assert {r["result"] for r in rs if int(r["seed"]) % 2 == 1} == {"Defeat"}
    assert rs[0]["replay"].startswith("r_") and "\\" not in rs[0]["replay"]
    assert rs[0]["burnysc2"]
    text = capsys.readouterr().out
    assert "[1/8]" in text and "| arm |" in text


def test_dirty_flag_and_warning(env, capsys):
    a, b = make_wt(env, "wa", "# a\n"), make_wt(env, "wb", "# b\n")
    (a / "scripts" / "run_local.py").write_text(FAKE + "# edited\n", encoding="utf-8")
    code, out, _ = run(env, wts={"a": a, "b": b}, seeds="800")
    assert code == 0
    assert {r["arm"]: r["dirty"] for r in rows(out)} == {"a": "1", "b": "0"}
    assert "uncommitted" in capsys.readouterr().out


def test_resume_skips_and_refuses_other_plan(env):
    code, out, wts = run(env, seeds="800-801")
    assert code == 0
    lines = out.read_text(encoding="utf-8").splitlines()
    out.write_text("\n".join(lines[:3]) + "\n", encoding="utf-8")
    assert db.main(["run", "--name", "b", "--seeds", "800-801", "--out", str(out),
                    "--timeout", "30", "--arm", f"a={wts['a']}", "--arm", f"b={wts['b']}"]) == 0
    rs = rows(out)
    assert len(rs) == 4 and len({(r["seed"], r["arm"]) for r in rs}) == 4
    assert db.main(["run", "--name", "b", "--seeds", "800-802", "--out", str(out),
                    "--arm", f"a={wts['a']}", "--arm", f"b={wts['b']}"]) == 2
    assert len(rows(out)) == 4


def test_malformed_and_duplicate_rows_refused(env):
    code, out, wts = run(env, seeds="800")
    good = out.read_text(encoding="utf-8").splitlines()
    argv = ["run", "--name", "b", "--seeds", "800", "--out", str(out), "--timeout", "30",
            "--arm", f"a={wts['a']}", "--arm", f"b={wts['b']}"]
    out.write_text("\n".join(good + [good[1]]) + "\n", encoding="utf-8")
    assert db.main(argv) == 2
    out.write_text("\n".join(good[:1] + [good[1] + ",extra"]) + "\n", encoding="utf-8")
    assert db.main(argv) == 2
    out.write_text("\n".join(good[:1] + [good[1].rsplit(",", 3)[0]]) + "\n", encoding="utf-8")
    assert db.main(argv) == 2


def test_crash_variants(env, monkeypatch):
    monkeypatch.setenv("FAKE_MODE", "silent")
    code, out, wts = run(env, seeds="800")
    assert code == 0 and {r["result"] for r in rows(out)} == {"Crash"}
    out.unlink()
    monkeypatch.setenv("FAKE_MODE", "fail")
    code, out, _ = run(env, wts=wts, seeds="800")
    assert {r["result"] for r in rows(out)} == {"Crash"}


def _alive(pid: int) -> bool:
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True,
                             text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def test_timeout_kills_child(env, monkeypatch):
    pidfile = env / "pid.txt"
    monkeypatch.setenv("FAKE_MODE", "sleep")
    monkeypatch.setenv("FAKE_PIDFILE", str(pidfile))
    wt = make_wt(env, "wa")
    out = env / "t.csv"
    start = time.monotonic()
    code = db.main(["run", "--name", "t", "--seeds", "800", "--out", str(out), "--timeout", "1.5",
                    "--arm", f"a={wt}"])
    assert code == 0 and time.monotonic() - start < 30
    assert [r["result"] for r in rows(out)] == ["Timeout"]
    pid = int(pidfile.read_text())
    for _ in range(20):
        if not _alive(pid):
            break
        time.sleep(0.25)
    assert not _alive(pid)


def test_pinning_repeats_random_and_sets_hashseed(env):
    code, out, wts = run(env, seeds="800")
    first = {r["arm"]: r["replay"] for r in rows(out)}
    out2 = env / "second.csv"
    db.main(["run", "--name", "b", "--seeds", "800", "--out", str(out2), "--timeout", "30",
             "--arm", f"a={wts['a']}", "--arm", f"b={wts['b']}"])
    second = {r["arm"]: r["replay"] for r in rows(out2)}
    assert first == second and first["a"].endswith("_800.SC2Replay")
    out3 = env / "third.csv"
    db.main(["run", "--name", "b", "--seeds", "800", "--out", str(out3), "--timeout", "30",
             "--no-pin", "--arm", f"a={wts['a']}"])
    assert rows(out3)[0]["pinned"] == "0"


def test_extra_args_recorded(env):
    code, out, _ = run(env, "--args", "a=--flavor 'x y'", seeds="800")
    assert {r["arm"]: r["extra_args"] for r in rows(out)} == {"a": "--flavor 'x y'", "b": ""}


def test_no_absolute_paths_in_csv(env):
    code, out, _ = run(env)
    text = out.read_text(encoding="utf-8")
    assert str(env) not in text and "secret" not in text
    for r in rows(out):
        for cell in r.values():
            assert not os.path.isabs(cell) and "\\" not in cell


def test_missing_sc2path_abstains_but_dry_run_works(env, monkeypatch, capsys):
    monkeypatch.delenv("SC2PATH")
    code, out, wts = run(env)
    assert code == 2 and not out.exists()
    code, out, _ = run(env, "--dry-run", wts=wts)
    assert code == 0 and not out.exists()
    assert "plan " in capsys.readouterr().out


def test_bad_worktree_abstains(env, tmp_path):
    assert db.main(["run", "--name", "n", "--seeds", "800", "--arm", f"a={tmp_path / 'nope'}",
                    "--out", str(tmp_path / "o.csv")]) == 2


def _row(arm, seed, result, plan="p1", commit="abcdef0123", dirty="0"):
    r = dict.fromkeys(db.COLUMNS, "")
    r.update(arm=arm, seed=str(seed), result=result, plan=plan, commit=commit, dirty=dirty)
    return r


def test_summary_counts_wilson_and_pairs():
    base = ["Victory", "Victory", "Defeat", "Tie", "Crash", "Timeout"]
    new = ["Victory", "Defeat", "Victory", "Victory", "Victory", "Victory"]
    rs = [_row("base", i, x) for i, x in enumerate(base)] + [
        _row("new", i, x, dirty="1") for i, x in enumerate(new)]
    text, code = db.summarize(rs)
    lo, hi = wilson_interval(2, 6)
    assert f"{lo:.1%} to {hi:.1%}" in text
    assert "| base | abcdef0 | 6 | 2 |" in text and "| 1 | 1 | 1 |" in text
    assert "new | abcdef0 dirty | 6 | 5 |" in text
    assert "both won 1, only base 1, only new 4, neither 0" in text
    assert "p = 0.3750" in text and "not corrected" in text and code == 0


def test_sign_test_hand_computed():
    assert db.sign_test_p(1, 5) == pytest.approx(14 / 64)
    assert db.sign_test_p(0, 0) == 1.0
    assert db.sign_test_p(0, 6) == pytest.approx(2 / 64)
    assert db.sign_test_p(3, 3) == 1.0


def test_behind_exit_codes():
    rs = [_row("base", i, "Victory") for i in range(5)] + [
        _row("new", i, "Victory" if i < 3 else "Defeat") for i in range(5)]
    assert db.summarize(rs, "base", "new", 2)[1] == 1
    assert db.summarize(rs, "base", "new", 3)[1] == 0
    text = db.summarize(rs, "base", "new", 2)[0]
    assert "FAIL" in text and "at least 2" in text
    with pytest.raises(db.Abstain):
        db.summarize(rs + [_row("third", 0, "Victory")], None, None, 1)


def test_base_alone_compares_every_other_arm():
    rs = ([_row("base", i, "Victory" if i < 2 else "Defeat") for i in range(4)]
          + [_row("x", i, "Victory") for i in range(4)]
          + [_row("y", i, "Defeat") for i in range(4)])
    text, code = db.summarize(rs, "base")
    assert "| x | 4 | 2 | 0 | 2 | 0 | +2 | 0.5000 |" in text
    assert "| y | 4 | 0 | 2 | 0 | 2 | -2 | 0.5000 |" in text
    assert "| base | 4 |" not in text and code == 0
    with pytest.raises(db.Abstain):
        db.summarize(rs, "base", None, 1)
    with pytest.raises(db.Abstain):
        db.summarize(rs, "nope")


def test_mixed_and_incomplete_warnings():
    rs = [_row("a", 1, "Victory"), _row("a", 2, "Victory", plan="p2"), _row("b", 1, "Defeat")]
    text, _ = db.summarize(rs)
    assert "MIXED BATCH" in text and "INCOMPLETE BATCH" in text


def test_summary_cli_exit_codes(tmp_path, capsys):
    f = tmp_path / "s.csv"
    with f.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=db.COLUMNS)
        w.writeheader()
        for r in [_row("base", 1, "Victory"), _row("new", 1, "Defeat")]:
            w.writerow(r)
    assert db.main(["summary", str(f), "--base", "base", "--new", "new", "--behind", "1"]) == 1
    assert db.main(["summary", str(f), "--base", "base", "--new", "new", "--behind", "2"]) == 0
    assert db.main(["summary", str(tmp_path / "missing.csv")]) == 2
    empty = tmp_path / "e.csv"
    empty.write_text(",".join(db.COLUMNS) + "\n", encoding="utf-8")
    assert db.main(["summary", str(empty)]) == 2


def test_game_seconds_from_summary_suffix(env, monkeypatch):
    monkeypatch.setenv("FAKE_SUMMARY", "1")
    code, out, _ = run(env, seeds="800")
    assert code == 0 and {r["game_seconds"] for r in rows(out)} == {"321.5"}


def test_state_change_between_games_abstains(env, monkeypatch, capsys):
    a, b = make_wt(env, "wa", "# a\n"), make_wt(env, "wb", "# b\n")
    real, calls = db.play, []

    def spy(*args, **kwargs):
        res = real(*args, **kwargs)
        if not calls:
            (b / "scripts" / "run_local.py").write_text(FAKE + "# moved\n", encoding="utf-8")
            git(b, "commit", "-q", "-a", "-m", "y")
        calls.append(1)
        return res

    monkeypatch.setattr(db, "play", spy)
    code, out, _ = run(env, wts={"a": a, "b": b}, seeds="800-801")
    assert code == 2 and len(rows(out)) == 1
    assert "arm b" in capsys.readouterr().err


def test_torn_last_row_refused(env):
    code, out, wts = run(env, seeds="800")
    out.write_text(out.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")
    assert db.main(["run", "--name", "b", "--seeds", "800", "--out", str(out), "--timeout", "30",
                    "--arm", f"a={wts['a']}", "--arm", f"b={wts['b']}"]) == 2
    assert db.main(["summary", str(out)]) == 2


CFG = {"bot": "v5", "map": "AcropolisLE", "race": "terran", "difficulty": "harder",
       "build": "randombuild", "timeout": 900, "pinned": 1, "wsl": 0}
ARM = {"label": "a", "extra": "--v5-flags none"}
ARGS = ["--bot", "v5", "--race", "terran", "--difficulty", "harder", "--build", "randombuild",
        "--map", "AcropolisLE", "--seed", "801", "--v5-flags", "none"]


def test_build_cmd_native():
    argv, stdin = db.build_cmd(ARM, CFG, 801, "PY")
    assert argv == ["PY", "-", "801", *ARGS] and stdin == db.BOOTSTRAP
    argv, stdin = db.build_cmd(ARM, {**CFG, "pinned": 0}, 801, "PY")
    assert argv == ["PY", "scripts/run_local.py", *ARGS] and stdin is None


def test_build_cmd_wsl():
    cfg = {**CFG, "wsl": 1, "timeout": 900.0}
    pre = ("exec env PYTHONHASHSEED=801 SC2PATH=${SC2PATH:-$HOME/StarCraftII} SC2_WSL_DETECT=0 "
           "timeout --kill-after=10 900 nice -n 10 $HOME/src/sc2-lab/.venv/bin/python \"$@\"")
    argv, stdin = db.build_cmd(ARM, cfg, 801, "ignored")
    assert argv == ["wsl", "--exec", "bash", "-lc", pre, "dev_batch", "-", "801", *ARGS]
    assert stdin == db.BOOTSTRAP
    argv, stdin = db.build_cmd(ARM, {**cfg, "pinned": 0}, 801, "ignored", "/x/py")
    script = ("exec env SC2PATH=${SC2PATH:-$HOME/StarCraftII} SC2_WSL_DETECT=0 "
              "timeout --kill-after=10 900 nice -n 10 /x/py \"$@\"")
    assert argv == ["wsl", "--exec", "bash", "-lc", script, "dev_batch",
                    "scripts/run_local.py", *ARGS] and stdin is None


def test_wsl_flag_rules(env, monkeypatch):
    wts = {"a": make_wt(env, "wa", "# a\n")}
    argv = ["run", "--name", "w", "--seeds", "800", "--out", str(env / "w.csv"), "--wsl",
            "--arm", f"a={wts['a']}", "--dry-run"]
    monkeypatch.setattr(db, "is_windows", lambda: False)
    assert db.main(argv) == 2
    monkeypatch.setattr(db, "is_windows", lambda: True)
    assert db.main(argv) == 0
    assert db.main(argv + ["--wsl-python", "py; rm -rf"]) == 2
    assert db.main(argv + ["--args", "a=--x 'y z'"]) == 2
    assert db.main(argv + ["--map", "Two Words"]) == 2
    assert not (env / "w.csv").exists()


def test_highest_base():
    assert db.highest_base(["Base9", "Base74741", "junk", "Base100"]) == "Base74741"
    with pytest.raises(db.Abstain):
        db.highest_base(["junk"])
