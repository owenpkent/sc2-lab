"""Engine-free index of unpacked replays from each replay's metadata file, 4 worker processes.

Each row gives the replay, the pack it came from (first pack, sorted, when it is in several),
its AlphaStar Unplugged split (train, test or none), and from replay.gamemetadata.json the game
version, map, duration, and per player race, MMR, APM and result. The Unplugged debug list is
not read: for 4.9.2 its 8 replays are all in the test list, so they are labelled test.

Run in WSL from the repo root (the 2026-12-02 index):
    uv run --no-project --with mpyq python scripts/replay_data/index_replays.py \
        ~/replays/4.9.2 ~/replays/unplugged_lists 4.9.2 ~/replays/4.9.2/index.csv
<root> holds replays/ and members/ from unpack_packs.sh. Prints a summary to stdout.
Refuses an empty replay list before touching the output; the CSV is written to a temporary file
next to the output and renamed only on success, so a failed run never destroys an old index.
Disk coverage is computed from the replay files actually present, not from the member lists.
"""

import csv
import importlib.util
import json
import os
import sys
import tempfile
import time
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pathguard import refuse_alias  # noqa: E402

HEADER = ["replay", "pack", "unplugged_split", "version", "map", "duration",
          "race1", "mmr1", "apm1", "result1", "race2", "mmr2", "apm2", "result2"]


def read(p):
    try:
        import mpyq

        raw = mpyq.MPQArchive(str(p), listfile=False).read_file("replay.gamemetadata.json")
        m = json.loads(raw.decode("utf-8"))
    except Exception as e:
        return (p.stem, None, type(e).__name__)
    ps = m.get("Players", [])
    if len(ps) != 2:
        return (p.stem, None, f"players={len(ps)}")
    a, b = ps
    return (p.stem, [m.get("GameVersion"), m.get("Title"), m.get("Duration"),
                     a.get("AssignedRace"), a.get("MMR"), a.get("APM"), a.get("Result"),
                     b.get("AssignedRace"), b.get("MMR"), b.get("APM"), b.get("Result")], None)


def mmr(x):
    return x if isinstance(x, (int, float)) and x > 0 else None


def quantile(xs, f):
    return xs[int(f * (len(xs) - 1))]


def load_split(lists, version):
    split = {}
    for name in ("train", "test"):
        for line in (lists / f"offline-{name}.csv").read_text().split():
            v, h = line.split(",")
            if v == version:
                if h in split:
                    sys.exit(f"replay {h} is in both {split[h]} and {name}: refusing to label it")
                split[h] = name
    return split


def load_pack_of(root):
    pack_of = defaultdict(list)
    for f in sorted((root / "members").glob("*.txt")):
        for line in f.read_text().split():
            pack_of[Path(line).stem].append(f.stem)
    return pack_of


def coverage(disk_stems, pack_of, split, indexed_stems):
    """Disk coverage from the files actually on disk (not from the pre-extraction member lists)."""
    disk = set(disk_stems)
    return {
        "pack-listed names missing from disk": len(set(pack_of) - disk),
        "split-list entries missing from disk": len([h for h in split if h not in disk]),
        "files on disk that failed parsing": len(disk - set(indexed_stems)),
    }


def mmr_stats(rows):
    """Pure MMR counts. `have` needs both MMRs; `at least one` needs one positive MMR."""
    both = [(mmr(r[7]), mmr(r[11])) for r in rows]
    have = [(a, b) for a, b in both if a is not None and b is not None]
    anyp = [(a, b) for a, b in both if a is not None or b is not None]
    cuts = {}
    for cut in (3500, 4000, 4500, 5000, 5500, 6000):
        cuts[cut] = (
            sum(1 for a, b in have if min(a, b) >= cut),
            sum(1 for a, b in anyp if max(x for x in (a, b) if x is not None) >= cut),
        )
    allm = sorted(x for pair in have for x in pair)
    return both, have, anyp, cuts, allm


