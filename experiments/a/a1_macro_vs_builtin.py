"""A1 harness: scripted Protoss macro bot vs the built-in Terran AI, levels 1 to 7, two maps.

Spec: experiments/a/a1_macro_vs_builtin.md (the pre-registration). Modes:
  --quick  offline checks of the pure logic (control C2); needs no game.
  --full   plays the registered batch one game at a time; fails closed unless frozen, the
           registration hash matches, and the determinism evidence (D0) records a completed
           comparison at code identical to the freeze commit.
  --full --restart --reason "<text>"  keeps the completed stages of a partial results file, moves
           it to _evidence/a1_partial_<n>.csv, logs the restart (reason, discarded outcomes) and
           replays the affected stage in full. For a harness failure only; at most 3 per batch.
  --registration-hash  prints the sha256 of the registered text and exits.
  --determinism  plays development seed 999 twice and compares; same preflight minus the title.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import random
import re
import statistics
import subprocess
import sys
import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bots.helpers import wilson_interval  # noqa: E402

HARNESS_REL = "experiments/a/a1_macro_vs_builtin.py"
PREREG = Path(__file__).with_name("a1_macro_vs_builtin.md")
RESULTS_CSV = Path(__file__).with_name("a1_macro_vs_builtin_results.csv")
EVIDENCE_DIR = Path(__file__).with_name("_evidence")
CRASH_LOG = EVIDENCE_DIR / "a1_crash_log.txt"
DETERMINISM_FILE = EVIDENCE_DIR / "a1_determinism.txt"
RESTART_LOG = EVIDENCE_DIR / "a1_restart_log.txt"
REPLAY_DIR = ROOT / "replays" / "a1"

LEVELS = (1, 2, 3, 4, 5, 6, 7)  # python-sc2 Difficulty values VeryEasy..VeryHard
LEVEL_NAMES = {
    1: "VeryEasy", 2: "Easy", 3: "Medium", 4: "MediumHard", 5: "Hard", 6: "Harder", 7: "VeryHard",
}
MAPS = ("Simple64", "AcropolisLE")
GAMES_PER_MAP = 25
EVAL_SEED_START = 1000
CONTROL_SEED_START = 1350
CONTROL_GAMES = 5
CONTROL_LEVEL = 1
CONTROL_MAP = "Simple64"
C1B_SEED_START = 1355  # positive control: macro bot vs the do-nothing bot, must win all
C1B_GAMES = 3
DEV_DETERMINISM_SEED = 999  # development range (0..999); never an evaluation seed
C3_SEED = 4242
C3_N = 10
TITLE_RE = re.compile(r"^# A1: .* \(FROZEN \d{4}-\d{2}-\d{2}\)$")
GAME_TIME_LIMIT_S = 30 * 60  # python-sc2 run_game(game_time_limit=...) is in game seconds
EARLY_STOP_UPPER = 0.2
LSTAR_LOWER = 0.5
K1_CRASH_RATE = 0.05
MAX_BATCH_RESTARTS = 3
MIN_REASON_CHARS = 10
FAST_WIN_S = 15 * 60  # secondary measure: wins within 15 minutes of game time

WIN, LOSS, TIE, UNDECIDED, CRASH = "win", "loss", "tie", "undecided", "crash"
OUTCOMES = (WIN, LOSS, TIE, UNDECIDED, CRASH)
CSV_FIELDS = (
    "kind", "seed", "map", "level", "opponent", "start_pos", "enemy_start_pos", "result",
    "game_length_s", "crash", "sc2_base_build", "sc2_ping_build", "burnysc2_version",
    "bot_commit",
)


@dataclass(frozen=True)
class GamePlan:
    kind: str  # "eval", "C1", "C1b" or "det"
    seed: int
    map_name: str
    level: int
    index: int  # game index within (level, map)


# ---------------------------------------------------------------- pure logic

def map_result(result: object) -> str:
    """Map a python-sc2 Result (or its name, or None for a crash) to a registered outcome.

    Victory is a win; Defeat is a loss; Tie and Undecided are counted separately (both are
    losses for the win rate); None means a crash: run_game raised (crash, connection loss or
    python-sc2's own timeout error), a loss reported apart.
    """
    if result is None:
        return CRASH
    name = getattr(result, "name", result)
    table = {"Victory": WIN, "Defeat": LOSS, "Tie": TIE, "Undecided": UNDECIDED}
    if name not in table:
        raise ValueError(f"unknown result: {result!r}")
    return table[name]


def eval_plan() -> list[GamePlan]:
    """Seeds 1000..1349 in order of (level, map, game index)."""
    plan: list[GamePlan] = []
    seed = EVAL_SEED_START
    for level in LEVELS:
        for map_name in MAPS:
            for i in range(GAMES_PER_MAP):
                plan.append(GamePlan("eval", seed, map_name, level, i))
                seed += 1
    return plan


def control_plan() -> list[GamePlan]:
    return [
        GamePlan("C1", CONTROL_SEED_START + i, CONTROL_MAP, CONTROL_LEVEL, i)
        for i in range(CONTROL_GAMES)
    ]


def c1b_plan() -> list[GamePlan]:
    return [GamePlan("C1b", C1B_SEED_START + i, CONTROL_MAP, 0, i) for i in range(C1B_GAMES)]


def c1_void(outcomes: Sequence[str]) -> bool:
    """C1 voids the batch unless all 5 games are a loss (a Defeat); Tie, Undecided, crash or a
    win void it (K2 extended)."""
    return len(outcomes) != CONTROL_GAMES or any(o != LOSS for o in outcomes)


def c1b_void(outcomes: Sequence[str]) -> bool:
    """C1b (macro bot vs do-nothing bot) voids the batch unless all 3 games are wins."""
    return len(outcomes) != C1B_GAMES or any(o != WIN for o in outcomes)


def sample_c3_wins(wins: Sequence, n: int = C3_N, seed: int = C3_SEED) -> list:
    """C3 audit sample: up to n wins drawn uniformly (seeded) from all eval wins at all levels;
    fewer if fewer exist. Input order does not matter (sorted by repr first)."""
    pool = sorted(wins, key=repr)
    return random.Random(seed).sample(pool, min(n, len(pool)))


def compare_determinism(a: Mapping, b: Mapping) -> dict[str, bool]:
    """Compare two rows of the same seed on result, game length, own and enemy start position."""
    same = {
        "result": a["result"] == b["result"],
        "game_length_s": a["game_length_s"] == b["game_length_s"],
        "start_pos": a["start_pos"] == b["start_pos"],
        "enemy_start_pos": a["enemy_start_pos"] == b["enemy_start_pos"],
    }
    same["reproducible"] = all(same.values()) and a["result"] != CRASH
    # A crashed run compares nothing: D0 is then not recorded, which is different from two
    # completed games that differ (registered outcome: seeds are reported as labels).
    same["completed"] = CRASH not in (a["result"], b["result"])
    return same


def tally(outcomes: Sequence[str]) -> dict[str, int]:
    counts = {o: 0 for o in OUTCOMES}
    for o in outcomes:
        counts[o] += 1
    counts["games"] = len(outcomes)
    return counts


def level_interval(outcomes: Sequence[str]) -> tuple[float, float]:
    """95 per cent Wilson interval on wins/games; ties, undecided and crashes are losses."""
    return wilson_interval(sum(o == WIN for o in outcomes), len(outcomes))


def l_star(by_level: Mapping[int, Sequence[str]]) -> int:
    """Highest level L such that every level 1..L was played and has a pooled Wilson lower
    bound above 0.5; 0 if level 1 fails. A pass above a failed level does not count."""
    best = 0
    for level in LEVELS:
        outs = by_level.get(level)
        if not outs or level_interval(outs)[0] <= LSTAR_LOWER:
            break
        best = level
    return best


def early_stop(outcomes: Sequence[str]) -> bool:
    """True if a finished level ends with Wilson upper bound below 0.2 (skip higher levels)."""
    return level_interval(outcomes)[1] < EARLY_STOP_UPPER


def apply_early_stop(
    by_level: Mapping[int, Sequence[str]],
) -> tuple[dict[int, Sequence[str]], list[int]]:
    """Walk levels ascending; return the levels kept and the levels recorded as not played."""
    kept: dict[int, Sequence[str]] = {}
    for level in sorted(by_level):
        kept[level] = by_level[level]
        if early_stop(by_level[level]):
            return kept, [lv for lv in LEVELS if lv > level]
    return kept, []


def kill_k1(outcomes: Sequence[str]) -> bool:
    """K1: crash rate strictly above 5 per cent of games."""
    return bool(outcomes) and sum(o == CRASH for o in outcomes) / len(outcomes) > K1_CRASH_RATE


def kill_k2(control_outcomes: Sequence[str]) -> bool:
    """K2: the do-nothing control won any game."""
    return any(o == WIN for o in control_outcomes)


def title_is_frozen(text: str) -> bool:
    """Only a first line of the exact form '# A1: ... (FROZEN YYYY-MM-DD)' counts as frozen."""
    first = text.splitlines()[0] if text.strip() else ""
    return TITLE_RE.match(first) is not None


def frozen_section(text: str) -> str:
    m = re.search(r"^## Frozen values[ \t]*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return m.group(1) if m else ""


def frozen_map_hashes(text: str) -> dict[str, str]:
    """Read '- <Map> sha256: <64 hex>' lines from the Frozen values section only."""
    section = frozen_section(text)
    out: dict[str, str] = {}
    for name in MAPS:
        h = re.search(rf"^- {name} sha256: ([0-9a-fA-F]{{64}})[ \t]*$", section, re.M)
        if h:
            out[name] = h.group(1).lower()
    return out


def frozen_commit(text: str) -> str:
    """Read 'Commit at freeze: <40 hex>' from the Frozen values section; '' if absent."""
    m = re.search(r"Commit at freeze:[ \t]*([0-9a-f]{40})\b", frozen_section(text))
    return m.group(1) if m else ""


GAME_VERSION_RE = re.compile(r"^- StarCraft II game version:[ \t]*(Base[0-9]+)[ \t]*$", re.M)


def frozen_game_version(text: str) -> str:
    """Read '- StarCraft II game version: Base<digits>' from the Frozen values section; '' when
    it is missing or malformed (anything but the exact base build folder name)."""
    m = GAME_VERSION_RE.search(frozen_section(text))
    return m.group(1) if m else ""


def game_version_problem(text: str, installed: str) -> str | None:
    """Refusal message unless the frozen game version is well formed and equals the installed
    base build folder name (`sc2_base_build`)."""
    want = frozen_game_version(text)
    if not want:
        return ("the frozen 'StarCraft II game version' is missing or malformed (it must read "
                "exactly Base<digits>, the base build folder name)")
    if want != installed:
        return f"installed StarCraft II build {installed or 'none'} differs from frozen {want}"
    return None


def d0_ping_build(text: str | None) -> str:
    """The single 'sc2_ping_build: <value>' line of the D0 file; '' unless there is exactly one."""
    found = re.findall(r"^sc2_ping_build: (\S+)[ \t]*$", text or "", re.MULTILINE)
    return found[0] if len(found) == 1 else ""


def ping_build_problem(
    d0: str, first: str | None, got: object, crashed: bool = False
) -> str | None:
    """Ping build consistency. `first` is None for the first game of the batch, which must equal
    D0's; every later game must equal the first game's. A crashed game that recorded no ping
    build compares nothing."""
    got_s = str(got if got is not None else "").strip()
    if not got_s:
        return None if crashed else "a game recorded no sc2_ping_build"
    if first is None:
        if got_s != d0:
            return f"the first game's ping build {got_s} differs from D0's {d0 or 'none'}"
        return None
    if got_s != first:
        return f"ping build {got_s} differs from the first game's {first}"
    return None


POST_FREEZE_HEADING = "## Post-freeze record"
HASH_LINE = re.compile(r"^Registration sha256:[ \t]*(\S*)[ \t]*$", re.MULTILINE)
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")


def registered_span(text: str) -> str:
    """The registered text: from the first line starting with `## ` up to (not including) the
    line that is exactly `## Post-freeze record`, or to the end. Line endings are normalised to
    LF and trailing whitespace is stripped per line and from the end of the span."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    start = next((i for i, ln in enumerate(lines) if ln.startswith("## ")), None)
    if start is None:
        return ""
    end = next((i for i in range(start, len(lines)) if lines[i] == POST_FREEZE_HEADING),
               len(lines))
    return "\n".join(lines[start:end]).rstrip()


def registration_hash(text: str) -> str:
    return hashlib.sha256(registered_span(text).encode("utf-8")).hexdigest()


def registration_hash_problem(text: str) -> str | None:
    """None when the recorded `Registration sha256:` header line matches the registered span."""
    head = text.replace("\r\n", "\n").split("\n## ", 1)[0]
    found = HASH_LINE.findall(head)
    if len(found) != 1 or not found[0]:
        return "Registration sha256 line is missing from the header (run --registration-hash)"
    if HEX64.match(found[0]) is None:
        return f"Registration sha256 is not 64 lowercase hex: {found[0]!r}"
    if found[0] != registration_hash(text):
        return ("the registered text differs from its recorded Registration sha256 "
                "(edited after the freeze)")
    return None


def build_number(base_name: str) -> str:
    """The digits of a 'Base<digits>' folder name ('' when there are none)."""
    return re.sub(r"\D", "", base_name or "")


def d0_build_problem(ping: str, frozen_version: str) -> str | None:
    """Refusal message unless D0's engine ping build equals the number in the frozen
    'Base<digits>' game version. D0 and the batch compare ping builds only with each other, so
    this is what ties them to the build the registration froze."""
    ok = re.fullmatch(r"Base[0-9]+", frozen_version or "") is not None
    if not ok:
        return "the frozen game version is missing or malformed, so D0's ping build is unchecked"
    want = build_number(frozen_version)
    if str(ping).strip() != want:
        return (f"D0 recorded ping build {str(ping).strip() or 'none'}, but the frozen game "
                f"version {frozen_version} means build {want}; rerun D0 against the frozen build")
    return None


def determinism_problem(
    text: str | None, freeze_commit: str, same_code: Callable[[str, str], bool],
    frozen_version: str | None = None,
) -> str | None:
    """Refusal message unless the D0 file records a completed comparison (both games finished)
    with one `reproducible:` outcome, at a commit whose bots/ and harness file are identical to
    the freeze commit's (`same_code(a, b)` answers that; the caller supplies git, tests supply a
    stub). When `frozen_version` (the frozen 'Base<digits>') is given, D0's ping build must equal
    its number. `reproducible: False` is accepted: the registration reports it (seeds are then
    labels, not a replay guarantee). A crashed, stale or unreadable D0 is not."""
    if text is None:
        return f"{DETERMINISM_FILE.name} missing; record D0 (--determinism) first."
    rep = re.findall(r"^reproducible: (True|False)[ \t]*$", text, re.MULTILINE)
    if len(rep) != 1:
        return f"{DETERMINISM_FILE.name} does not record one 'reproducible:' outcome (rerun D0)."
    if re.findall(r"^completed: (True|False)[ \t]*$", text, re.MULTILINE) != ["True"]:
        return f"{DETERMINISM_FILE.name}: a D0 game crashed or did not finish; rerun D0."
    if not d0_ping_build(text):
        return (f"{DETERMINISM_FILE.name} has no single 'sc2_ping_build:' line (rerun D0; the "
                "two D0 games must report one ping build).")
    if frozen_version is not None:
        why = d0_build_problem(d0_ping_build(text), frozen_version)
        if why:
            return f"{DETERMINISM_FILE.name}: {why}."
    com = re.findall(r"^commit: (\S+)[ \t]*$", text, re.MULTILINE)
    if len(com) != 1 or HEX40.match(com[0]) is None:
        return f"{DETERMINISM_FILE.name} has no single 40-hex 'commit:' line (rerun D0)."
    if com[0] != freeze_commit and not same_code(com[0], freeze_commit):
        return (f"D0 was recorded at {com[0][:7]}, whose bots/ or harness differ from the freeze "
                f"commit {freeze_commit[:7]}; rerun D0.")
    return None


def dirty_paths(porcelain: str) -> list[str]:
    """Paths from 'git status --porcelain' that break the clean-tree rule: anything under bots/
    or experiments/a/ except the results CSV and experiments/a/_evidence/."""
    bad = []
    for line in porcelain.splitlines():
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ")[-1]
        if path.startswith("experiments/a/_evidence/") or path == (
            f"experiments/a/{RESULTS_CSV.name}"
        ):
            continue
        if path.startswith(("bots/", "experiments/a/")):
            bad.append(path)
    return bad


def batch_stages() -> list[tuple[str, list[GamePlan]]]:
    """The registered stages in playing order: C1, C1b, then levels 1..7 ('L1'..'L7')."""
    plan = eval_plan()
    return [("C1", control_plan()), ("C1b", c1b_plan())] + [
        (f"L{lv}", [g for g in plan if g.level == lv]) for lv in LEVELS
    ]


class RestartRefused(Exception):
    """A restart the harness will not make (the cap); raised before anything changes."""


def reason_problem(reason: str | None) -> str | None:
    """Refusal message unless `reason` is one line of at least MIN_REASON_CHARS characters."""
    raw = reason or ""
    if "\n" in raw or "\r" in raw:
        return "--reason must be one line (no newline)"
    if len(raw.strip()) < MIN_REASON_CHARS:
        return (f"--restart needs --reason \"<text>\" of at least {MIN_REASON_CHARS} characters "
                "saying which harness failure this restart repairs")
    return None


def clean_reason(reason: str) -> str:
    """The reason as logged: stripped, double quotes turned into single quotes."""
    return reason.strip().replace('"', "'")


def drop_torn_last(
    rows: Sequence[Mapping], ends_with_newline: bool
) -> tuple[list[Mapping], int]:
    """(rows without a torn final row, 1 if one was dropped else 0). Only the last row can be a
    game that did not finish writing. It is torn when the file does not end with a line
    terminator (a row is written whole, so a complete one ends with a newline; a cut can still
    leave every column filled), or when `row_problem` reports anything for it. An invalid row
    anywhere else is left for restart_split, which refuses."""
    if rows and (not ends_with_newline or row_problem(rows[-1])):
        return list(rows[:-1]), 1
    return list(rows), 0


def first_ping_failure(rows: Sequence[Mapping], d0: str) -> int | None:
    """Index of the first row that fails the ping rule against D0's ping build (a non-crash row
    with no ping build, or any row whose ping build differs from D0's; a crashed row with an
    empty ping build is not a failure), or None. `run()` writes the offending row before it
    aborts, so a restart must cut from here, whatever stage the row closes."""
    for i, row in enumerate(rows):
        if ping_build_problem(d0, d0, row.get("sc2_ping_build"), row.get("result") == CRASH):
            return i
    return None


def row_problem(row: Mapping) -> str | None:
    """Why a results row is invalid, or None: every column present, a registered result, and the
    crash column equal to int(result == crash) (as play_one writes it)."""
    if None in row:
        return "it has cells beyond the header"
    for col in CSV_FIELDS:
        if row.get(col) is None:
            return f"column {col} is missing"
    if row["result"] not in OUTCOMES:
        return f"result {row['result']!r} is not one of {OUTCOMES}"
    want = str(int(row["result"] == CRASH))
    if str(row["crash"]).strip() != want:
        return f"crash column {row['crash']!r} disagrees with result {row['result']!r}"
    return None


def restart_line(
    stamp: str, head: str, n_partial: int, kept_rows: int, start: str, archive: str, n: int,
    discarded: Sequence[Mapping], torn: int, reason: str, ping_failed: int = 0,
) -> str:
    """One restart log entry: key=value fields, the reason quoted last. The discarded outcome
    counts cover every row of the partial file that is not kept; a torn row is counted in
    `torn_rows` and in `discarded_rows` only."""
    d = tally([r["result"] for r in discarded])
    return (f"{stamp} head={head} partial_rows={n_partial} kept_rows={kept_rows} "
            f"replayed_stage={start} partial_file={archive} n={n} discarded_stage={start} "
            f"discarded_rows={len(discarded) + torn} discarded_wins={d[WIN]} "
            f"discarded_losses={d[LOSS]} discarded_ties={d[TIE]} "
            f"discarded_undecided={d[UNDECIDED]} discarded_crashes={d[CRASH]} "
            f"torn_rows={torn} ping_failed_rows={ping_failed} reason=\"{clean_reason(reason)}\"\n")


def restart_lines(log_text: str | None) -> list[str]:
    """The restart log entries, one per non-blank line."""
    return [ln.strip() for ln in (log_text or "").splitlines() if ln.strip()]


def _refuse_split(why: str) -> tuple[list[dict], None, str]:
    return [], None, why


def plan_problem(rows: Sequence[Mapping]) -> str | None:
    """Why `rows` are not a prefix of the registered game order, or None: more rows than planned
    games, an invalid row (`row_problem`), or a row whose kind, seed, map or level is not the
    planned game at that position (an unplanned or duplicate game, or games out of order). This
    is checked on every complete row of a partial file before anything else is decided: a row
    that also fails the ping rule is still a row the plan must contain."""
    flat = [g for _, games in batch_stages() for g in games]
    if len(rows) > len(flat):
        return f"{len(rows)} rows, but the plan has only {len(flat)} games"
    seen: set[int] = set()
    for i, row in enumerate(rows):
        bad_row = row_problem(row)
        if bad_row:
            return f"row {i + 1} is invalid: {bad_row}"
        try:
            key = (row["kind"], int(row["seed"]), row["map"], int(row["level"]))
        except (KeyError, TypeError, ValueError):
            return f"row {i + 1} is unreadable (kind, seed, map or level)"
        g = flat[i]
        if key != (g.kind, g.seed, g.map_name, g.level):
            why = "duplicate game" if key[1] in seen else "game does not match the plan"
            return f"row {i + 1} ({key[0]} seed {key[1]}): {why}; expected {g.kind} seed {g.seed}"
        seen.add(key[1])
    return None


def restart_split(
    rows: Sequence[Mapping],
    meta: Mapping[str, str],
    same_code: Callable[[str, str], bool],
) -> tuple[list[dict], str | None, str | None]:
    """Split a partial results file for `--full --restart`: (kept_rows, next_stage, problem).

    `rows` are the CSV rows in file order, with a torn final row already dropped (see
    `drop_torn_last`); any invalid row left (`row_problem`) refuses the restart and is named.
    The rows must be a prefix of the registered game
    order (same games, same seeds). Every stage whose rows are complete is kept; the first
    incomplete stage (named in next_stage: 'C1', 'C1b' or 'L1'..'L7') and everything after it
    is replayed in full. Fails closed (kept_rows empty, next_stage None, problem set) when a row
    does not match the plan, a kept control stage is void, a kept level already triggers the
    early stop, every stage is complete, or kept rows disagree on game or python-sc2 version or
    were written by other code (`same_code(row_commit, current_commit)`; `meta` carries the
    current sc2_base_build, burnysc2_version and bot_commit)."""
    stages = batch_stages()
    why = plan_problem(rows)
    if why:
        return _refuse_split(why)
    kept: list[dict] = []
    next_stage: str | None = None
    for name, games in stages:
        chunk = list(rows[len(kept):len(kept) + len(games)])
        if len(chunk) < len(games):
            next_stage = name  # first incomplete stage, possibly with zero rows
            break
        kept.extend(dict(r) for r in chunk)
        outs = [r.get("result", "") for r in chunk]
        if name == "C1" and (c1_void(outs) or kill_k2(outs)):
            return _refuse_split("C1 is complete and void (not all Defeat): the batch is void "
                                 "(K2), not restartable")
        if name == "C1b" and c1b_void(outs):
            return _refuse_split("C1b is complete and void (not 3 wins): the batch is void, "
                                 "not restartable")
        if name.startswith("L") and early_stop(outs):
            return _refuse_split(f"{name} is complete and triggers the early stop: the batch "
                                 "is finished, nothing to restart")
    if next_stage is None:
        return _refuse_split("every stage is complete: the batch is finished, nothing to restart")
    for col in ("sc2_base_build", "burnysc2_version"):
        found = {str(r.get(col, "")) for r in kept}
        if found and found != {str(meta.get(col, ""))}:
            return _refuse_split(f"kept rows disagree with the current run on {col}: "
                                 f"{sorted(found)} vs {meta.get(col)!r}")
    pings = {str(r.get("sc2_ping_build", "")) for r in kept} - {""}
    if len(pings) > 1:
        return _refuse_split(f"kept rows disagree on sc2_ping_build: {sorted(pings)}")
    here = str(meta.get("bot_commit", ""))
    for c in sorted({str(r.get("bot_commit", "")) for r in kept}):
        if c != here and not same_code(c, here):
            return _refuse_split(f"kept rows were written at {c[:7] or 'no commit'}, whose "
                                 f"bots/ or harness differ from the current {here[:7]}")
    return kept, next_stage, None


def restart_count(log_text: str | None) -> int:
    """Restarts so far: non-blank lines in the restart log."""
    return sum(1 for ln in (log_text or "").splitlines() if ln.strip())


PENDING_NAME = "a1_restart_pending.json"


def _first_free(prefix: str, suffix: str) -> Path:
    n = 1
    while (EVIDENCE_DIR / f"{prefix}{n}{suffix}").exists():
        n += 1
    return EVIDENCE_DIR / f"{prefix}{n}{suffix}"


def rotate_previous_batch() -> list[str]:
    """Called when a new batch starts: the restart log (if it has entries) and a leftover pending
    restart record belong to an earlier batch. Move them to the first free
    `a1_restart_log_prev_<n>.txt` and `a1_restart_pending_prev_<n>.json` under _evidence/ so the
    three-restart cap and the end report count the new batch only. Returns the new names."""
    moved: list[str] = []
    if RESTART_LOG.exists() and restart_count(
            RESTART_LOG.read_text(encoding="utf-8", errors="replace")):
        dest = _first_free("a1_restart_log_prev_", ".txt")
        os.replace(RESTART_LOG, dest)
        moved.append(dest.name)
    pending = EVIDENCE_DIR / PENDING_NAME
    if pending.exists():
        dest = _first_free("a1_restart_pending_prev_", ".json")
        os.replace(pending, dest)
        moved.append(dest.name)
    return moved
PENDING_KEYS = {"line", "n", "archive", "original_sha256", "staged_sha256", "log_offset"}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_pending(path: Path) -> dict | None:
    """The pending restart record, or None when there is none. A file that is not there is
    absence. A file whose JSON is incomplete is also absence: the record is written once, before
    the swap, so an incomplete one means that write was interrupted and nothing was swapped.
    Any other read error (a locked file, a permission error) is raised: the record may be
    intact, and it is the only link from the log to the archive holding the discarded rows."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    try:
        rec = json.loads(text)
    except ValueError:
        return None
    return rec if isinstance(rec, dict) and PENDING_KEYS <= set(rec) else None


def _log_restart(lf, line: bytes, offset: int) -> None:
    """Write one complete entry at `offset`, the end of the log before this restart. Cutting
    back to the offset first removes what an interrupted write of the same entry left."""
    lf.truncate(offset)
    lf.seek(0, os.SEEK_END)
    lf.write(line)
    lf.flush()
    os.fsync(lf.fileno())


def commit_restart(
    n_partial: int, kept: Sequence[Mapping], start: str, head: str,
    discarded: Sequence[Mapping] = (), torn: int = 0, reason: str = "", ping_failed: int = 0,
) -> tuple[int, str]:
    """Make a restart durable without ever leaving the batch without its results file, and
    without ever leaving a swapped file whose archive the log does not name.

    Order: open the restart log (an unwritable log stops everything before a byte changes),
    archive a copy of the partial file, stage the header plus the kept rows under `_evidence/`,
    write a pending record (the log line to come, where in the log it goes, and the hashes of the
    original and the staged file), atomically replace the active results file, write the log
    line, delete the pending record. A failure before the replace leaves the active file exactly
    as it was; the retry reuses the archive that attempt left behind. A failure after the
    replace leaves the kept rows active and the pending record on disk; the retry writes that
    same log entry (whole, even if part of it was written before), so the archive holding the
    discarded rows is always the one the log names. A new restart beyond MAX_BATCH_RESTARTS
    logged entries raises RestartRefused before anything changes; finishing a pending entry is
    not a new restart and is never blocked. Returns (n, archive)."""
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    pending_path = EVIDENCE_DIR / PENDING_NAME
    data = RESULTS_CSV.read_bytes()
    with RESTART_LOG.open("ab+") as lf:
        lf.seek(0)
        log_bytes = lf.read()
        logged = log_bytes.decode("utf-8", errors="replace")
        pending = _read_pending(pending_path)
        if pending and _sha(data) == pending["staged_sha256"]:
            # The swap of an earlier attempt went through; only its log entry is owed.
            line = str(pending["line"]).encode("utf-8")
            offset = min(int(pending["log_offset"]), len(log_bytes))
            if log_bytes[offset:] != line:
                _log_restart(lf, line, offset)
            pending_path.unlink()
            return int(pending["n"]), str(pending["archive"])
        if pending and _sha(data) != pending["original_sha256"]:
            raise OSError(f"{PENDING_NAME} matches neither the partial file nor its kept rows; "
                          "inspect _evidence/ before restarting")
        if restart_count(logged) >= MAX_BATCH_RESTARTS:
            raise RestartRefused(
                f"this batch has already used its {MAX_BATCH_RESTARTS} restarts "
                f"(MAX_BATCH_RESTARTS); a further restart needs a dated amendment under "
                f"\"Post-freeze record\" in the registration")
        pending_path.unlink(missing_ok=True)  # written before a swap that never happened
        n = 1
        while (EVIDENCE_DIR / f"a1_partial_{n}.csv").exists():
            n += 1
        prev = EVIDENCE_DIR / f"a1_partial_{n - 1}.csv"
        if n > 1 and prev.name not in logged and prev.read_bytes() == data:
            n -= 1  # left by a failed attempt at this same restart
        archive = EVIDENCE_DIR / f"a1_partial_{n}.csv"
        if not archive.exists():
            archive.write_bytes(data)
        staged = EVIDENCE_DIR / "a1_results_staged.csv"
        with staged.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(kept)
            fh.flush()
            os.fsync(fh.fileno())
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        line = restart_line(stamp, head, n_partial, len(kept), start, archive.name, n,
                            discarded, torn, reason, ping_failed)
        with pending_path.open("w", encoding="utf-8") as pf:
            json.dump({"line": line, "n": n, "archive": archive.name,
                       "original_sha256": _sha(data),
                       "staged_sha256": _sha(staged.read_bytes()),
                       "log_offset": len(log_bytes)}, pf)
            pf.flush()
            os.fsync(pf.fileno())
        os.replace(staged, RESULTS_CSV)
        _log_restart(lf, line.encode("utf-8"), len(log_bytes))
        pending_path.unlink()
    return n, archive.name


def per_map_table(rows: Sequence[Mapping]) -> list[dict]:
    """Registered secondary reporting. For each level with evaluation games: pooled wins, games
    and Wilson interval, the same for each map, and `map_dependent`, True when the two per-map
    intervals do not overlap. Descriptive: it changes no pass, fail or kill criterion."""

    def cell(sub: Sequence[Mapping]) -> dict:
        outs = [r["result"] for r in sub]
        lo, hi = level_interval(outs) if outs else (0.0, 1.0)
        return {"wins": sum(o == WIN for o in outs), "games": len(outs), "lo": lo, "hi": hi}

    table = []
    for level in LEVELS:
        evals = [r for r in rows if r["kind"] == "eval" and int(r["level"]) == level]
        if not evals:
            continue
        maps = {m: cell([r for r in evals if r["map"] == m]) for m in MAPS}
        a, b = (maps[m] for m in MAPS)
        apart = bool(a["games"] and b["games"]) and (a["lo"] > b["hi"] or b["lo"] > a["hi"])
        table.append({"level": level, "pooled": cell(evals), "maps": maps,
                      "map_dependent": apart})
    return table


def format_per_map(table: Sequence[Mapping], lstar: int) -> list[str]:
    """One line per level: pooled and per-map wins/games with Wilson intervals to three
    decimals (a pooled lower bound of 0.501 has to read as a pass), then the levels L* rests on
    that are map-dependent."""

    def show(name: str, c: Mapping) -> str:
        return f"{name} {c['wins']}/{c['games']} [{c['lo']:.3f}, {c['hi']:.3f}]"

    lines = []
    for t in table:
        parts = [show("pooled", t["pooled"])] + [show(m, t["maps"][m]) for m in MAPS]
        lines.append(f"level {t['level']}: " + "; ".join(parts)
                     + ("; MAP-DEPENDENT" if t["map_dependent"] else ""))
    flagged = [t["level"] for t in table if t["map_dependent"] and t["level"] <= lstar]
    if flagged:
        lines.append(f"L* = {lstar} rests on map-dependent levels {flagged}: look at the weaker "
                     "map's losses first.")
    return lines


def _game_seconds(row: Mapping) -> float | None:
    """`game_length_s` is game time in seconds (python-sc2 `bot.time`, game_loop / 22.4,
    rounded to 0.1); None when it is absent or unreadable."""
    try:
        return float(row["game_length_s"])
    except (KeyError, TypeError, ValueError):
        return None


def length_summary(rows: Sequence[Mapping]) -> list[dict]:
    """Registered secondary measures, per level with evaluation games: the median game length
    in game seconds over games that did not crash (a crash records no length), and the number of
    wins whose game length is at most 15 minutes of game time. Descriptive only."""
    table = []
    for level in LEVELS:
        evals = [r for r in rows if r["kind"] == "eval" and int(r["level"]) == level]
        if not evals:
            continue
        lengths = [s for r in evals if r["result"] != CRASH
                   and (s := _game_seconds(r)) is not None]
        wins = [r for r in evals if r["result"] == WIN]
        fast = [r for r in wins if (s := _game_seconds(r)) is not None and s <= FAST_WIN_S]
        table.append({"level": level, "games": len(evals), "timed_games": len(lengths),
                      "median_s": statistics.median(lengths) if lengths else None,
                      "wins": len(wins), "wins_within_15min": len(fast)})
    return table


def format_lengths(table: Sequence[Mapping]) -> list[str]:
    lines = []
    for t in table:
        med = "n/a" if t["median_s"] is None else f"{t['median_s']:.1f} s"
        lines.append(f"level {t['level']}: median game length {med} (game time, "
                     f"{t['timed_games']} of {t['games']} games, crashes excluded); "
                     f"wins within 15 min {t['wins_within_15min']}/{t['wins']}")
    return lines


# ------------------------------------------------------------- offline checks

def quick() -> int:
    fails: list[str] = []

    def check(name: str, cond: bool) -> None:
        print(f"{'PASS' if cond else 'FAIL'} {name}")
        if not cond:
            fails.append(name)

    class R:  # stand-in for sc2.data.Result members
        def __init__(self, name: str) -> None:
            self.name = name

    mapped = [map_result(R(n)) for n in ("Victory", "Defeat", "Tie", "Undecided")]
    check("result mapping", mapped == [WIN, LOSS, TIE, UNDECIDED] and map_result(None) == CRASH)
    lo, hi = level_interval([WIN] * 25 + [LOSS] * 25)
    check("wilson reuse", (lo, hi) == wilson_interval(25, 50) and lo < 0.5 < hi)
    ties = [WIN] * 10 + [TIE] * 5 + [CRASH] * 5
    check(
        "ties and crashes are losses, counted apart",
        level_interval(ties) == wilson_interval(10, 20)
        and tally(ties)[TIE] == 5
        and tally(ties)[CRASH] == 5,
    )
    plan = eval_plan()
    check("350 eval seeds 1000..1349", [g.seed for g in plan] == list(range(1000, 1350)))
    check(
        "seed order (level, map, index)",
        plan[0] == GamePlan("eval", 1000, "Simple64", 1, 0)
        and plan[25] == GamePlan("eval", 1025, "AcropolisLE", 1, 0)
        and plan[50] == GamePlan("eval", 1050, "Simple64", 2, 0)
        and plan[-1] == GamePlan("eval", 1349, "AcropolisLE", 7, 24),
    )
    check("C1 seeds 1350..1354", [g.seed for g in control_plan()] == list(range(1350, 1355)))
    check(
        "L* highest level with lower bound > 0.5",
        l_star(
            {
                1: [WIN] * 50,
                2: [WIN] * 50,
                3: [WIN] * 40 + [LOSS] * 10,
                4: [WIN] * 25 + [LOSS] * 25,
                5: [LOSS] * 50,
            }
        )
        == 3
        and l_star({1: [LOSS] * 50}) == 0,
    )
    synthetic = {1: [WIN] * 50, 2: [WIN] * 30 + [LOSS] * 20, 3: [LOSS] * 50, 4: [LOSS] * 50}
    kept, skipped = apply_early_stop(synthetic)
    check("early stop skips higher levels", sorted(kept) == [1, 2, 3] and skipped == [4, 5, 6, 7])
    check("early stop quiet at 0.2 or above", not early_stop([WIN] * 10 + [LOSS] * 40))
    check(
        "K1 fires above 5 per cent",
        kill_k1([CRASH] * 3 + [LOSS] * 47) and not kill_k1([CRASH] * 2 + [LOSS] * 38),
    )
    check("K2 fires on a do-nothing win", kill_k2([LOSS] * 4 + [WIN]) and not kill_k2([LOSS] * 5))
    check(
        "freeze title gate",
        title_is_frozen("# A1: x. PRE-REGISTRATION (FROZEN 2026-12-10)\n")
        and not any(
            title_is_frozen(t)
            for t in (
                "# A1: x (NOT FROZEN)", "# A1: x (NOT YET FROZEN)", "# A1 UNFROZEN",
                "# A1: x (to be FROZEN)", "# A1: x (FROZEN)", "# A1: x (FROZEN 2026-12-10) y",
            )
        ),
    )
    hx, hy, cm = "a" * 64, "b" * 64, "c" * 40
    sample = (
        f"## Map pool\n\n- Simple64 sha256: {'d' * 64}\n\n## Frozen values\n\n"
        f"- Simple64 sha256: {hx}\n- AcropolisLE sha256: {hy}\nCommit at freeze: {cm}\n\n## Z\n"
    )
    check(
        "frozen values parsing",
        frozen_map_hashes(sample) == {"Simple64": hx, "AcropolisLE": hy}
        and frozen_commit(sample) == cm
        and frozen_map_hashes("## Map pool\n- Simple64 sha256: " + hx + "\n") == {}
        and frozen_commit("## Frozen values\nCommit at freeze: TBD-AT-FREEZE\n") == "",
    )
    check(
        "C1 and C1b rules",
        not c1_void([LOSS] * 5)
        and c1_void([LOSS] * 4 + [TIE])
        and c1_void([LOSS] * 4 + [CRASH])
        and c1_void([LOSS] * 4 + [UNDECIDED])
        and c1_void([LOSS] * 4 + [WIN])
        and c1_void([LOSS] * 4)
        and not c1b_void([WIN] * 3)
        and c1b_void([WIN] * 2 + [LOSS])
        and c1b_void([WIN] * 2 + [CRASH])
        and c1b_void([WIN] * 2),
    )
    check(
        "C1b seeds 1355..1357 on Simple64",
        [g.seed for g in c1b_plan()] == [1355, 1356, 1357]
        and {g.map_name for g in c1b_plan()} == {"Simple64"},
    )
    pool = list(range(40))
    s1 = sample_c3_wins(pool)
    check(
        "C3 sampler",
        len(s1) == 10 and len(set(s1)) == 10 and s1 == sample_c3_wins(list(reversed(pool)))
        and sorted(sample_c3_wins([1, 2, 3])) == [1, 2, 3] and sample_c3_wins([]) == [],
    )
    check(
        "dirty path filter",
        dirty_paths(
            f" M bots/x.py\n?? experiments/a/{RESULTS_CSV.name}\n"
            "?? experiments/a/_evidence/z.txt\n?? experiments/a/new.py\n M README.md\n"
        ) == ["bots/x.py", "experiments/a/new.py"],
    )
    a = {"result": WIN, "game_length_s": 100.0, "start_pos": (3.0, 4.0),
         "enemy_start_pos": [(1.0, 2.0)]}
    check(
        "determinism comparison (result, length, both start positions)",
        compare_determinism(a, dict(a))["reproducible"]
        and not compare_determinism(a, {**a, "game_length_s": 101.0})["reproducible"]
        and not compare_determinism(a, {**a, "start_pos": (5.0, 6.0)})["reproducible"]
        and not compare_determinism(a, {**a, "enemy_start_pos": [(9.0, 9.0)]})["reproducible"],
    )
    check("determinism seed is a development seed", 0 <= DEV_DETERMINISM_SEED < EVAL_SEED_START)
    det_ok = f"reproducible: True\ncompleted: True\nsc2_ping_build: 91\ncommit: {cm}\n"
    check(
        "determinism gate",
        determinism_problem(det_ok, cm, lambda a, b: False) is None
        and determinism_problem(None, cm, lambda a, b: True) is not None
        and determinism_problem(det_ok.replace("e: True", "e: False"), cm, lambda a, b: True)
        is None
        and determinism_problem(det_ok.replace("d: True", "d: False"), cm, lambda a, b: True)
        is not None
        and determinism_problem(det_ok, "d" * 40, lambda a, b: False) is not None
        and determinism_problem(det_ok, "d" * 40, lambda a, b: True) is None
        and determinism_problem(det_ok.replace("sc2_ping_build: 91\n", ""), cm, lambda a, b: True)
        is not None,
    )
    ver = "## Frozen values\n- StarCraft II game version: Base91115\n\n## Z\n"
    check(
        "frozen game version and ping build",
        frozen_game_version(ver) == "Base91115"
        and game_version_problem(ver, "Base91115") is None
        and game_version_problem(ver, "Base91116") is not None
        and game_version_problem(ver.replace("Base91115", "TBD-AT-FREEZE"), "Base1") is not None
        and game_version_problem(ver.replace("Base91115", "5.0"), "5.0") is not None
        and game_version_problem("## Z\n", "Base1") is not None
        and d0_ping_build(det_ok) == "91"
        and ping_build_problem("91", None, 91) is None
        and ping_build_problem("91", None, 92) is not None
        and ping_build_problem("91", "91", "91") is None
        and ping_build_problem("91", "91", "92") is not None
        and ping_build_problem("91", "91", "", crashed=True) is None
        and ping_build_problem("91", "91", "") is not None,
    )
    reg = "# A1\n\nRegistration sha256: {}\n\n## Q\nx\n\n## Post-freeze record\nnote\n"
    reg_ok = reg.format(registration_hash(reg.format("")))
    check(
        "registration hash gate",
        registration_hash_problem(reg_ok) is None
        and registration_hash_problem(reg_ok.replace("\nx\n", "\ny\n")) is not None
        and registration_hash_problem(reg_ok.replace("note", "later note")) is None
        and registration_hash_problem(reg.format("abc")) is not None,
    )
    flat = [g for _, games in batch_stages() for g in games]
    here = {"sc2_base_build": "Base1", "burnysc2_version": "7", "bot_commit": cm}

    def demo(n: int, bad_at: int = -1) -> list[dict]:
        out = []
        for i, g in enumerate(flat[:n]):
            res = LOSS if g.kind == "C1" else WIN
            if i == bad_at:
                res = WIN if res == LOSS else LOSS
            out.append({**{c: "" for c in CSV_FIELDS}, "kind": g.kind, "seed": str(g.seed),
                        "map": g.map_name, "level": str(g.level), "result": res, "crash": "0",
                        "sc2_base_build": "Base1", "sc2_ping_build": "9", "burnysc2_version": "7",
                        "bot_commit": cm})
        return out

    def split(rows, same=lambda a, b: False):
        k, nxt, why = restart_split(rows, here, same)
        return len(k), nxt, why is not None

    d8 = demo(8)
    check(
        "restart split keeps complete stages and names the affected one",
        split([]) == (0, "C1", False)
        and split(demo(3)) == (0, "C1", False)
        and split(demo(7)) == (5, "C1b", False)
        and split(d8) == (8, "L1", False)
        and split(demo(8 + 50 + 50 + 3)) == (108, "L3", False)
        and split(demo(8 + 50)) == (58, "L2", False),
    )
    check(
        "restart split refuses on a mismatch, a void control, a finished batch or other code",
        split(demo(8 + 50)[::-1])[2]
        and split(d8 + d8[:1])[2]
        and split(d8[:7] + d8[8:] + demo(60)[8:])[2]
        and split(demo(8, bad_at=2))[2]
        and split(demo(8, bad_at=6))[2]
        and split(d8 + [{**r, "result": LOSS} for r in demo(58)[8:]])[2]  # early stop kept
        and split(demo(len(flat)))[2]
        and split([{**r, "burnysc2_version": "8"} for r in d8])[2]
        and split([{**d8[0], "sc2_ping_build": "8"}] + d8[1:])[2]
        and split([{**r, "bot_commit": "d" * 40} for r in d8])[2]
        and not split([{**r, "bot_commit": "d" * 40} for r in d8], lambda a, b: True)[2],
    )
    torn_last = [dict(r) for r in demo(58)]
    torn_last[-1]["result"] = "garbage"
    mid_bad = [dict(r) for r in demo(58)]
    mid_bad[20]["result"] = None
    short = {k: v for k, v in demo(1)[0].items() if k != "bot_commit"}
    rows_t, n_torn = drop_torn_last(torn_last, True)
    crash_bad = [dict(r) for r in demo(58)]
    crash_bad[-1]["crash"] = "1"
    check(
        "torn last row is dropped, an invalid middle row refuses",
        n_torn == 1 and len(rows_t) == 57 and split(rows_t) == (8, "L1", False)
        and split(mid_bad)[2] and split(torn_last)[2]
        and row_problem(short) is not None and drop_torn_last(demo(58), True)[1] == 0
        and drop_torn_last(demo(58), False)[1] == 1 and drop_torn_last(crash_bad, True)[1] == 1,
    )
    pings = demo(58)
    pings[4]["sc2_ping_build"] = "8"
    nop = demo(58)
    nop[4]["sc2_ping_build"] = ""
    nop[6]["sc2_ping_build"] = ""
    nop[6]["result"], nop[6]["crash"] = CRASH, "1"
    check(
        "first ping failure is found against D0",
        first_ping_failure(demo(58), "9") is None and first_ping_failure(pings, "9") == 4
        and first_ping_failure(nop, "9") == 4 and first_ping_failure(nop[5:], "9") is None
        and first_ping_failure([], "9") is None,
    )
    check(
        "D0 ping build must equal the frozen build number",
        d0_build_problem("91115", "Base91115") is None
        and d0_build_problem("90000", "Base91115") is not None
        and d0_build_problem("91115", "TBD-AT-FREEZE") is not None
        and determinism_problem(det_ok.replace(": 91\n", ": 90000\n"), cm, lambda a, b: True,
                                "Base91115") is not None
        and determinism_problem(det_ok.replace(": 91\n", ": 91115\n"), cm, lambda a, b: True,
                                "Base91115") is None,
    )
    line = restart_line("T", "h", 9, 5, "C1b", "a1_partial_1.csv", 1,
                        [{"result": WIN}, {"result": LOSS}], 1, 'because "x" broke')
    check(
        "restart log line and reason",
        "discarded_wins=1" in line and "discarded_losses=1" in line and "torn_rows=1" in line
        and "discarded_rows=3" in line and line.endswith("reason=\"because 'x' broke\"\n")
        and reason_problem("harness bug found") is None and reason_problem("short") is not None
        and reason_problem("two\nlines of text") is not None and MAX_BATCH_RESTARTS == 3,
    )
    map_rows = [{"kind": "eval", "level": 1, "map": m, "result": WIN if k < w else LOSS,
                 "game_length_s": 600.0 if k % 2 else 1000.0}
                for m, w in zip(MAPS, (25, 7)) for k in range(GAMES_PER_MAP)]
    ls = length_summary(map_rows + [{"kind": "eval", "level": 1, "map": "Simple64",
                                     "result": CRASH, "game_length_s": 0.0}])[0]
    check(
        "secondary measures: median length and wins within 15 minutes",
        ls["median_s"] == 1000.0 and ls["wins_within_15min"] == 15 and ls["wins"] == 32
        and ls["timed_games"] == 50,
    )
    t1 = per_map_table(map_rows)[0]
    check(
        "per-map table shows a split the pooled level hides",
        (t1["pooled"]["wins"], t1["pooled"]["games"]) == (32, 50)
        and t1["pooled"]["lo"] > LSTAR_LOWER
        and t1["maps"][MAPS[1]]["wins"] == 7
        and t1["map_dependent"]
        and "MAP-DEPENDENT" in format_per_map([t1], 1)[0],
    )
    print(f"quick: {'FAIL' if fails else 'ok'} ({len(fails)} failed)")
    return 1 if fails else 0


# ------------------------------------------------------------------- full run

def sc2_root() -> Path | None:
    """Locate StarCraft II the way python-sc2 does (SC2PATH, then the user's ExecuteInfo.txt,
    then the default folder), without touching sc2.paths.Paths (it exits the process if absent).
    Fails closed: any error in the lookup means no installation."""
    try:
        env = os.environ.get("SC2PATH")
        if env:
            base = Path(env).expanduser()
        else:
            import sc2.paths as sc2_paths

            base = Path(sc2_paths.get_user_sc2_install()
                        or sc2_paths.BASEDIR[sc2_paths.PF]).expanduser()
        return base if (base / "Versions").is_dir() else None
    except Exception:
        return None


def _base_dirs(root: Path) -> tuple[list[tuple[int, Path]], list[str]]:
    """The build folders as python-sc2's launcher (`latest_executeble`) sees them: every
    directory under Versions whose name starts with 'Base', with the rest of the name converted
    by `int()` exactly as the launcher does (so 'Base 90000' is build 90000, and a name `int()`
    rejects is unusable). Returns ((number, path) pairs, names that do not convert)."""
    good, bad = [], []
    for p in (root / "Versions").iterdir():
        if not (p.is_dir() and p.name.startswith("Base")):
            continue
        try:
            good.append((int(p.name[4:]), p))
        except ValueError:
            bad.append(p.name)
    return good, sorted(bad)


def sc2_base_build(root: Path) -> str:
    """The name of the build folder python-sc2 launches by default: the launcher's own choice,
    `max((int(name[4:]), path))` over the 'Base' directories. '' when there is none, or when a
    'Base' directory does not convert (the launcher raises there; see `versions_problem`)."""
    good, bad = _base_dirs(root)
    return max(good)[1].name if good and not bad else ""


def versions_problem(root: Path) -> str | None:
    """python-sc2's launcher converts the suffix of EVERY directory under Versions whose name
    starts with 'Base' with `int()`, so one stray folder (a backup, say) makes it raise before
    it can pick an executable. Refuse that layout here, by name, using the same conversion, so
    the harness neither approves an installation the launcher cannot start nor refuses one it
    can."""
    bad = _base_dirs(root)[1]
    if bad:
        return (f"python-sc2 cannot resolve the Versions folder: {bad} start with 'Base' but "
                "the rest is not a build number (rename or move them)")
    return None


def map_files(root: Path, name: str) -> list[Path]:
    """Every <name>.SC2Map under the maps folder (any depth)."""
    maps_dir = root / "maps" if (root / "maps").is_dir() else root / "Maps"
    if not maps_dir.is_dir():
        return []
    return sorted(p for p in maps_dir.rglob(f"{name}.SC2Map") if p.is_file())


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)


def bot_commit() -> str:
    """HEAD commit for the repo; '' if git is unavailable."""
    try:
        r = _git("rev-parse", "HEAD")
    except OSError:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def same_code(a: str, b: str) -> bool:
    """True when bots/ and this harness are identical in commits a and b (False on any doubt)."""
    try:
        return _git("diff", "--quiet", a, b, "--", "bots", HARNESS_REL).returncode == 0
    except OSError:
        return False


def tree_refusal(freeze_commit: str) -> str | None:
    """Refuse unless bots/ and this harness are unchanged since the freeze commit and nothing
    untracked or modified sits under bots/ or experiments/a/ (results CSV, _evidence/ excepted)."""
    try:
        if _git("diff", "--quiet", freeze_commit, "HEAD", "--", "bots", HARNESS_REL).returncode:
            return f"bots/ or {HARNESS_REL} changed since the freeze commit. Nothing played."
        st = _git("status", "--porcelain", "--untracked-files=all", "--", "bots", "experiments/a")
    except OSError:
        return "git unavailable. Nothing played."
    if st.returncode != 0:
        return "git status failed. Nothing played."
    bad = dirty_paths(st.stdout)
    if bad:
        return f"untracked or modified files under bots/ or experiments/a/: {bad}. Nothing played."
    return None


def preflight(require_frozen_title: bool = True) -> str | None:
    """Return a refusal message, or None if the batch may run. Fail closed (gate 10)."""
    text = PREREG.read_text(encoding="utf-8")
    if require_frozen_title and not title_is_frozen(text):
        return "pre-registration title does not contain FROZEN; freeze it first. Nothing played."
    if require_frozen_title:
        why = registration_hash_problem(text)
        if why:
            return f"{why}. Nothing played."
    root = sc2_root()
    if root is None:
        return "StarCraft II not found (set SC2PATH). Nothing played."
    if "TBD-AT-FREEZE" in text:
        return "TBD-AT-FREEZE remains in the pre-registration. Nothing played."
    why = versions_problem(root) or game_version_problem(text, sc2_base_build(root))
    if why:
        return f"{why}. Nothing played."
    frozen = frozen_map_hashes(text)
    for name in MAPS:
        found = map_files(root, name)
        if not found:
            return f"map {name} not found under {root}. Nothing played."
        if len(found) > 1:
            return f"more than one {name}.SC2Map under {root}: {found}. Nothing played."
        if name not in frozen:
            return f"no frozen hash for map {name} in the pre-registration. Nothing played."
        got = hashlib.sha256(found[0].read_bytes()).hexdigest()
        if got != frozen[name]:
            return f"map {name} hash {got} differs from frozen {frozen[name]}. Nothing played."
    commit = frozen_commit(text)
    if not commit:
        return "no 'Commit at freeze' (40 hex) in the pre-registration. Nothing played."
    if not bot_commit():
        return "git HEAD unknown. Nothing played."
    return tree_refusal(commit)


def make_bots():
    """Build the bot classes lazily so that importing this module never needs sc2 data."""
    from sc2.bot_ai import BotAI

    from bots.protoss_macro import ProtossMacroBot

    class Recorder:
        info: dict = {}

        async def on_start(self) -> None:
            # python-sc2 turns an exception in on_start into Result.Defeat (main.py 143-147),
            # so "started" is set last: a missing flag means the game is a crash.
            self.info = {
                "start": tuple(self.start_location),
                "enemy": [tuple(p) for p in self.enemy_start_locations],
                # ping_response.ping.base_build, stored by _prepare_start (main.py 123-127)
                "base_build": self.base_build,
                "started": True,
            }

        async def on_end(self, game_result) -> None:
            self.info = {**self.info, "length": self.time}

    class MacroUnderTest(Recorder, ProtossMacroBot):
        pass

    class DoNothingBot(Recorder, BotAI):
        """C1 control and C1b opponent: does nothing at all."""

        async def on_step(self, iteration: int) -> None:
            return None

    return MacroUnderTest, DoNothingBot


def seed_python_rngs(seed: int) -> None:
    random.seed(seed)
    try:
        import numpy as np
    except ImportError:
        return
    np.random.seed(seed)


def log_crash(g: GamePlan, text: str) -> None:
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    with CRASH_LOG.open("a", encoding="utf-8") as fh:
        fh.write(f"--- {g.kind} seed {g.seed} map {g.map_name} level {g.level}\n{text}\n")


def play_one(
    g: GamePlan, bot_cls, meta: Mapping[str, str], map_path: Path, opponent_cls=None
) -> dict:
    from sc2.data import AIBuild, Difficulty, Race
    from sc2.main import run_game
    from sc2.maps import Map
    from sc2.player import Bot, Computer

    bot = bot_cls()
    opp_bot = opponent_cls() if opponent_cls else None
    if opp_bot is None:
        opponent = Computer(Race.Terran, Difficulty(g.level), AIBuild.RandomBuild)
        opp_name = f"Terran/{LEVEL_NAMES[g.level]}/RandomBuild"
    else:
        opponent = Bot(Race.Protoss, opp_bot)
        opp_name = "Bot/DoNothing"
    row = {"kind": g.kind, "seed": g.seed, "map": g.map_name, "level": g.level,
           "opponent": opp_name}
    REPLAY_DIR.mkdir(parents=True, exist_ok=True)
    seed_python_rngs(g.seed)
    result = None
    try:
        result = run_game(
            Map(map_path),
            [Bot(Race.Protoss, bot), opponent],
            realtime=False,
            random_seed=g.seed,
            game_time_limit=GAME_TIME_LIMIT_S,
            save_replay_as=str(REPLAY_DIR / f"{g.kind}_{g.seed}_{g.index}.SC2Replay"),
        )
        if isinstance(result, list):  # Bot vs Bot: the host (our bot, first) is element 0
            result = result[0]
    except Exception:  # only run_game: crash, connection loss or python-sc2's own timeout error
        tb = traceback.format_exc()
        print(f"game seed {g.seed} crashed; see {CRASH_LOG.name}")
        log_crash(g, tb)
        result = None
    info = getattr(bot, "info", {})
    started = bool(info.get("started")) and (opp_bot is None or bool(opp_bot.info.get("started")))
    if result is not None and not started:
        log_crash(g, "on_start did not complete (python-sc2 reported Defeat)")
    outcome = CRASH if (result is None or not started) else map_result(result)
    row.update(
        start_pos=info.get("start", ""),
        enemy_start_pos=info.get("enemy", ""),
        result=outcome,
        game_length_s=round(info.get("length", 0.0), 1),
        crash=int(outcome == CRASH),
        sc2_ping_build=info.get("base_build", ""),
        **meta,
    )
    return row


def _setup(require_title: bool):
    """Shared preflight and metadata. Returns (refusal, root, meta, map_paths)."""
    refusal = preflight(require_frozen_title=require_title)
    if refusal:
        return refusal, None, {}, {}
    from importlib.metadata import version

    root = sc2_root()
    assert root is not None  # preflight checked it
    meta = {
        "sc2_base_build": sc2_base_build(root),
        "burnysc2_version": version("burnysc2"),
        "bot_commit": bot_commit(),
    }
    return None, root, meta, {n: map_files(root, n)[0] for n in MAPS}


def determinism() -> int:
    """D0: development seed 999 twice, Simple64 vs VeryEasy; writes the comparison to evidence."""
    refusal, _root, meta, map_paths = _setup(require_title=False)
    if refusal:
        print(f"REFUSED: {refusal}")
        return 2
    macro_cls, _ = make_bots()
    rows = []
    for i in range(2):
        g = GamePlan("det", DEV_DETERMINISM_SEED, "Simple64", 1, i)
        rows.append(play_one(g, macro_cls, meta, map_paths["Simple64"]))
    cmp = compare_determinism(rows[0], rows[1])
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    lines = [f"A1 determinism check, seed {DEV_DETERMINISM_SEED}, Simple64 vs VeryEasy"]
    lines += [f"run {i}: {r}" for i, r in enumerate(rows)]
    lines += [f"{k}: {v}" for k, v in cmp.items()]
    pings = {str(r.get("sc2_ping_build", "")).strip() for r in rows}
    if len(pings) == 1 and "" not in pings:
        lines.append(f"sc2_ping_build: {next(iter(pings))}")  # every --full game must report this
    else:
        lines.append(f"note: the two D0 games reported ping builds {sorted(pings)}; no "
                     "sc2_ping_build line is written, so --full refuses until D0 is rerun")
    wrong = None
    if len(pings) == 1 and "" not in pings:
        frozen_v = frozen_game_version(PREREG.read_text(encoding="utf-8"))
        wrong = d0_build_problem(next(iter(pings)), frozen_v)
        if wrong:
            lines.append(f"note: {wrong}; --full refuses this file")
    lines.append(f"commit: {meta['bot_commit']}")
    DETERMINISM_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"determinism: reproducible={cmp['reproducible']}; wrote {DETERMINISM_FILE.name}")
    if wrong:
        print(f"NOTE: {wrong}")
        return 6
    return 0 if cmp["reproducible"] else 4


class PingBuildMismatch(Exception):
    """A played game reported a ping build other than the first game's (or D0's)."""


def full(restart: bool = False, reason: str = "") -> int:
    if restart:
        why = reason_problem(reason)
        if why:
            print(f"REFUSED: {why}. Nothing changed, nothing played.")
            return 2
    refusal = preflight()
    if refusal:
        print(f"REFUSED: {refusal}")
        return 2
    det_text = DETERMINISM_FILE.read_text(encoding="utf-8") if DETERMINISM_FILE.exists() else None
    prereg_text = PREREG.read_text(encoding="utf-8")
    why = determinism_problem(det_text, frozen_commit(prereg_text), same_code,
                              frozen_game_version(prereg_text))
    if why:
        print(f"REFUSED: {why}")
        return 2
    if RESULTS_CSV.exists() and not RESULTS_CSV.read_bytes().strip():
        # A run that stopped before it wrote the header left a file with no games in it.
        print(f"note: {RESULTS_CSV.name} is empty (a run stopped before its header); "
              "starting the batch from C1.")
        RESULTS_CSV.unlink()
        restart = False  # nothing to keep, archive or log
    if restart and not RESULTS_CSV.exists():
        print(f"REFUSED: --restart needs a partial {RESULTS_CSV.name}; there is none.")
        return 2
    if RESULTS_CSV.exists() and not restart:
        print(f"REFUSED: {RESULTS_CSV.name} already exists. Move it aside first, or use "
              "`--full --restart` to keep its completed stages and replay the affected one.")
        return 2
    _, _root, meta, map_paths = _setup(require_title=True)
    d0_ping = d0_ping_build(det_text)
    first_ping: str | None = None  # ping build of the first game of this batch
    kept: list[dict] = []
    start = "C1"
    if restart:
        raw = RESULTS_CSV.read_bytes()
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8", errors="replace"), newline=""))
        partial = list(reader)
        header = list(reader.fieldnames or [])
        if header != list(CSV_FIELDS):
            print(f"REFUSED: cannot restart: {RESULTS_CSV.name} does not have the columns this "
                  "harness writes. Nothing changed, nothing played.")
            return 2
        # a torn last row is a game that did not finish
        usable, torn = drop_torn_last(partial, raw.endswith(b"\n"))
        # Every complete row must be a planned game in the planned order before anything is
        # cut: failing the ping rule does not excuse a row the plan does not contain.
        why = plan_problem(usable)
        if why:
            print(f"REFUSED: cannot restart: {why}. Nothing changed, nothing played.")
            return 2
        cut = first_ping_failure(usable, d0_ping)
        ping_failed = 0
        split_rows = usable
        if cut is not None:  # the row that aborted the batch, and all after it, are replayed
            ping_failed = len(usable) - cut
            split_rows = usable[:cut]
        kept, nxt, problem = restart_split(split_rows, meta, same_code)
        if problem or nxt is None:
            print(f"REFUSED: cannot restart: {problem}. Nothing changed, nothing played.")
            return 2
        if kept:
            why = ping_build_problem(d0_ping, None, kept[0].get("sc2_ping_build"))
            if why:
                print(f"REFUSED: cannot restart: {why}. Nothing changed, nothing played.")
                return 2
            first_ping = str(kept[0]["sc2_ping_build"]).strip()
        start = nxt
        if torn:
            print("note: the last row of the partial file was torn (a game that did not finish); "
                  "it is dropped and its stage is replayed in full.")
        try:
            n, archive = commit_restart(len(partial), kept, start, meta["bot_commit"],
                                        usable[len(kept):], torn, reason, ping_failed)
        except RestartRefused as exc:
            print(f"REFUSED: {exc}. Nothing changed, nothing played.")
            return 2
        except OSError as exc:
            print(f"REFUSED: the restart could not be recorded ({exc}). The results file is "
                  "intact (the partial file, or its completed stages); fix the cause and run "
                  "`--full --restart` again. Nothing played.")
            return 2
        print(f"restart {n}: archived the partial file as {archive}; kept {len(kept)} rows; "
              f"replaying from stage {start}.")
    if not restart:  # a fresh batch: the restart evidence on disk belongs to an earlier one
        for name in rotate_previous_batch():
            print(f"note: evidence of an earlier batch kept as _evidence/{name}")
    macro_cls, nothing_cls = make_bots()
    rows: list[dict] = [dict(r) for r in kept]
    by_level: dict[int, list[str]] = {}
    # A restart appends to the file commit_restart staged (header plus kept rows).
    with RESULTS_CSV.open("a" if restart else "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        if not restart:
            writer.writeheader()
            fh.flush()

        def run(g: GamePlan, cls, opp=None) -> str:
            nonlocal first_ping
            row = play_one(g, cls, meta, map_paths[g.map_name], opp)
            writer.writerow(row)  # the row is kept as evidence even if the ping check aborts
            fh.flush()
            rows.append(row)
            ping = row.get("sc2_ping_build", "")
            bad = ping_build_problem(d0_ping, first_ping, ping, row["result"] == CRASH)
            if bad:
                raise PingBuildMismatch(f"seed {g.seed}: {bad}")
            if first_ping is None and str(ping).strip():
                first_ping = str(ping).strip()
            return row["result"]

        replaying = False
        offset = 0
        try:
            for name, games in batch_stages():
                replaying = replaying or name == start
                if replaying:
                    if name == "C1":
                        outs = [run(g, nothing_cls) for g in games]  # one game at a time
                    elif name == "C1b":
                        outs = [run(g, macro_cls, nothing_cls) for g in games]
                    else:
                        outs = [run(g, macro_cls) for g in games]
                else:  # a kept stage feeds the same checks as if it had just been played
                    outs = [r["result"] for r in kept[offset:offset + len(games)]]
                offset += len(games)
                if name == "C1" and (c1_void(outs) or kill_k2(outs)):
                    print("C1 void (not all Defeat): batch void, K2.")
                    return 3
                if name == "C1b" and c1b_void(outs):
                    print("C1b void (macro bot did not beat the do-nothing bot 3 of 3): "
                          "batch void.")
                    return 3
                if name.startswith("L"):
                    level = int(name[1:])
                    by_level[level] = outs
                    if early_stop(outs):
                        print(f"early stop after level {level}; higher levels not played.")
                        break
        except PingBuildMismatch as exc:
            print(f"HARNESS FAILURE: {exc}. The batch is aborted; the results file is left as "
                  "it is (the offending game is its last row). Fix the cause, then use "
                  "`--full --restart --reason \"<text>\"`.")
            return 5
    all_out = [r["result"] for r in rows]
    wins = [int(r["seed"]) for r in rows if r["kind"] == "eval" and r["result"] == WIN]
    log_text = RESTART_LOG.read_text(encoding="utf-8") if RESTART_LOG.exists() else None
    print(f"L* = {l_star(by_level)}; K1 {'FIRED' if kill_k1(all_out) else 'clear'}; "
          f"restarts: {restart_count(log_text)}")
    for entry in restart_lines(log_text):
        print(f"restart log: {entry}")
    print(f"C3 audit sample seeds: {sample_c3_wins(wins)}")
    for line in format_per_map(per_map_table(rows), l_star(by_level)):
        print(line)
    for line in format_lengths(length_summary(rows)):
        print(line)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--quick", action="store_true")
    g.add_argument("--full", action="store_true")
    g.add_argument("--determinism", action="store_true")
    g.add_argument("--registration-hash", action="store_true",
                   help="print the sha256 of the registered text and exit (paste it on the "
                        "'Registration sha256:' header line at the freeze)")
    ap.add_argument("--restart", action="store_true",
                    help="with --full: keep the completed stages of the partial results file, "
                         "move it to _evidence/, log the restart, replay the affected stage "
                         "(harness failures only; at most 3 per batch; needs --reason)")
    ap.add_argument("--reason", default=None,
                    help="with --restart: one line, at least 10 characters, saying which "
                         "harness failure the restart repairs (logged with the restart)")
    args = ap.parse_args()
    if args.restart and not args.full:
        ap.error("--restart is only valid with --full")
    if args.reason is not None and not args.restart:
        ap.error("--reason is only valid with --restart")
    if args.registration_hash:
        print(registration_hash(PREREG.read_text(encoding="utf-8")))
        return 0
    if args.quick:
        return quick()
    if args.determinism:
        return determinism()
    return full(restart=args.restart, reason=args.reason or "")


if __name__ == "__main__":
    sys.exit(main())
