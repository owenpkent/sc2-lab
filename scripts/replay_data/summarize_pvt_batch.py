"""Summarise the human Protoss vs Terran batch timings CSV as a markdown page (stdlib only).

Usage: python3 scripts/replay_data/summarize_pvt_batch.py <pvt_timings.csv> <out.md> [--veryhard-timings FILE]

Per stratum (never pooled), and for Protoss wins and losses (validated result, rows without one in
their own column) separately: games, the median and
interquartile range (inclusive quartiles) of every metric, and how many games each statistic rests
on. A game that failed to play, that ended before a milestone or that never expanded is counted
(the n of n_total in each cell), never dropped silently. v5 values are copied from the development
log on branch bot-v5-validation and from timings.py on the VeryHard win export.
"""
# ruff: noqa: E501
from __future__ import annotations

import argparse
import csv
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pathguard import refuse_alias  # noqa: E402

METRICS = [
    ("workers_3min", "Workers at 3:00", "n"), ("workers_5min", "Workers at 5:00", "n"),
    ("workers_8min", "Workers at 8:00", "n"), ("peak_workers", "Peak workers", "n"),
    ("natural_start_t", "Natural townhall start", "t"),
    ("natural_complete_t", "Natural townhall complete", "t"),
    ("second_gas_t", "Second gas start", "t"),
    ("army_4min", "Army supply at 4:00", "n"), ("army_5min", "Army supply at 5:00", "n"),
    ("army_6min", "Army supply at 6:00", "n"),
    ("contact_army_t", "First enemy army unit seen", "t"),
    ("army_at_contact_army", "Own army supply then", "n"),
]
GROUPS = [("All results", None), ("Protoss wins", "Win"), ("Protoss losses", "Loss"),
          ("No valid result", "none")]
# The wins and losses split uses the validated `result` column of the timings CSV (terminal
# observation, complete capture, no conflict with the header), never the raw or indexed result.
VALID = {"Victory": "Win", "Defeat": "Loss"}


def valid_result(r: dict) -> str:
    """Win, Loss or none (no validated result for this row, including failed games)."""
    return VALID.get(r.get("result") or "", "none")

# v5 development games 11 to 16 (log on branch bot-v5-validation): Nexus start and ready, Probes.
V5_GAMES = [
    (11, "AcropolisLE Hard", "Victory", "3:23", "3:31", "4:42", (22, 30, 44)),
    (12, "AcropolisLE Harder", "Victory", "3:12", "3:19", "4:31", (22, 32, 44)),
    (13, "AcropolisLE VeryHard", "Defeat", "3:21", "3:29", "4:40", (22, 30, 44)),
    (14, "Simple64 Hard", "Victory", "3:16", "3:25", "4:36", (22, 30, 44)),
    (15, "Simple64 Harder", "Victory", "3:15", "3:23", "4:35", (22, 31, 44)),
    (16, "Simple64 VeryHard", "Defeat", "3:18", "3:27", "4:38", (22, 25, None)),
]


def mmss(t: float) -> str:
    t = int(t)  # floor, as render.fmt_time
    return f"{t // 60}:{t % 60:02d}"


def to_s(text: str) -> float:
    m, s = text.split(":")
    return int(m) * 60 + int(s)


def fmt(v: float, kind: str) -> str:
    return mmss(v) if kind == "t" else f"{v:g}"


def stat(values: list[float], total: int, kind: str) -> str:
    if not values:
        return f"none (0 of {total})"
    q = statistics.quantiles(values, n=4, method="inclusive") if len(values) > 1 else [values[0]] * 3
    return (f"{fmt(statistics.median(values), kind)} ({fmt(q[0], kind)} to {fmt(q[2], kind)}) "
            f"{len(values)} of {total}")


def table(rows: list[dict]) -> list[str]:
    cols = []
    for _, res in GROUPS:
        g = [r for r in rows if res is None or valid_result(r) == res]
        cols.append([r for r in g if r["status"] == "ok" and r.get("observed_race") == "Protoss"])
    head = "| Metric | " + " | ".join(f"{n} (n={len(c)})" for (n, _), c in zip(GROUPS, cols)) + " |"
    out = [head, "|---|" + "---|" * len(GROUPS)]
    for key, label, kind in METRICS:
        cells = []
        for c in cols:
            vals = [float(r[key]) for r in c if r[key] != ""]
            cells.append(stat(vals, len(c), kind))
        out.append(f"| {label} | " + " | ".join(cells) + " |")
    return out