def check_parser():
    if importlib.util.find_spec("mpyq") is None:
        sys.exit("mpyq is not installed: cannot read replays, refusing to write the index "
                 "(run with: uv run --no-project --with mpyq python ...)")


def write_index(out, rows):
    fd, name = tempfile.mkstemp(prefix=out.name + ".", suffix=".partial", dir=out.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(HEADER)
            w.writerows(rows)
        os.replace(tmp, out)
    finally:
        tmp.unlink(missing_ok=True)


def main():
    root, lists, version, out = (Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3],
                                 Path(sys.argv[4]))
    refuse_alias(out, lists, what="split lists")
    t0 = time.time()
    pack_of = load_pack_of(root)
    split = load_split(lists, version)
    files = sorted((root / "replays").glob("*.SC2Replay"))
    if not files:
        sys.exit(f"no .SC2Replay files in {root / 'replays'}: refusing to write {out}")
    check_parser()
    with Pool(4) as pool:
        res = pool.map(read, files, chunksize=500)
    rows, bad = [], Counter()
    for stem, r, err in res:
        if r is None:
            bad[err] += 1
            continue
        pack = pack_of[stem][0] if pack_of[stem] else ""
        rows.append([stem, pack, split.get(stem, "none")] + r)
    if not rows:
        sys.exit(f"no replay could be parsed ({dict(bad)}): refusing to replace {out}")
    write_index(out, rows)

    cov = coverage([p.stem for p in files], pack_of, split, [r[0] for r in rows])
    print("pack member entries", sum(len(v) for v in pack_of.values()),
          "distinct names", len(pack_of),
          "names in more than one pack", sum(1 for v in pack_of.values() if len(v) > 1))
    print("files on disk", len(files), "indexed", len(rows), "not indexed", dict(bad),
          "seconds", round(time.time() - t0))
    print("versions", dict(Counter(r[3] for r in rows)))
    print("unplugged split of indexed", dict(Counter(r[2] for r in rows)),
          f"| {version} list entries", dict(Counter(split.values())),
          "| list entries not on disk", cov["split-list entries missing from disk"])
    print("coverage from files on disk:", cov)
    both, have, anyp, cuts, allm = mmr_stats(rows)
    print("both players have MMR", len(have), "at least one missing", len(rows) - len(have),
          "| at least one positive MMR", len(anyp))
    for cut, (n_both, n_any) in cuts.items():
        print(f"both MMR >= {cut}:", n_both, "| at least one >=", cut, ":", n_any)
    if allm:
        print("player MMR min", allm[0], "p10", quantile(allm, 0.1), "median",
              quantile(allm, 0.5), "p90", quantile(allm, 0.9), "p99", quantile(allm, 0.99),
              "max", allm[-1], "mean", round(sum(allm) / len(allm)))
    else:
        print("player MMR: no replay has both MMRs")
    matchups = Counter("v".join(sorted([str(r[6]), str(r[10])])) for r in rows)
    print("matchups", dict(matchups.most_common()))
    d = sorted(r[5] for r in rows if isinstance(r[5], (int, float)))
    if d:
        print("duration (metadata seconds) p10", d[len(d) // 10], "median", d[len(d) // 2],
              "p90", d[9 * len(d) // 10])
    else:
        print("duration: none recorded")
    print("maps", dict(Counter(r[4] for r in rows).most_common(12)))
    print("results", dict(Counter(f"{r[9]}/{r[13]}" for r in rows).most_common(6)))
    for race in ("Prot", "Terr", "Zerg"):
        pv = [(r, a, b) for r, (a, b) in zip(rows, both)
              if a is not None and b is not None and race in (r[6], r[10])]
        print(f"games with a {race} player and both MMR:", len(pv), "| both >= 4500:",
              sum(1 for r, a, b in pv if min(a, b) >= 4500), "| both >= 4500 and train split:",
              sum(1 for r, a, b in pv if min(a, b) >= 4500 and r[2] == "train"))


if __name__ == "__main__":
    main()
