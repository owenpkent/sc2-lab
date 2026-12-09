"""Run and summarize batches of DEVELOPMENT games (never registered evaluations).

Each arm is a label plus a git worktree of this repo; every game runs that worktree's own
scripts/run_local.py as a subprocess, one game at a time. One CSV row per finished game.

  python scripts/dev_batch.py run --name n1 --arm base=../a --arm new=../b --seeds 801-820 --wsl
  python scripts/dev_batch.py summary notes/devgames/n1.csv --base base --new new --behind 6

On this PC it is run from Windows with `--wsl` (the game lives in WSL; only the game is launched
through wsl.exe, git and the CSV stay on Windows).

Requires StarCraft II for `run` (SC2PATH). Never run in CI. A development comparison is not
corrected for multiple comparisons and is never evidence for a registered claim.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import math
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bots.helpers import wilson_interval  # noqa: E402

# A1's registered evaluation seeds: development games never use them.
EVAL_SEEDS = range(1000, 1350)
# SETUP.md section 4 excludes seeds 1 and 999 from development use.
EXCLUDED_SEEDS = (1, 999)

WSL_PYTHON = "$HOME/src/sc2-lab/.venv/bin/python"
BURNY_PROGRAM = "import importlib.metadata as m; print(m.version('burnysc2'))\n"

COLUMNS = [
    "batch", "plan", "started_utc", "arm", "commit", "dirty", "bot", "map", "race", "difficulty",
    "build", "seed", "extra_args", "pinned", "result", "game_seconds", "wall_seconds", "replay",
    "game_version", "burnysc2",
]

# Seeds Python's random and numpy before running the worktree's run_local.py unchanged, so old
# commits that do not seed Python themselves are pinned too. argv: seed, then run_local args.
BOOTSTRAP = (
    "import random, runpy, sys\n"
    "seed = int(sys.argv[1])\n"
    "random.seed(seed)\n"
    "try:\n"
    "    import numpy\n"
    "    numpy.random.seed(seed)\n"
    "except ImportError:\n"
    "    pass\n"
    "sys.argv = ['scripts/run_local.py'] + sys.argv[2:]\n"
    "runpy.run_path('scripts/run_local.py', run_name='__main__')\n"
)


class Abstain(Exception):
    """Fail closed: refuse to run (or read) rather than guess."""


def parse_seeds(text: str) -> list[int]:
    seeds: set[int] = set()
    for part in text.split(","):
        part = part.strip()
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if not m:
            raise Abstain(f"bad --seeds item {part!r}; use e.g. 801-810,815")
        lo = int(m.group(1))
        hi = int(m.group(2) or lo)
        if hi < lo:
            raise Abstain(f"bad --seeds range {part!r}")
        seeds.update(range(lo, hi + 1))
    if not seeds:
        raise Abstain("--seeds is empty")
    bad = sorted(s for s in seeds if s in EVAL_SEEDS or s in EXCLUDED_SEEDS)
    if bad:
        raise Abstain(
            f"seeds {bad} are refused. Rule: not A1's evaluation seeds "
            f"{EVAL_SEEDS.start}-{EVAL_SEEDS.stop - 1}, and not "
            f"{' or '.join(map(str, EXCLUDED_SEEDS))} (SETUP.md section 4)"
        )
    return sorted(seeds)


def plan_order(arms: list[str], seeds: list[int]) -> list[tuple[int, str]]:
    """Seeds ascending; per seed every arm once, arm order rotated by one position per seed."""
    n = len(arms)
    return [(s, arms[(i + j) % n]) for i, s in enumerate(seeds) for j in range(n)]


def plan_id(arms: list[dict], seeds: list[int], cfg: dict) -> str:
    body = {
        "arms": [[a["label"], a["commit"], a["extra"]] for a in arms],
        "seeds": seeds,
        **{k: cfg[k] for k in ("bot", "map", "race", "difficulty", "build", "timeout", "pinned",
                                    "wsl")},
    }
    blob = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def parse_output(text: str) -> tuple[str, str]:
    """Return (result, replay basename). No result line means Crash."""
    result, replay = "Crash", ""
    for line in text.splitlines():
        m = re.search(r"result=(?:Result\.)?(\w+)", line)
        if m:
            result = m.group(1)
            r = re.search(r"replay=(.+)$", line)
            replay = re.split(r"[\\/]", r.group(1).strip())[-1] if r else ""
    return result, replay


def game_seconds(summary_path: Path) -> str:
    try:
        end = json.loads(summary_path.read_text(encoding="utf-8"))["end"]["t"]
        return str(round(float(end), 1))
    except (OSError, ValueError, KeyError, TypeError):
        return ""


def is_windows() -> bool:
    return os.name == "nt"


def highest_base(names: list[str]) -> str:
    nums = [int(m.group(1)) for n in names if (m := re.fullmatch(r"Base(\d+)", n.strip()))]
    if not nums:
        raise Abstain("no Base<digits> game version folder found")
    return f"Base{max(nums)}"


def wsl_run(script: str, stdin: str | None = None) -> str:
    """Run a bash script inside WSL (only used by --wsl, never in tests)."""
    try:
        out = subprocess.run(["wsl", "--exec", "bash", "-lc", script], capture_output=True,
                             input=stdin.encode() if stdin else None, timeout=120)
    except (OSError, subprocess.SubprocessError) as error:
        raise Abstain(f"wsl failed: {error}") from error
    if out.returncode != 0:
        err = out.stderr.decode(errors="replace")
        raise Abstain(f"wsl script failed ({out.returncode}): {err}")
    return out.stdout.decode("utf-8", errors="replace")


def sc2_game_version() -> str:
    base = os.environ.get("SC2PATH")
    if not base:
        raise Abstain("SC2PATH is not set; cannot record the game version (see SETUP.md)")
    versions = Path(base) / "Versions"
    return highest_base([p.name for p in versions.glob("Base*")])


def burnysc2_version(python: str) -> str:
    try:
        if Path(python).resolve() == Path(sys.executable).resolve():
            return importlib.metadata.version("burnysc2")
        code = "import importlib.metadata as m; print(m.version('burnysc2'))"
        out = subprocess.run([python, "-c", code], capture_output=True, text=True, timeout=60)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except (importlib.metadata.PackageNotFoundError, OSError, subprocess.SubprocessError):
        pass
    raise Abstain(f"cannot determine the burnysc2 version for {python}")


def arm_state(worktree: Path) -> tuple[str, bool]:
    commit = git(worktree, "rev-parse", "HEAD")
    return commit, bool(git(worktree, "status", "--porcelain", "--untracked-files=no"))


def git(worktree: Path, *args: str) -> str:
    # --no-optional-locks: other sessions work in these worktrees; never take their index lock.
    out = subprocess.run(["git", "--no-optional-locks", "-C", str(worktree), *args],
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise Abstain(f"git {' '.join(args)} failed in {worktree}: {out.stderr.strip()}")
    return out.stdout.strip()


def resolve_arms(arm_specs: list[str], arg_specs: list[str]) -> list[dict]:
    arms, extras = [], {}
    for spec in arg_specs:
        label, sep, text = spec.partition("=")
        extras[label] = shlex.split(text) if sep else []
    for spec in arm_specs:
        label, sep, path = spec.partition("=")
        if not sep or not label or not path:
            raise Abstain(f"bad --arm {spec!r}; use LABEL=WORKTREE")
        if any(a["label"] == label for a in arms):
            raise Abstain(f"duplicate arm label {label!r}")
        wt = Path(path).resolve()
        if not wt.is_dir() or not (wt / "scripts" / "run_local.py").is_file():
            raise Abstain(f"arm {label}: {path} is missing or lacks scripts/run_local.py")
        commit, dirty = arm_state(wt)
        arms.append({"label": label, "path": wt, "commit": commit, "dirty": dirty,
                     "extra": shlex.join(extras.pop(label, []))})
    if not arms:
        raise Abstain("give at least one --arm LABEL=WORKTREE")
    if extras:
        raise Abstain(f"--args for unknown arm(s): {sorted(extras)}")
    return arms


def check_newline(path: Path) -> None:
    """A results file whose last byte is not a newline has a torn last row."""
    data = path.read_bytes()
    if data and not data.endswith(b"\n"):
        raise Abstain(f"{path}: does not end with a newline (torn last row)")


def read_done(path: Path, plan: str, arms: list[str], seeds: list[int]) -> set[tuple[int, str]]:
    """Existing rows of this batch; abstain unless every row belongs to this plan and is sound."""
    done: set[tuple[int, str]] = set()
    if not path.exists():
        return done
    check_newline(path)
    with path.open(encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise Abstain(f"{path}: header does not match the dev_batch columns")
        for n, row in enumerate(reader, start=2):
            if None in row or None in row.values():
                raise Abstain(f"{path} line {n}: wrong column count")
            if row["plan"] != plan:
                raise Abstain(f"{path} line {n}: plan {row['plan']} differs from this plan {plan}")
            if row["arm"] not in arms or not row["seed"].isdigit() or int(row["seed"]) not in seeds:
                raise Abstain(f"{path} line {n}: unknown arm or unplanned seed")
            key = (int(row["seed"]), row["arm"])
            if key in done:
                raise Abstain(f"{path} line {n}: duplicate arm+seed {key}")
            done.add(key)
    return done


def run_args(arm: dict, cfg: dict, seed: int) -> list[str]:
    return ["--bot", cfg["bot"], "--race", cfg["race"], "--difficulty", cfg["difficulty"],
            "--build", cfg["build"], "--map", cfg["map"], "--seed", str(seed),
            *shlex.split(arm["extra"])]


def build_cmd(arm: dict, cfg: dict, seed: int, python: str,
              wsl_python: str = WSL_PYTHON) -> tuple[list[str], str | None]:
    """Return (argv, stdin text or None). Pure: nothing is launched."""
    args = run_args(arm, cfg, seed)
    if cfg["pinned"]:
        child, stdin = ["-", str(seed), *args], BOOTSTRAP
    else:
        child, stdin = ["scripts/run_local.py", *args], None
    if not cfg["wsl"]:
        return [python, *child], stdin
    pin = f"PYTHONHASHSEED={seed} " if cfg["pinned"] else ""
    script = (f"exec env {pin}SC2PATH=${{SC2PATH:-$HOME/StarCraftII}} SC2_WSL_DETECT=0 "
              f"timeout --kill-after=10 {int(cfg['timeout'])} nice -n 10 {wsl_python} \"$@\"")
    return ["wsl", "--exec", "bash", "-lc", script, "dev_batch", *child], stdin


def kill_tree(proc: subprocess.Popen) -> None:
    """Kill the child and its process tree by the recorded PID only."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except (OSError, ProcessLookupError):
        pass
    try:
        proc.kill()
    except OSError:
        pass


