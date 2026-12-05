"""Count human Protoss vs Terran replays in the index, by MMR floor, split and map. Engine-free.

Reads only the index CSV written by index_replays.py; no replay is played back. Stdlib only.
Run in WSL (or anywhere) with plain python3:
    python3 scripts/replay_data/count_pvt.py ~/replays/4.9.2/index.csv
Population: version 4.9.2.74741, exactly one Protoss and one Terran player (either column order).
A missing, empty or non-positive MMR is missing. Map names are printed exactly as in the index;
localized names are not mapped. Abstains (non-zero exit, no partial report) on a missing file or a
missing expected column.
"""

import csv
import sys
from collections import Counter
from pathlib import Path

VERSION = "4.9.2.74741"
COLUMNS = ["replay", "unplugged_split", "version", "map", "race1", "mmr1", "result1",
           "race2", "mmr2", "result2"]
FLOORS = (4500, 5000)
SPLITS = ("train", "test", "none")


def mmr(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def pvt(row):
    """Return (protoss_mmr, terran_mmr, protoss_result) for a P v T row, else None."""
    r1, r2 = row["race1"], row["race2"]
    if r1 == "Prot" and r2 == "Terr":
        return mmr(row["mmr1"]), mmr(row["mmr2"]), row["result1"]
    if r1 == "Terr" and r2 == "Prot":
        return mmr(row["mmr2"]), mmr(row["mmr1"]), row["result2"]
    return None


def load(path):
    """Rows as dicts. Exits with a message if the file or an expected column is missing."""
    p = Path(path)
    if not p.is_file():
        sys.exit(f"count_pvt: index file not found: {p}: abstaining")
    with p.open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        missing = [c for c in COLUMNS if c not in (rd.fieldnames or [])]
        if missing:
            sys.exit(f"count_pvt: index is missing columns {missing}: abstaining")
        return list(rd)


def analyse(rows):
    """Pure counting. Returns a dict of results."""
    out = {"rows": len(rows), "on_version": 0, "pvt": []}
    for r in rows:
        if r["version"] != VERSION:
            continue
        out["on_version"] += 1
        t = pvt(r)
        if t is not None:
            out["pvt"].append((r, *t))
    return out


def mmr_counts(games):
    both = [g for g in games if g[1] is not None and g[2] is not None]
    res = {"games": len(games), "both": len(both), "missing": len(games) - len(both)}
    for fl in FLOORS:
        res[fl] = sum(1 for g in both if min(g[1], g[2]) >= fl)
    return res


def benchmark_population(games, floor):
    """The benchmark population among P v T games: both MMR present and at least `floor`, split
    train or none. Shared with draw_pvt_sample.py so the two cannot drift."""
    return [g for g in games if g[1] is not None and g[2] is not None
            and min(g[1], g[2]) >= floor and g[0]["unplugged_split"] in ("train", "none")]


def map_table(games, floor):
    """Per raw map: games, Protoss wins, losses, other, for the benchmark population."""
    pop = benchmark_population(games, floor)
    tab = {}
    for r, _, _, res in pop:
        c = tab.setdefault(r["map"], Counter())
        c["n"] += 1
        c["win" if res == "Win" else "loss" if res == "Loss" else "other"] += 1
    return len(pop), tab


def fmt_counts(c):
    return (f"games {c['games']} | both MMR present {c['both']} | MMR missing {c['missing']} | "
            f"both >= 4500 {c[4500]} | both >= 5000 {c[5000]}")


def report(rows):
    a = analyse(rows)
    g = a["pvt"]
    lines = [f"rows read {a['rows']}", f"rows on version {VERSION} {a['on_version']}",
             f"Protoss vs Terran rows (one of each) {len(g)}",
             "MMR missing means absent, empty or zero.",
             "all P v T: " + fmt_counts(mmr_counts(g))]
    for s in SPLITS:
        lines.append(f"split {s}: " + fmt_counts(mmr_counts([x for x in g
                                                              if x[0]["unplugged_split"] == s])))
    other = sorted({x[0]["unplugged_split"] for x in g} - set(SPLITS))
    if other:
        lines.append(f"other split labels present: {other}")
    for fl in FLOORS:
        n, tab = map_table(g, fl)
        lines += ["", f"benchmark population, both MMR >= {fl}, split train or none: {n} games",
                  "map (raw name as in index) | games | Protoss wins | Protoss losses | other"]
        for m, c in sorted(tab.items(), key=lambda kv: (-kv[1]["n"], kv[0])):
            lines.append(f"{m} | {c['n']} | {c['win']} | {c['loss']} | {c['other']}")
        lines.append(f"total | {n} | {sum(c['win'] for c in tab.values())} | "
                     f"{sum(c['loss'] for c in tab.values())} | "
                     f"{sum(c['other'] for c in tab.values())}")
    return "\n".join(lines)


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: count_pvt.py <index.csv>")
    print(report(load(sys.argv[1])))


if __name__ == "__main__":
    main()
