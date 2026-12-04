"""Draw the stratified human Protoss vs Terran replay sample from the index CSV (stdlib only).

Run in WSL from the repo root with plain python3:
    python3 scripts/replay_data/draw_pvt_sample.py ~/replays/4.9.2/index.csv OUT.csv --seed 20261204
Population is count_pvt.py's (version 4.9.2.74741, one Protoss and one Terran, both MMR at
least 4500, Unplugged split train or none). Two strata, never pooled without weights: A is the
map name exactly "Acropolis LE", B is every other map name. Each stratum is sorted by replay id
and sampled without replacement with random.Random(seed). The CSV holds replay ids and numbers
only. Abstains (non-zero exit, no output file) on an output path that is the index (same file or
hard link), a missing file, a missing column, or a stratum
smaller than the sample size.
"""

import argparse
import csv
import importlib.util
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pathguard import refuse_alias  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "count_pvt", Path(__file__).resolve().with_name("count_pvt.py"))
cp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cp)

FLOOR = 4500
SIZE = 100
ACROPOLIS = "Acropolis LE"
NEEDED = cp.COLUMNS + ["duration"]
OUT_COLUMNS = ["stratum", "replay", "map", "protoss_mmr", "terran_mmr", "protoss_player_id",
               "protoss_result", "duration"]


class Abstain(Exception):
    pass


def population(rows):
    """P v T benchmark games as (row, protoss_mmr, terran_mmr, protoss_result), via count_pvt."""
    games = [(r, *t) for r in rows if r["version"] == cp.VERSION and (t := cp.pvt(r)) is not None]
    return cp.benchmark_population(games, FLOOR)


def strata(rows):
    """{"A": [...], "B": [...]}, each sorted by replay id (ties by map) for a deterministic draw."""
    pop = sorted(population(rows), key=lambda g: (g[0]["replay"], g[0]["map"]))
    return {"A": [g for g in pop if g[0]["map"] == ACROPOLIS],
            "B": [g for g in pop if g[0]["map"] != ACROPOLIS]}


def draw(rows, seed, size=SIZE):
    """Output rows (dicts), stratum A then B. Raises Abstain if a stratum is smaller than `size`."""
    missing = [c for c in NEEDED if rows and c not in rows[0]]
    if missing:
        raise Abstain(f"index is missing columns {missing}")
    s = strata(rows)
    for name, games in s.items():
        if len(games) < size:
            raise Abstain(f"stratum {name} has {len(games)} games, fewer than the {size} requested")
    rng = random.Random(seed)
    out = []
    for name in ("A", "B"):
        for r, pm, tm, res in rng.sample(s[name], size):
            out.append({"stratum": name, "replay": r["replay"], "map": r["map"],
                        "protoss_mmr": f"{pm:g}", "terran_mmr": f"{tm:g}",
                        "protoss_player_id": 1 if r["race1"] == "Prot" else 2,
                        "protoss_result": res, "duration": r["duration"]})
    return out


def load(path):
    p = Path(path)
    if not p.is_file():
        raise Abstain(f"index file not found: {p}")
    with p.open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        missing = [c for c in NEEDED if c not in (rd.fieldnames or [])]
        if missing:
            raise Abstain(f"index is missing columns {missing}")
        return list(rd)


def write(path, out):
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("index", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--size", type=int, default=SIZE, help="replays per stratum (default 100)")
    a = ap.parse_args()
    refuse_alias(a.out, a.index, what="index")
    try:
        out = draw(load(a.index), a.seed, a.size)
    except Abstain as e:
        sys.exit(f"draw_pvt_sample: {e}: abstaining")
    write(a.out, out)
    for name in ("A", "B"):
        rs = [r for r in out if r["stratum"] == name]
        print(f"stratum {name}: {len(rs)} replays, Protoss wins "
              f"{sum(r['protoss_result'] == 'Win' for r in rs)}, losses "
              f"{sum(r['protoss_result'] == 'Loss' for r in rs)}, other "
              f"{sum(r['protoss_result'] not in ('Win', 'Loss') for r in rs)}")


if __name__ == "__main__":
    main()
