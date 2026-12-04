"""draw_pvt_sample.py strata, determinism and fail-closed behaviour on a synthetic index."""
import csv
import importlib.util
import sys
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "draw_pvt_sample.py"
_spec = importlib.util.spec_from_file_location("draw_pvt_sample", _P)
dp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dp)

HEADER = ["replay", "pack", "unplugged_split", "version", "map", "duration",
          "race1", "mmr1", "apm1", "result1", "race2", "mmr2", "apm2", "result2"]


def _row(name, map_="Acropolis LE", split="train", m1=5000, m2=4800, r1="Prot", r2="Terr",
         res1="Win", res2="Loss", version="4.9.2.74741"):
    vals = [name, "p", split, version, map_, 600, r1, m1, 1, res1, r2, m2, 1, res2]
    return dict(zip(HEADER, vals))


def _index(na=12, nb=15):
    rows = [_row(f"a{i:03d}") for i in range(na)]
    rows += [_row(f"b{i:03d}", map_="Other LE" if i % 2 else "Localized") for i in range(nb)]
    rows += [  # all excluded
        _row("x_test", split="test"), _row("x_low", m2=4000), _row("x_nommr", m1=""),
        _row("x_ver", version="4.9.1.1"), _row("x_pp", r2="Prot"), _row("x_zerg", r2="Zerg"),
    ]
    rows.append(_row("a_flip", r1="Terr", r2="Prot", res1="Loss", res2="Win", m1=4600, m2=5200))
    return rows


def test_strata_and_filter():
    s = dp.strata(_index())
    assert len(s["A"]) == 13 and len(s["B"]) == 15
    assert all(g[0]["map"] == "Acropolis LE" for g in s["A"])
    assert all(g[0]["map"] != "Acropolis LE" for g in s["B"])
    ids = {g[0]["replay"] for g in s["A"] + s["B"]}
    assert not ids & {"x_test", "x_low", "x_nommr", "x_ver", "x_pp", "x_zerg"}


def test_draw_columns_sizes_and_flipped_order():
    out = dp.draw(_index(), 7, size=10)
    assert [r["stratum"] for r in out] == ["A"] * 10 + ["B"] * 10
    assert len({r["replay"] for r in out}) == 20
    assert set(out[0]) == set(dp.OUT_COLUMNS)


def test_protoss_fields_for_flipped_columns():
    rows = [_row(f"a{i:02d}", r1="Terr", r2="Prot", res1="Loss", res2="Win", m1=4600, m2=5200)
            for i in range(3)] + [_row(f"b{i:02d}", map_="Z") for i in range(3)]
    out = dp.draw(rows, 1, size=3)
    a = [r for r in out if r["stratum"] == "A"]
    assert all(r["protoss_player_id"] == 2 and r["protoss_result"] == "Win"
               and r["protoss_mmr"] == "5200" and r["terran_mmr"] == "4600" for r in a)


def test_same_seed_same_draw_and_order_independent():
    rows = _index()
    a = dp.draw(rows, 20261204, size=8)
    assert a == dp.draw(rows, 20261204, size=8)
    assert a == dp.draw(list(reversed(rows)), 20261204, size=8)  # input order does not matter
    assert a != dp.draw(rows, 20261205, size=8)


def test_stratum_too_small_abstains():
    with pytest.raises(dp.Abstain, match="stratum A"):
        dp.draw(_index(na=5), 1, size=10)
    with pytest.raises(dp.Abstain, match="stratum B"):
        dp.draw(_index(nb=5), 1, size=10)


def test_missing_column_abstains(tmp_path):
    p = tmp_path / "i.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([c for c in HEADER if c != "duration"])
        w.writerow(["r"] * (len(HEADER) - 1))
    with pytest.raises(dp.Abstain, match="duration"):
        dp.load(p)
    with pytest.raises(dp.Abstain, match="not found"):
        dp.load(tmp_path / "nope.csv")


def test_cli_writes_csv_and_abstains_without_output(tmp_path, monkeypatch, capsys):
    idx = tmp_path / "i.csv"
    with idx.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        w.writerows(_index())
    out = tmp_path / "o.csv"
    monkeypatch.setattr(sys, "argv", ["d", str(idx), str(out), "--seed", "3", "--size", "5"])
    dp.main()
    assert "stratum A: 5 replays" in capsys.readouterr().out
    assert len(list(csv.DictReader(out.open(encoding="utf-8")))) == 10
    out2 = tmp_path / "o2.csv"
    monkeypatch.setattr(sys, "argv", ["d", str(idx), str(out2), "--seed", "3", "--size", "50"])
    with pytest.raises(SystemExit):
        dp.main()
    assert not out2.exists()


def _index_file(tmp_path):
    idx = tmp_path / "i.csv"
    with idx.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        w.writerows(_index())
    return idx


def test_output_aliasing_the_index_is_refused_and_input_kept(tmp_path, monkeypatch):
    import os

    idx = _index_file(tmp_path)
    before = idx.read_bytes()
    link = tmp_path / "hard.csv"
    try:
        os.link(idx, link)
    except OSError:
        link = None
    for target in [idx, tmp_path / "." / "i.csv"] + ([link] if link else []):
        monkeypatch.setattr(sys, "argv", ["d", str(idx), str(target), "--seed", "3", "--size", "5"])
        with pytest.raises(SystemExit, match="same file"):
            dp.main()
        assert idx.read_bytes() == before