def play(cmd: list[str], cwd: Path, env: dict, limit: float,
         stdin: str | None = None) -> tuple[str, bool, int]:
    """Run one game. Returns (output, outer timeout hit, return code)."""
    kw = {} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen(cmd, cwd=cwd, env=env,
                            stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    data = stdin.encode("utf-8") if stdin is not None else None
    try:
        out, _ = proc.communicate(input=data, timeout=limit)
        return out.decode("utf-8", errors="replace"), False, proc.returncode
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        out, _ = proc.communicate()
        return out.decode("utf-8", errors="replace"), True, proc.returncode
    except BaseException:
        kill_tree(proc)
        proc.communicate()
        raise


def read_rows(path: Path) -> list[dict]:
    try:
        check_newline(path)
        with path.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames != COLUMNS:
                raise Abstain(f"{path}: header does not match the dev_batch columns")
            rows = list(reader)
    except OSError as error:
        raise Abstain(f"cannot read {path}: {error}") from error
    if not rows:
        raise Abstain(f"{path} has no rows")
    if any(None in r or None in r.values() for r in rows):
        raise Abstain(f"{path}: malformed row (wrong column count)")
    return rows


def sign_test_p(only_a: int, only_b: int) -> float:
    n = only_a + only_b
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(min(only_a, only_b) + 1)) / 2**n
    return min(1.0, 2 * tail)


