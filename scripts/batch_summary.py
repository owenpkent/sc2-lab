"""Resource and upgrade tables for a batch of games, from the .summary.json files of run_local.py.

Usage: python scripts/batch_summary.py <dir or file> ... (a directory means its *.summary.json)

One column per arm and result: medians over games still running at each time, then the totals, then
each upgrade with how many games finished it and when (median).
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
        won = r["result"] == "Victory"
        out[f"{r.get('arm') or 'all'} {'wins' if won else 'losses'}"].append(r)
    return dict(sorted(out.items()))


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
    args = [Path(a) for a in (sys.argv[1:] if argv is None else argv)]
    missing = [str(p) for p in args if not p.exists()]
    records = [] if missing else load(args)
    if missing or not records:
        print(f"abstain: {'not found: ' + ', '.join(missing) if missing else 'no summaries'}",
              file=sys.stderr)
        return 2
    print(table(records), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
