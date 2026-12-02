"""index_replays.py pure functions and fail-closed behaviour, without mpyq or a replay."""
import importlib.util
import sys
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "index_replays.py"
_spec = importlib.util.spec_from_file_location("index_replays", _P)
ir = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ir)


def _row(m1, m2, race1="Prot", race2="Terr"):
    return ["s", "p", "none", "4.9.2", "map", 100, race1, m1, 1, "Win", race2, m2, 1, "Loss"]


def test_at_least_one_counts_replays_with_one_missing_mmr():
    rows = [_row(5000, None), _row(5200, 5100), _row(None, None), _row(0, 3000)]
    both, have, anyp, cuts, allm = ir.mmr_stats(rows)
    assert len(have) == 1 and len(anyp) == 3
    assert cuts[5000] == (1, 2)  # both >= 5000: one; at least one: (5000, None) and (5200, 5100)
    assert cuts[3500] == (1, 2)
    assert allm == [5100, 5200]


def test_mmr_stats_empty_and_no_pairs():
    assert ir.mmr_stats([])[4] == []
    assert ir.mmr_stats([_row(5000, None)])[4] == []


def test_coverage_uses_disk_files_not_member_lists(tmp_path):
    pack_of = {"a": ["p1"], "b": ["p1"], "c": ["p2"]}  # b and c listed but b is missing on disk
    split = {"a": "train", "b": "test", "z": "test"}
    cov = ir.coverage(["a", "c", "extra"], pack_of, split, ["a", "c"])
    assert cov["pack-listed names missing from disk"] == 1  # b
    assert cov["split-list entries missing from disk"] == 2  # b and z
    assert cov["files on disk that failed parsing"] == 1  # extra


def test_load_split_filters_version_and_refuses_overlap(tmp_path):
    (tmp_path / "offline-train.csv").write_text("4.9.2,h1\n4.9.1,h2\n")
    (tmp_path / "offline-test.csv").write_text("4.9.2,h3\n")
    assert ir.load_split(tmp_path, "4.9.2") == {"h1": "train", "h3": "test"}
    (tmp_path / "offline-test.csv").write_text("4.9.2,h1\n")
    with pytest.raises(SystemExit):
        ir.load_split(tmp_path, "4.9.2")


def test_write_index_replaces_atomically(tmp_path):
    out = tmp_path / "index.csv"
    ir.write_index(out, [_row(1, 2)])
    assert out.read_text().startswith("replay,pack")
    assert not (tmp_path / "index.csv.tmp").exists()


def test_empty_replay_dir_refuses_and_keeps_old_index(tmp_path, monkeypatch):
    root, lists = tmp_path / "root", tmp_path / "lists"
    (root / "replays").mkdir(parents=True)
    (root / "members").mkdir()
    lists.mkdir()
    (lists / "offline-train.csv").write_text("")
    (lists / "offline-test.csv").write_text("")
    out = tmp_path / "index.csv"
    out.write_text("OLD")
    monkeypatch.setattr(sys, "argv", ["x", str(root), str(lists), "4.9.2", str(out)])
    with pytest.raises(SystemExit) as e:
        ir.main()
    assert "refusing" in str(e.value)
    assert out.read_text() == "OLD"


def test_subset_without_mmr_pairs_does_not_crash(tmp_path, monkeypatch, capsys):
    root, lists = tmp_path / "root", tmp_path / "lists"
    (root / "replays").mkdir(parents=True)
    (root / "members").mkdir()
    lists.mkdir()
    (lists / "offline-train.csv").write_text("")
    (lists / "offline-test.csv").write_text("")
    (root / "replays" / "r1.SC2Replay").write_bytes(b"x")
    meta = ["4.9.2", "map", 100, "Prot", None, 1, "Win", "Terr", None, 1, "Loss"]

    class FakePool:
        def __init__(self, n):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def map(self, fn, files, chunksize=1):
            return [(p.stem, meta, None) for p in files]

    monkeypatch.setattr(ir, "Pool", FakePool)
    monkeypatch.setattr(ir, "check_parser", lambda: None)
    out = tmp_path / "index.csv"
    monkeypatch.setattr(sys, "argv", ["x", str(root), str(lists), "4.9.2", str(out)])
    ir.main()
    assert out.exists() and "no replay has both MMRs" in capsys.readouterr().out


def _setup(tmp_path):
    root, lists = tmp_path / "root", tmp_path / "lists"
    (root / "replays").mkdir(parents=True)
    (root / "members").mkdir()
    lists.mkdir()
    (lists / "offline-train.csv").write_text("")
    (lists / "offline-test.csv").write_text("")
    (root / "replays" / "r1.SC2Replay").write_bytes(b"x")
    out = tmp_path / "index.csv"
    out.write_text("OLD")
    return root, lists, out


def test_missing_parser_refuses_and_keeps_old_index(tmp_path, monkeypatch):
    root, lists, out = _setup(tmp_path)
    monkeypatch.setattr(ir.importlib.util, "find_spec", lambda name: None)
    monkeypatch.setattr(sys, "argv", ["x", str(root), str(lists), "4.9.2", str(out)])
    with pytest.raises(SystemExit) as e:
        ir.main()
    assert "mpyq" in str(e.value) and out.read_text() == "OLD"


def test_all_replays_failing_to_parse_keeps_old_index(tmp_path, monkeypatch):
    root, lists, out = _setup(tmp_path)

    class FailPool:
        def __init__(self, n):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def map(self, fn, files, chunksize=1):
            return [(p.stem, None, "ValueError") for p in files]

    monkeypatch.setattr(ir, "Pool", FailPool)
    monkeypatch.setattr(ir, "check_parser", lambda: None)
    monkeypatch.setattr(sys, "argv", ["x", str(root), str(lists), "4.9.2", str(out)])
    with pytest.raises(SystemExit) as e:
        ir.main()
    assert "no replay could be parsed" in str(e.value) and out.read_text() == "OLD"