def summarize(rows: list[dict], base: str | None = None, new: str | None = None,
              behind: int | None = None) -> tuple[str, int]:
    labels: list[str] = []
    for r in rows:
        if r["arm"] not in labels:
            labels.append(r["arm"])
    by = {a: [r for r in rows if r["arm"] == a] for a in labels}
    seeds = {a: {r["seed"] for r in by[a]} for a in labels}
    lines = ["| arm | commit | games | wins | win rate | 95% Wilson | ties | crashes | timeouts |",
             "|---|---|---|---|---|---|---|---|---|"]
    for a in labels:
        rs = by[a]
        wins = sum(r["result"] == "Victory" for r in rs)
        lo, hi = wilson_interval(wins, len(rs))
        dirty = "*" if any(r["dirty"] == "1" for r in rs) else ""
        count = lambda name: sum(r["result"] == name for r in rs)  # noqa: E731
        short = rs[-1]["commit"][:7] + (" dirty" if dirty else "")
        lines.append(f"| {a} | {short} | {len(rs)} | {wins} "
                     f"| {wins / len(rs):.1%} | {lo:.1%} to {hi:.1%} | {count('Tie')} "
                     f"| {count('Crash')} | {count('Timeout')} |")
    plans = {r["plan"] for r in rows}
    if len(plans) > 1:
        ids = ", ".join(sorted(plans))
        lines += ["", f"MIXED BATCH: the file holds {len(plans)} plan ids ({ids})."]
    if len({frozenset(s) for s in seeds.values()}) > 1:
        lines += ["", "INCOMPLETE BATCH: arms played different seeds; pairs use shared seeds."]
    code = 0
    win = {a: {r["seed"] for r in by[a] if r["result"] == "Victory"} for a in labels}

    def pair(b: str, n: str) -> tuple[int, int, int, int, int]:
        shared = seeds[b] & seeds[n]
        both = len(win[b] & win[n] & shared)
        only_b = len((win[b] - win[n]) & shared)
        only_n = len((win[n] - win[b]) & shared)
        return len(shared), both, only_b, only_n, len(shared) - both - only_b - only_n

    if base is None and new is None and len(labels) == 2:
        base, new = labels
    if base is not None and new is None:
        if base not in by or behind is not None:
            raise Abstain(f"--base alone must name an arm from {labels} and takes no --behind")
        lines += ["", f"Each arm against {base} on shared seeds (development comparisons, "
                      "not corrected for multiple comparisons):", "",
                  "| arm | shared seeds | both won | only base | only arm | neither "
                  "| wins ahead | sign test p |", "|---|---|---|---|---|---|---|---|"]
        for a in labels:
            if a != base:
                n, both, only_b, only_n, neither = pair(base, a)
                lines.append(f"| {a} | {n} | {both} | {only_b} | {only_n} | {neither} "
                             f"| {only_n - only_b:+d} | {sign_test_p(only_b, only_n):.4f} |")
    elif base is not None or new is not None:
        if base not in by or new not in by or base == new:
            raise Abstain(f"--base and --new must name two different arms from {labels}")
        shared_n, both, only_b, only_n, neither = pair(base, new)
        p = sign_test_p(only_b, only_n)
        lines += ["", f"Paired on {shared_n} shared seeds (base={base}, new={new}): "
                      f"both won {both}, "
                      f"only base {only_b}, only new {only_n}, neither {neither}.",
                  f"Sign test on {only_b + only_n} discordant pairs: two-sided exact p = {p:.4f} "
                  "(development comparison, not corrected for multiple comparisons)."]
        if behind is not None:
            fewer = only_b - only_n
            code = 1 if fewer >= behind else 0
            lines += ["", f"Tripwire: fail when new wins at least {behind} fewer than base on "
                          f"shared "
                          f"seeds; new is {fewer} behind: {'FAIL' if code else 'ok'}."]
    elif behind is not None:
        raise Abstain("--behind needs --base and --new (or exactly two arms)")
    return "\n".join(lines), code


