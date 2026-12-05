"""Parser tests for scripts/report/results_board.py (no plotting, no game)."""
# ruff: noqa: E501
import importlib.util
import sys
from pathlib import Path

_p = Path(__file__).resolve().parents[1] / "scripts" / "report" / "results_board.py"
_spec = importlib.util.spec_from_file_location("results_board", _p)
rb = importlib.util.module_from_spec(_spec)
sys.modules["results_board"] = rb
_spec.loader.exec_module(rb)

LEARN = """# L

### 1. TITLE, three wins above the 32-win bar

Pooled wins with 95 per cent Wilson intervals: level 1, 50/50 [0.929, 1.000]; level 4,
35/50 [0.562, 0.809]; level 7, 5/50 [0.043, 0.214].

### 2. NEXT

level 4, 1/50 [0.0, 0.1]
"""

DEV = """## Combat fixes (2026-12-04)

| # | Flags | Map, seed | Result / length | x | x | x | x | x | x | x | x |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 37 | none | Acropolis 321 | Defeat / 11:56 | a | a | a | a | a | a | a | a |
| 40 | defense + gas | Simple64 642 | Victory / 12:27 | a | a | a | a | a | a | a | a |

## Economy switches (2026-12-04)

| # | Flags | Map, seed | Result / length | x | x | x | x | x | x | x | x |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 63 | natural | Simple64 642 | Defeat / 7:32 | a | a | a | a | a | a | a | a |

| # | Natural start / complete | Third start | Probes 3:00, 5:00, 8:00 / peak | Core | E |
|---|---|---|---|---|---|
| 63 | 1:31 / 2:41 | none | 27, 21, n/a / 39 | 1:51 / 2:04 | 3:33 |
"""


def test_learnings():
    d, bar = rb.parse_learnings(LEARN)
    assert bar == 32
    assert d[4] == (35, 50, 0.562, 0.809)
    assert sorted(d) == [1, 4, 7]


SUMMARY = """A1 batch summary
level 1: pooled 50/50 [0.929, 1.000]; Simple64 25/25 [0.867, 1.000]; AcropolisLE 25/25 [0.867, 1.000]
level 4: pooled 35/50 [0.562, 0.809]; Simple64 12/25 [0.300, 0.665]; AcropolisLE 23/25 [0.750, 0.978]; MAP-DEPENDENT
level 7: pooled 5/50 [0.043, 0.214]; Simple64 4/25 [0.064, 0.347]; AcropolisLE 1/25 [0.007, 0.195]
level 1: median game length 377.6 s (game time, 50 of 50 games)
"""


def test_map_split_parsed_for_every_level():
    sp, dep = rb.parse_map_split(SUMMARY)
    assert sorted(sp) == [1, 4, 7]
    assert sp[4] == [("AcropolisLE", 23, 25, 0.75, 0.978), ("Simple64", 12, 25, 0.3, 0.665)]
    assert sp[7] == [("AcropolisLE", 1, 25, 0.007, 0.195), ("Simple64", 4, 25, 0.064, 0.347)]
    assert dep == {4}
    assert rb.parse_map_split(LEARN) == ({}, set())


def test_real_summary_has_seven_splits():
    sp, dep = rb.parse_map_split(rb.A1_SUMMARY.read_text(encoding="utf-8"))
    assert sorted(sp) == list(range(1, 8)) and dep == {4}
    assert all(len(v) == 2 for v in sp.values())


HEADER = "stratum,status,observed_race,natural_start_t,natural_complete_t,workers_3min,workers_5min,workers_8min\n"


def _main(tmp_path, monkeypatch, csv_text, name="bench.csv"):
    p = tmp_path / name
    p.write_text(csv_text, encoding="utf-8")
    out = tmp_path / "board.png"
    monkeypatch.setattr(sys, "argv", ["results_board.py", "--benchmark-csv", str(p), "--out", str(out)])
    return rb.main(), out


def test_partial_benchmark_renders_with_absent_groups(tmp_path, monkeypatch):
    # one stratum A row, no stratum B rows, empty 8 minute cell
    text = HEADER + "A,ok,Protoss,80,150,24,45,\n"
    s = rb.human_stats(rb.read_benchmark(_write(tmp_path, text)))
    assert s["A"]["workers_8min"][3] == 0 and s["A"]["workers_8min"][1] != s["A"]["workers_8min"][1]
    assert s["B"]["natural_start_t"][3] == 0
    assert s["A"]["natural_start_t"] == (80.0, 80.0, 80.0, 1)
    code, out = _main(tmp_path, monkeypatch, text, "pvt_partial.csv")
    assert code == 0 and out.is_file()


def _write(tmp_path, text):
    p = tmp_path / "in.csv"
    p.write_text(text, encoding="utf-8")
    return p


def test_non_timings_csv_fails_closed(tmp_path, monkeypatch, capsys):
    code, out = _main(tmp_path, monkeypatch, "a,b\n1,2\n")
    assert code == 2 and not out.exists()
    assert "not the PvT timings format" in capsys.readouterr().err


def test_footer_names_the_csv_read(tmp_path, monkeypatch):
    captured = {}
    monkeypatch.setattr(rb, "draw", lambda *a, **k: captured.update(k))
    code, _ = _main(tmp_path, monkeypatch, HEADER + "A,ok,Protoss,80,150,24,45,90\n", "other_draw.csv")
    assert code == 0
    assert captured["bench_label"] == "other_draw.csv (1 rows read, 1 used)"


def test_csv_read_once_so_footer_matches_plot(tmp_path, monkeypatch):
    p = tmp_path / "live.csv"
    first = HEADER + "A,ok,Protoss,80,150,24,45,90\n"
    second = first + "B,ok,Protoss,70,140,25,46,91\n"
    p.write_text(first, encoding="utf-8")
    real = rb.read_benchmark
    calls = []

    def reading_then_replaced(path):
        rows = real(path)
        calls.append(1)
        path.write_text(second, encoding="utf-8")  # checkpoint replaced after the read
        return rows

    captured = {}
    monkeypatch.setattr(rb, "read_benchmark", reading_then_replaced)
    monkeypatch.setattr(rb, "draw", lambda *a, **k: captured.update(human=a[3], **k))
    monkeypatch.setattr(sys, "argv", ["results_board.py", "--benchmark-csv", str(p), "--out", str(tmp_path / "o.png")])
    assert rb.main() == 0
    assert len(calls) == 1
    assert captured["human"]["B"]["natural_start_t"][3] == 0
    assert captured["bench_label"] == "live.csv (1 rows read, 1 used)"


def test_footer_counts_rows_read_and_used(tmp_path, monkeypatch):
    captured = {}
    monkeypatch.setattr(rb, "draw", lambda *a, **k: captured.update(k))
    text = HEADER + "A,ok,Protoss,80,150,24,45,90\nA,failed,Protoss,,,,,\nB,ok,Terran,1,2,3,4,5\n"
    code, _ = _main(tmp_path, monkeypatch, text, "mixed.csv")
    assert code == 0
    assert captured["bench_label"] == "mixed.csv (3 rows read, 1 used)"


def test_devlog():
    g = rb.parse_devlog(DEV)
    assert g[37]["flags"] == [] and g[37]["length_s"] == 716
    assert g[40]["flags"] == ["defense", "gas"] and g[40]["result"] == "Victory"
    assert g[63]["section"] == "economy" and g[63]["nat_start"] == 91
    assert g[63]["probes"] == [27, 21, None]
