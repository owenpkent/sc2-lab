"""Parser tests for scripts/report/results_board.py (no plotting, no game)."""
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


def test_devlog():
    g = rb.parse_devlog(DEV)
    assert g[37]["flags"] == [] and g[37]["length_s"] == 716
    assert g[40]["flags"] == ["defense", "gas"] and g[40]["result"] == "Victory"
    assert g[63]["section"] == "economy" and g[63]["nat_start"] == 91
    assert g[63]["probes"] == [27, 21, None]