def run_batch(a: argparse.Namespace) -> int:
    if not re.fullmatch(r"[\w.-]+", a.name):
        raise Abstain("--name may only hold letters, digits, dot, dash and underscore")
    seeds = parse_seeds(a.seeds)
    arms = resolve_arms(a.arm, a.args)
    cfg = {"bot": a.bot, "map": a.map, "race": a.race, "difficulty": a.difficulty,
           "build": a.build, "timeout": a.timeout, "pinned": 0 if a.no_pin else 1,
           "wsl": 1 if a.wsl else 0}
    if a.wsl:
        if not is_windows():
            raise Abstain("--wsl is only valid when run from Windows")
        if not re.fullmatch(r"[\w$/.~-]+", a.wsl_python):
            raise Abstain(f"--wsl-python {a.wsl_python!r} has characters outside [\\w$/.~-]")
        for x in arms:
            bad = [t for t in run_args(x, cfg, 0) if re.search(r"\s|['\"]", t)]
            if bad:
                raise Abstain(f"arm {x['label']}: run_local args with whitespace or quotes: {bad}")
    plan = plan_id(arms, seeds, cfg)
    out = Path(a.out) if a.out else ROOT / "notes" / "devgames" / f"{a.name}.csv"
    labels = [x["label"] for x in arms]
    done = read_done(out, plan, labels, seeds)
    order = plan_order(labels, seeds)
    by_label = {x["label"]: x for x in arms}
    print(f"plan {plan}: {len(order)} games, {len(done)} already recorded, out={out.name}")
    for x in arms:
        if x["dirty"]:
            print(f"warning: arm {x['label']} has uncommitted changes (commit {x['commit'][:7]})")
    if a.dry_run:
        for i, (seed, label) in enumerate(order, 1):
            print(f"[{i}/{len(order)}] {'done' if (seed, label) in done else 'todo'} "
                  f"seed {seed} {label} {by_label[label]['extra']}".rstrip())
        return 0
    if a.wsl:
        listing = wsl_run("ls ${SC2PATH:-$HOME/StarCraftII}/Versions")
        version = highest_base(listing.split())
        burny = wsl_run(f"{a.wsl_python} -", BURNY_PROGRAM).strip()
        if not burny:
            raise Abstain("cannot determine the burnysc2 version inside WSL")
    else:
        version = sc2_game_version()
        burny = burnysc2_version(a.python)
    out.parent.mkdir(parents=True, exist_ok=True)
    fresh = not out.exists()
    try:
        with out.open("a", encoding="utf-8", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
            if fresh:
                writer.writeheader()
                fh.flush()
            for i, (seed, label) in enumerate(order, 1):
                if (seed, label) in done:
                    continue
                arm = by_label[label]
                if arm_state(arm["path"]) != (arm["commit"], arm["dirty"]):
                    raise Abstain(f"arm {label}: commit or dirty state changed since the start")
                env = dict(os.environ)
                if cfg["pinned"] and not cfg["wsl"]:
                    env["PYTHONHASHSEED"] = str(seed)
                started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                t0 = time.monotonic()
                argv, stdin = build_cmd(arm, cfg, seed, a.python, a.wsl_python)
                limit = a.timeout + 60 if a.wsl else a.timeout
                text, timed_out, rc = play(argv, arm["path"], env, limit, stdin)
                wall = time.monotonic() - t0
                result, replay = parse_output(text)
                if timed_out or (a.wsl and rc in (124, 137)):
                    result = "Timeout"
                gs = ""
                if replay:
                    name = Path(replay).with_suffix(".summary.json").name
                    gs = game_seconds(arm["path"] / "replays" / name)
                writer.writerow({
                    "batch": a.name, "plan": plan, "started_utc": started, "arm": label,
                    "commit": arm["commit"], "dirty": int(arm["dirty"]), "bot": cfg["bot"],
                    "map": cfg["map"], "race": cfg["race"], "difficulty": cfg["difficulty"],
                    "build": cfg["build"], "seed": seed, "extra_args": arm["extra"],
                    "pinned": cfg["pinned"], "result": result, "game_seconds": gs,
                    "wall_seconds": f"{wall:.1f}", "replay": replay, "game_version": version,
                    "burnysc2": burny,
                })
                fh.flush()
                os.fsync(fh.fileno())
                print(f"[{i}/{len(order)}] {label} seed {seed}: {result} {wall:.0f} s")
    except KeyboardInterrupt:
        print("interrupted; the unfinished game wrote no row", file=sys.stderr)
        return 130
    print(summarize(read_rows(out))[0])
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="play a batch of development games")
    r.add_argument("--name", required=True)
    r.add_argument("--arm", action="append", default=[], help="LABEL=WORKTREE (repeatable)")
    r.add_argument("--args", action="append", default=[], help='LABEL="extra run_local args"')
    r.add_argument("--seeds", required=True, help="e.g. 801-810,815")
    r.add_argument("--bot", default="v5")
    r.add_argument("--race", default="terran")
    r.add_argument("--difficulty", default="harder")
    r.add_argument("--build", default="randombuild")
    r.add_argument("--map", default="AcropolisLE")
    r.add_argument("--timeout", type=float, default=900)
    r.add_argument("--out")
    r.add_argument("--python", default=sys.executable)
    r.add_argument("--wsl", action="store_true", help="launch the game through wsl.exe")
    r.add_argument("--wsl-python", default=WSL_PYTHON)
    r.add_argument("--no-pin", action="store_true")
    r.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("summary", help="summarize a batch CSV")
    s.add_argument("file")
    s.add_argument("--base")
    s.add_argument("--new")
    s.add_argument("--behind", type=int)
    a = p.parse_args(argv)
    try:
        if a.cmd == "run":
            return run_batch(a)
        if a.base is None and a.new is not None:
            raise Abstain("--new needs --base (--base alone compares every other arm with it)")
        text, code = summarize(read_rows(Path(a.file)), a.base, a.new, a.behind)
        print(text)
        return code
    except Abstain as error:
        print(f"abstain: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
