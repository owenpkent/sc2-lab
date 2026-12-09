"""Resource and upgrade tables for a batch of games, from the .summary.json files of run_local.py.

Usage: python scripts/batch_summary.py [--expect N] <dir or file> ...
(a directory means its *.summary.json; --expect abstains unless there are exactly N games)

One column per arm and result (wins, losses, draws for a tie or an undecided game, crashes): medians
over games still running at each time, then the totals, then each upgrade with how many games
finished it and when (median). Abstains when one arm mixes bots, opponents, maps or switches.
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

TIMES = (240, 300, 480, 600, 720)
TIMED = (("workers", "Workers"), ("bases", "Bases"), ("gateways", "Gateways"),
         ("energy", "Unspent Nexus energy"),
         ("mineral_rate", "Mineral income"),
         ("gas_rate", "Gas income"), ("minerals", "Unspent minerals"), ("gas", "Unspent gas"),
         ("army_supply", "Army supply"))
OUTCOMES = {"Victory": "wins", "Defeat": "losses", "Tie": "draws", "Undecided": "draws",
            "Crash": "crashes"}
SAME_IN_ARM = ("bot", "race", "difficulty", "build", "map", "switches")
FINAL = (("t", "Game length (s)"), ("minerals_collected", "Minerals collected"),
         ("minerals", "Minerals unspent at end"), ("gas_collected", "Gas collected"),
         ("gas", "Gas unspent at end"), ("army_lost", "Army value lost"),
         ("army_killed", "Army value killed"))


def load(paths: list[Path]) -> list[dict]:
    files: list[Path] = []
    for p in paths:
        files += sorted(p.glob("*.summary.json")) if p.is_dir() else [p]
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def at(record: dict, t: int) -> dict | None:
    """The sample nearest t, or None when the game was over before t."""
    if record["end"] is None or record["end"]["t"] < t:
        return None
    return min(record["samples"], key=lambda s: abs(s["t"] - t))


def med(values: list) -> str:
    values = [v for v in values if v is not None]
    return f"{statistics.median(values):.0f} (n={len(values)})" if values else "-"


def groups(records: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        outcome = OUTCOMES.get(r["result"], r["result"].lower())
        out[f"{r.get('arm') or 'all'} {outcome}"].append(r)
    return dict(sorted(out.items()))


def mixed_arms(records: list[dict]) -> list[str]:
    """Arms whose games differ in a SAME_IN_ARM field (an unlabelled game counts as arm 'all')."""
    seen: dict[str, set[str]] = defaultdict(set)
    for r in records:
        setup = {k: r.get(k) for k in SAME_IN_ARM}
        seen[r.get("arm") or "all"].add(json.dumps(setup, sort_keys=True))
    return sorted(arm for arm, setups in seen.items() if len(setups) > 1)


def table(records: list[dict]) -> str:
    g = groups(records)
    rows = [["Median", *(f"{k} ({len(v)})" for k, v in g.items())]]
    for t in TIMES:
        for key, label in TIMED:
            cells = [med([s[key] if (s := at(r, t)) else None for r in v]) for v in g.values()]
            rows.append([f"{label} at {t // 60}:{t % 60:02d}", *cells])
    for key, label in FINAL:
        rows.append([label, *(med([r["end"][key] if r["end"] else None for r in v])
                              for v in g.values())])
    for name in sorted({u["name"] for r in records for u in r["upgrades"]}):
        cells = []
        for v in g.values():
            done = [u["t"] for r in v for u in r["upgrades"] if u["name"] == name]
            when = f", {statistics.median(done):.0f} s" if done else ""
            cells.append(f"{len(done)}/{len(v)}{when}")
        rows.append([f"Upgrade {name}", *cells])
    head, *body = ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join([head, "|" + "---|" * len(rows[0]), *body]) + "\n"


def main(argv: list[str] | None = None) -> int:
    words = list(sys.argv[1:] if argv is None else argv)
    expect = None
    if words[:1] == ["--expect"]:
        if len(words) < 2 or not words[1].isdigit():
            print("abstain: --expect needs a number of games", file=sys.stderr)
            return 2
        expect, words = int(words[1]), words[2:]
    args = [Path(a) for a in words]
    missing = [str(p) for p in args if not p.exists()]
    records = [] if missing else load(args)
    problem = (
        "not found: " + ", ".join(missing) if missing
        else "no summaries" if not records
        else f"{len(records)} games, expected {expect}" if expect is not None
        and len(records) != expect
        else "mixed setups in arm " + ", ".join(mixed) if (mixed := mixed_arms(records))
        else None
    )
    if problem:
        print(f"abstain: {problem}", file=sys.stderr)
        return 2
    print(table(records), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
