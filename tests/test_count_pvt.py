"""count_pvt.py counting and fail-closed behaviour on a small synthetic index CSV."""
import csv
import importlib.util
import sys
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "count_pvt.py"
_spec = importlib.util.spec_from_file_location("count_pvt", _P)
cp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cp)

HEADER = ["replay", "pack", "unplugged_split", "version", "map", "duration",
          "race1", "mmr1", "apm1", "result1", "race2", "mmr2", "apm2", "result2"]


def _row(name, split, m1, m2, r1="Prot", r2="Terr", res1="Win", res2="Loss",
         version="4.9.2.74741", map_="Acropolis LE"):
    return [name, "p", split, version, map_, 100, r1, m1, 1, res1, r2, m2, 1, res2]


def _write(tmp_path, rows, header=HEADER):
    p = tmp_path / "index.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return p


def _rows():
    return [
        _row("a", "train", 5200, 5100),                            # P v T, both >= 5000
        _row("b", "none", 4600, 4700, r1="Terr", r2="Prot",
             res1="Loss", res2="Win"),                             # reversed order, P wins
        _row("c", "test", 5300, 5300),                             # test split
        _row("d", "train", 5000, ""),                              # missing MMR
        _row("e", "train", 0, 5000),                               # zero MMR is missing
        _row("f", "train", 5000, 5000, version="4.9.1.74456"),     # wrong version
        _row("g", "train", 5000, 5000, r2="Prot"),                 # P v P
        _row("h", "none", 4500, 4500, res1="Loss", res2="Win",
             map_="滨海卫城-天梯版"),                              # exactly at 4500, P loses
    ]


def test_counts_both_orders_missing_and_wrong_version(tmp_path):
    a = cp.analyse(cp.load(_write(tmp_path, _rows())))
    assert a["rows"] == 8 and a["on_version"] == 7 and len(a["pvt"]) == 6
    g = a["pvt"]
    c = cp.mmr_counts(g)
    assert c["games"] == 6 and c["both"] == 4 and c["missing"] == 2


def test_floor_counts_exact(tmp_path):
    g = cp.analyse(cp.load(_write(tmp_path, _rows())))["pvt"]
    c = cp.mmr_counts(g)
    # both present: a, b, c, h (d and e missing). At 5000: a, c.
    assert (c["both"], c[4500], c[5000]) == (4, 4, 2)


def test_map_table_excludes_test_split_and_splits_wins(tmp_path):
    g = cp.analyse(cp.load(_write(tmp_path, _rows())))["pvt"]
    n, tab = cp.map_table(g, 4500)
    assert n == 3  # a, b, h; c is test
    assert tab["Acropolis LE"]["win"] == 2 and tab["Acropolis LE"]["loss"] == 0
    assert tab["滨海卫城-天梯版"]["loss"] == 1
    n5, tab5 = cp.map_table(g, 5000)
    assert n5 == 1 and tab5["Acropolis LE"]["n"] == 1


def test_report_lists_raw_names_and_splits(tmp_path):
    text = cp.report(cp.load(_write(tmp_path, _rows())))
    assert "滨海卫城-天梯版 | 1 | 0 | 1 | 0" in text
    assert "split test: games 1" in text and "rows on version 4.9.2.74741 7" in text


def test_missing_file_abstains(tmp_path):
    with pytest.raises(SystemExit) as e:
        cp.load(tmp_path / "nope.csv")
    assert "abstaining" in str(e.value)


def test_missing_column_abstains(tmp_path):
    header = [h for h in HEADER if h != "mmr2"]
    p = tmp_path / "index.csv"
    p.write_text(",".join(header) + "\n")
    with pytest.raises(SystemExit) as e:
        cp.load(p)
    assert "mmr2" in str(e.value)


def test_main_abstains_without_partial_output(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["x", str(tmp_path / "nope.csv")])
    with pytest.raises(SystemExit):
        cp.main()
    assert capsys.readouterr().out == ""