def v5_section(veryhard_path: Path | None) -> list[str]:
    med = statistics.median
    out = ["## v5 for comparison", "",
           "From the v5 development log (branch bot-v5-validation), games 11 to 16 against the "
           "built-in AI. Nexus start and ready are the bot's own record; the human natural columns "
           "above come from the health-fraction rule in timings.py, which matched the 71 s Nexus "
           "build time in the pilot.", "",
           "| Game | Opponent | Result | Nexus ordered | Nexus start | Nexus ready | Probes 3, 5, 8 min |",
           "|---|---|---|---|---|---|---|"]
    for g, opp, res, o, s, r, pr in V5_GAMES:
        out.append(f"| {g} | {opp} | {res} | {o} | {s} | {r} | "
                   + ", ".join("n/a" if p is None else str(p) for p in pr) + " |")
    out += ["", f"Medians over the six games: Nexus start {mmss(med(to_s(g[4]) for g in V5_GAMES))}, "
            f"ready {mmss(med(to_s(g[5]) for g in V5_GAMES))}; Probes at 3:00 "
            f"{med(g[6][0] for g in V5_GAMES):g}, at 5:00 {med(g[6][1] for g in V5_GAMES):g}, at 8:00 "
            f"{med(g[6][2] for g in V5_GAMES if g[6][2] is not None):g} (5 games)."]
    if veryhard_path and veryhard_path.is_file():
        row = next(csv.DictReader(veryhard_path.open(encoding="utf-8")))
        out += ["", "The VeryHard win of 2026-12-03 on AcropolisLE (timings.py on its export): workers "
                f"{row['workers_3min']}, {row['workers_5min']}, {row['workers_8min']} at 3, 5, 8 min, "
                f"natural start {mmss(float(row['natural_start_t']))}, natural complete "
                f"{mmss(float(row['natural_complete_t']))}, second gas {mmss(float(row['second_gas_t']))}, "
                f"army supply {row['army_4min']}, {row['army_5min']}, {row['army_6min']} at 4, 5, 6 min."]
    return out


def summary(rows: list[dict], veryhard_path: Path | None = None) -> str:
    strata = sorted({r["stratum"] for r in rows})
    ok = [r for r in rows if r["status"] == "ok"]
    out = ["# Human Protoss vs Terran timing benchmark, 2026-12-04", "",
           "This is a descriptive benchmark of strong human players against human opponents. It is not a "
           "bot evaluation and it banks nothing in LEARNINGS. The numbers are development targets "
           "for v5, not proof that matching them wins at VeryHard.", "",
           "Source: 200 replays drawn with seed 20261204 (build 4.9.2, both MMR at least 4500, Unplugged "
           "split train or none), two strata of 100 that are never pooled: A is Acropolis LE, B is every "
           "other map. Each replay was played back from the Protoss player's side. Cells read `median "
           "(Q1 to Q3) n of N`: n games with the value, N games in the column that played. A value is "
           "missing when the game ended before the milestone, the player never expanded or built the "
           "gas, or no enemy army unit was seen; those games are counted in N and not in n. Times are "
           "game time (Faster, m:ss) and are sampled every 0.5 s.", ""]
    for s in strata:
        rs = [r for r in rows if r["stratum"] == s]
        res = Counter(r["protoss_result"] for r in rs)
        failed = [r for r in rs if r["status"] != "ok"]
        nores = [r for r in rs if r["status"] == "ok" and r["observed_race"] == "Protoss"
                 and valid_result(r) == "none"]
        notp = [r for r in rs if r["status"] == "ok" and r["observed_race"] != "Protoss"]
        out += [f"## Stratum {s}", "",
                f"{len(rs)} sampled, {len(rs) - len(failed)} played, {len(failed)} failed"
                + (f" ({sum(r['status'] == 'unverified' for r in rs)} of them unverified: a "
                   "previous measurement kept but not used)" if any(
                       r["status"] == "unverified" for r in rs) else "")
                + f". Protoss "
                f"results in the sample: {res['Win']} wins, {res['Loss']} losses, "
                f"{len(rs) - res['Win'] - res['Loss']} other. Observed player not Protoss: {len(notp)} (excluded from the table and the validated counts).",
                "", f"Validated results among the {len(rs) - len(failed)} played: "
                f"{sum(valid_result(r) == 'Win' for r in rs if r['status'] == 'ok' and r['observed_race'] == 'Protoss')} wins, "
                f"{sum(valid_result(r) == 'Loss' for r in rs if r['status'] == 'ok' and r['observed_race'] == 'Protoss')} losses, "
                f"{len(nores)} without a valid result"
                + (" (" + "; ".join(f"{n} {k}" for k, n in Counter(
                    r.get("result_reason") or "not recorded" for r in nores).most_common()) + ")"
                   if nores else "") + ". The wins and losses columns use only the validated result.",
                ""]
        out += table(rs) + [""]
    out += v5_section(veryhard_path)
    out += ["", f"Played in all: {len(ok)} of {len(rows)}."]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("timings_csv", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--veryhard-timings", type=Path, help="one-row timings.py CSV of the VeryHard win")
    a = ap.parse_args()
    refuse_alias(a.out, a.timings_csv, *([a.veryhard_timings] if a.veryhard_timings else []),
                 what="input")
    with a.timings_csv.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        print("abstain: no rows", file=sys.stderr)
        return 2
    if "result" not in rows[0]:
        print("abstain: the timings CSV has no validated `result` column, regenerate it", file=sys.stderr)
        return 2
    a.out.write_text(summary(rows, a.veryhard_timings), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
