"""Build-order and army timings for the observed player of one extract.py JSONL (engine-free).

Usage: python scripts/replay_view/timings.py <in.jsonl> [--csv OUT.csv]

Prints a table; --csv appends one row (header written when the file is new or empty). Works on
schema 2 exports only (legacy exports abstain, like render.py). Every value is a number or None, and
a None always carries a reason, never a guess.

Rules, all limited by the sample step (default 11 loops, about 0.5 s):
- workers at 3, 5, 8 minutes: the sample nearest that time (render.nearest_frame); peak is the maximum
  of food_workers over all samples.
- townhalls: own structures of the race's townhall types, told apart by exact position. The main is the
  townhall in the first sample. "Natural" is the next townhall to appear at a different position. Start
  is the first sample showing it (under construction). Unit rows carry no build progress, only the
  health fraction, and a structure under construction gains health with build progress. Complete is
  the first sample whose health fraction is at least 0.99 (COMPLETE_HP). A building that never reaches
  it gives None. A Terran Command Center built in base and flown counts as a second townhall when it
  lands, so a Terran "natural" is the second landed Command Center, not necessarily the natural.
- second gas: the second gas building (Assimilator, Refinery, Extractor) to appear at a distinct
  position; time is the first sample showing it.
- army supply at 4, 5, 6 minutes: food_army of the nearest sample.
- contact: render.first_enemy_contact (first enemy unit seen, and first enemy army unit seen), with the
  observer's own food_army in that sample. The enemy may have been present earlier than the bot saw it.
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402

COMPLETE_HP = 0.99
TOWNHALLS = {
    "Protoss": {"NEXUS"},
    "Terran": {"COMMANDCENTER", "ORBITALCOMMAND", "PLANETARYFORTRESS"},
    "Zerg": {"HATCHERY", "LAIR", "HIVE"},
}
GAS = {
    "Protoss": {"ASSIMILATOR", "ASSIMILATORRICH"},
    "Terran": {"REFINERY", "REFINERYRICH"},
    "Zerg": {"EXTRACTOR", "EXTRACTORRICH"},
}
WORKER_MINUTES = (3, 5, 8)
ARMY_MINUTES = (4, 5, 6)
SELF = render.SELF
# One ordered metric list: every header, row and dict of compute_timings follows it.
METRICS = ["workers_3min", "workers_5min", "workers_8min", "peak_workers", "army_4min", "army_5min",
           "army_6min", "natural_start_t", "natural_complete_t", "second_gas_t", "contact_any_t",
           "army_at_contact_any", "contact_army_t", "army_at_contact_army", "contact_army_type"]
CSV_HEAD = (["replay", "map", "player_id", "race", "result", "result_reason", "observed_result",
             "end_shortfall_loops"] + METRICS + ["missing"])


def _fmt(v):
    return "" if v is None else v


def _near(frames, minutes, key, label):
    """(value, reason) of stats[key] at the sample nearest `minutes`."""
    fr = render.nearest_frame(frames, minutes * 60)
    if fr is None:
        return None, f"capture ends before {minutes} min"
    try:
        return fr["stats"][key], None
    except (KeyError, TypeError):
        return None, f"{label} not recorded in this export"


def _race(meta):
    ours, _ = render.players_of(meta)
    race = (ours.get("race") or "").title()
    return race if race in TOWNHALLS else None


def _first_seen(frames, types):
    """{position: [first_t, first_hp, complete_t or None]} for own structures of `types`, in order of
    first appearance. Raises KeyError/IndexError on rows without the unit fields."""
    seen: dict = {}
    for fr in frames:
        for u in fr["units"]:
            if u[0] != SELF or not u[5] or u[1] not in types:
                continue
            rec = seen.setdefault((u[2], u[3]), [fr["t"], u[6], None])
            if rec[2] is None and u[6] >= COMPLETE_HP:
                rec[2] = fr["t"]
    return seen


def _nth_by_start(seen, n):
    order = sorted(seen.items(), key=lambda kv: kv[1][0])
    return order[n] if len(order) > n else None


def compute_timings(meta: dict, frames: list[dict], end: dict | None) -> dict:
    """{name: {"value": v, "reason": None}} or {"value": None, "reason": text} for every metric, always
    in METRICS order whatever the export carries."""
    raw = _compute(meta, frames, end)
    return {n: raw[n] for n in METRICS}


def _compute(meta: dict, frames: list[dict], end: dict | None) -> dict:
    out: dict = {}

    def put(name, value, reason=None):
        out[name] = {"value": value, "reason": None if value is not None else (reason or "not available")}

    race = _race(meta)
    for m in WORKER_MINUTES:
        put(f"workers_{m}min", *_near(frames, m, "food_workers", "workers"))
    try:
        put("peak_workers", max(fr["stats"]["food_workers"] for fr in frames))
    except (KeyError, TypeError):
        put("peak_workers", None, "workers not recorded in this export")
    for m in ARMY_MINUTES:
        put(f"army_{m}min", *_near(frames, m, "food_army", "army supply"))

    no_units = None
    if meta.get("stats_only"):
        no_units = "stats-only export has no unit rows"
    elif not any(fr.get("units") for fr in frames):
        no_units = "export has no unit rows"
    elif race is None:
        no_units = "observed player's race not recorded"
    names = ("natural_start_t", "natural_complete_t", "second_gas_t", "contact_any_t",
             "army_at_contact_any", "contact_army_t", "army_at_contact_army")
    if no_units:
        for n in names:
            put(n, None, no_units)
        out["contact_army_type"] = {"value": None, "reason": no_units}
        return out

    try:
        halls = _first_seen(frames, TOWNHALLS[race])
        main = _nth_by_start(halls, 0)
        if main is None or main[1][0] != frames[0]["t"]:
            for n in ("natural_start_t", "natural_complete_t"):
                put(n, None, "no townhall in the first sample, main unknown")
        else:
            nat = _nth_by_start(halls, 1)
            if nat is None:
                for n in ("natural_start_t", "natural_complete_t"):
                    put(n, None, "no second townhall appeared")
            else:
                put("natural_start_t", nat[1][0])
                put("natural_complete_t", nat[1][2], "second townhall never reached full health")
        gas = _nth_by_start(_first_seen(frames, GAS[race]), 1)
        put("second_gas_t", gas[1][0] if gas else None, "fewer than two gas buildings appeared")
    except (KeyError, IndexError, TypeError):
        for n in ("natural_start_t", "natural_complete_t", "second_gas_t"):
            put(n, None, "unit rows lack the fields needed")

    try:
        c = render.first_enemy_contact(frames)
        by_t = {fr["t"]: fr for fr in frames}

        def army_at(t):
            try:
                return by_t[t]["stats"]["food_army"], None
            except (KeyError, TypeError):
                return None, "army supply not recorded in this export"

        put("contact_any_t", c["any_enemy_t"], "no enemy unit seen")
        put("contact_army_t", c["enemy_army_t"], "no enemy army unit seen")
        out["contact_army_type"] = {"value": c["enemy_army_type"],
                                    "reason": None if c["enemy_army_type"] else "no enemy army unit seen"}
        for t_name, a_name in (("contact_any_t", "army_at_contact_any"),
                               ("contact_army_t", "army_at_contact_army")):
            t = out[t_name]["value"]
            if t is None:
                put(a_name, None, out[t_name]["reason"])
            else:
                put(a_name, *army_at(t))
    except (KeyError, IndexError, TypeError):
        for n in names[3:]:
            put(n, None, "unit rows lack the fields needed")
        out["contact_army_type"] = {"value": None, "reason": "unit rows lack the fields needed"}
    return out


def table(meta: dict, tim: dict) -> str:
    def when(name, v):
        return render.fmt_time(v) if name.endswith("_t") and v is not None else v

    rows = [("replay", meta.get("replay", "")), ("map", meta.get("map_name", "")),
            ("observed player id / race", f"{meta.get('player_id')} / {_race(meta) or 'not recorded'}")]
    for name, d in tim.items():
        v = d["value"]
        rows.append((name, when(name, v) if v is not None else f"None ({d['reason']})"))
    w = max(len(k) for k, _ in rows)
    return "\n".join(f"{k:<{w}}  {v}" for k, v in rows)


def benchmark_result(meta: dict, end: dict | None) -> tuple[str | None, str | None]:
    """(result, reason) for the benchmark CSV. Two-source agreement, no loop tolerance: valid only
    when the end record exists and is not flagged truncated, the terminal observation carries a
    result, the header carries one, and the two are equal. Otherwise None with the reason. Human
    replays often end their observation a few dozen loops before the header duration, so
    render.is_complete (the viewer's conservative check) is not used here; the shortfall is
    reported in the end_shortfall_loops column instead."""
    if not end:
        return None, "no end record"
    if end.get("truncated", False):
        return None, "truncated end record"
    observed, declared = end.get("observed_result"), meta.get("result")
    if not observed:
        return None, "no observation result"
    if not declared:
        return None, "no header result"
    if observed != declared:
        return None, f"conflict: observation {observed}, header {declared}"
    return observed, None


def end_shortfall(meta: dict, end: dict | None):
    """Header duration minus the end record's loop (audit value), or None when either is missing."""
    dur, loop = meta.get("game_duration_loops"), (end or {}).get("loop")
    return dur - loop if dur is not None and loop is not None else None


def csv_row(meta: dict, end: dict | None, tim: dict) -> tuple[list[str], list]:
    """(header, row). `result` is the validated result (benchmark_result), empty with the reason in
    `result_reason` when the end record is truncated or a source is missing or they conflict;
    `observed_result` is the raw terminal observation, kept as audit evidence only."""
    result, note = benchmark_result(meta, end)
    missing = "; ".join(f"{k}: {tim[k]['reason']}" for k in METRICS if tim[k]["value"] is None)
    row = [meta.get("replay", ""), meta.get("map_name", ""), meta.get("player_id"), _race(meta) or "",
           result or "", note or "", (end or {}).get("observed_result") or "",
           _fmt(end_shortfall(meta, end))] + [_fmt(tim[k]["value"]) for k in METRICS] + [missing]
    return list(CSV_HEAD), row


def write_csv(path: Path, head: list[str], row: list) -> None:
    new = not path.is_file() or path.stat().st_size == 0
    if not new:
        with path.open(newline="", encoding="utf-8") as f:
            old = next(csv.reader(f), [])
        if old != head:
            raise ValueError(f"{path.name}: header differs from the current column order; "
                             "refusing to append misaligned values")
    with path.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(head)
        w.writerow(row)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("jsonl", type=Path)
    ap.add_argument("--csv", type=Path, help="append one row to this CSV (header when new)")
    a = ap.parse_args()
    try:
        meta, frames, end = render.load_jsonl(a.jsonl)
    except (OSError, render.ReplayFormatError) as e:
        print(f"abstain: {e}", file=sys.stderr)
        return 2
    tim = compute_timings(meta, frames, end)
    print(table(meta, tim))
    if a.csv:
        try:
            write_csv(a.csv, *csv_row(meta, end, tim))
        except ValueError as e:
            print(f"abstain: {e}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
