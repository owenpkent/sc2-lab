"""Resumable batch playback of the human Protoss vs Terran sample, one game process at a time.

Run in WSL from the repo root (the 2026-12-04 batch):
    SC2PATH=$HOME/StarCraftII SC2_WSL_DETECT=0 python3 scripts/replay_data/run_pvt_batch.py \
        notes/sweeps/_evidence/pvt_sample_2026-12-04.csv ~/replays/4.9.2/replays \
        ~/replays/pilot_pvt notes/sweeps/_evidence/pvt_timings_2026-12-04.csv \
        --extract-python ~/src/sc2-lab/.venv/bin/python

For each sample row, in file order: if the export in <out-dir> is already complete (an end
record), only the timings row is computed; otherwise scripts/replay_view/extract.py plays the
replay from the Protoss player's side (units, every 11 loops, passed explicitly) and then
timings.py's compute_timings is applied. One row per replay is kept in the timings CSV (rewritten
atomically after every replay), so a stopped run resumes where it left off. A checkpoint with a
different header, or with any replay that is not in the sample, is refused, unchanged: move it
aside. A cached
export is reused only if it is complete, made from this replay, its player_id is the sample's
Protoss player, it is not stats-only and its meta every_loops is 11; a row is ok only if the same
holds for a fresh export and that player is observed as Protoss. A checkpoint row is skipped only
if it is ok, observed as Protoss, its sample columns match, and its cached export passes the reuse
test above (any other row, or a missing export, is reprocessed). A skipped row is not trusted as
written: it is recomputed from its cached export, and replaced (logged, counted as
refreshed_from_cache, no extraction, no write if equal) when any column differs. A previously
measured row (ok or unverified) is never overwritten by a failure: if its refresh fails (cache
unusable and extraction failing) it keeps every measured column, with status unverified and the
reason in error; unverified rows are held like failures (stop rules, --retry-failed retries them)
and the summarizer excludes and counts them. The sample-derived columns (stratum, map, result,
MMRs) always come from the current sample, also on unverified rows and on held rows that are not
retried. With --retry-failed, a cached export that passes the reuse test but cannot build a row
is not reused again: the source replay is extracted once (measured values stay if that fails
too). A malformed cached export (non-JSON or truncated record, a frame without its timestamp or
with a field of the wrong type) counts as one that cannot build a row, for that replay only: the
run does not abort. --limit N processes only the
first N sample rows; every other checkpoint row is kept, in sample order, and is not counted in
the failure rules or the summary totals. A sample file that is also an export or the lock file is
refused before any work. A recorded failure is not retried unless
--retry-failed. A failure (missing replay, extraction error, unusable export) is
recorded with its error text and counted; no replay is ever substituted. Stops with exit 3 when
more than --max-failures fail, the same error repeats --max-repeat times in a row, or free disk
drops below --min-free-gb. A lock file makes a second run refuse to start, so two game
processes never run at once.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "replay_view"))
sys.path.insert(0, str(HERE))
import render  # noqa: E402
import timings  # noqa: E402
from pathguard import refuse_alias  # noqa: E402

TIMING_COLS = list(timings.METRICS)
COLUMNS = (["stratum", "replay", "map", "protoss_result", "protoss_mmr", "terran_mmr",
            "game_length_s", "status", "error", "extract_s", "jsonl_bytes", "observed_race",
            "result", "result_reason", "observed_result", "end_shortfall_loops"]
           + TIMING_COLS + ["missing"])
SAMPLE_COLUMNS = ["stratum", "replay", "map", "protoss_mmr", "terran_mmr", "protoss_player_id",
                  "protoss_result", "duration"]


class ExtractError(Exception):
    pass


class Stop(Exception):
    pass


def clean(text: str, limit: int = 300) -> str:
    """Error text without local paths (home folder, repo folder) and on one line."""
    for p in {str(Path.home()), str(HERE.parent.parent)}:
        text = text.replace(p, "~" if p == str(Path.home()) else "<repo>")
    return " ".join(text.split())[:limit]


EVERY_LOOPS = 11  # the benchmark's sampling interval (0.5 s); passed to extract.py explicitly


def export_meta(path: Path) -> dict | None:
    """The export's first record when it is a meta record, else None (unreadable or other)."""
    try:
        with path.open(encoding="utf-8") as f:
            rec = json.loads(f.readline())
    except (OSError, ValueError):
        return None
    return rec if isinstance(rec, dict) and rec.get("type") == "meta" else None


def is_stats_only(path: Path) -> bool:
    """True when the export's meta record says stats_only (extract.py writes the flag on every
    export; a missing flag means units were extracted)."""
    return bool((export_meta(path) or {}).get("stats_only"))


def export_interval(path: Path):
    """The every_loops in the export's meta record (extract.py writes it on every export), or None
    when it is missing or not an integer."""
    v = (export_meta(path) or {}).get("every_loops")
    return v if isinstance(v, int) and not isinstance(v, bool) else None


def usable_cache(path: Path, want: int, rid: str | None = None) -> bool:
    """A cached export is reused only if complete, from the sample's Protoss player, not stats-only
    (the benchmark needs the unit rows), sampled every EVERY_LOOPS loops and, when rid is given,
    made from that replay (meta replay name)."""
    meta = export_meta(path)
    return (meta is not None and is_complete(path) and export_perspective(path) == want
            and not is_stats_only(path) and export_interval(path) == EVERY_LOOPS
            and (rid is None or meta.get("replay") == f"{rid}.SC2Replay"))


def guard_outputs(sample_path, sample, out_dir) -> None:
    """Abstain, before anything is written, when a derived path (an export, the extractor's staging
    files for it, the lock file) is the sample file itself."""
    if sample_path is None:
        return
    out_dir = Path(out_dir)
    refuse_alias(out_dir / ".batch.lock", sample_path, what="sample")
    for s in sample:
        jsonl = out_dir / f"{s['replay']}.jsonl"
        refuse_alias(jsonl, sample_path, what="sample")
        sp = Path(sample_path)
        if sp.parent.resolve() == jsonl.parent.resolve() and sp.name.startswith(jsonl.name + ".") \
                and sp.name.endswith(".partial"):
            raise SystemExit(f"output path {jsonl} would stage into the sample {sp}: abstaining, "
                             "nothing written")


def is_complete(path: Path) -> bool:
    """True when the export ends with an untruncated end record (extract.py publishes only then)."""
    try:
        if not path.is_file() or path.stat().st_size == 0:
            return False
        with path.open("rb") as f:
            f.seek(max(0, path.stat().st_size - 4096))
            tail = f.read().decode("utf-8", "replace").strip().splitlines()
        rec = json.loads(tail[-1])
    except (OSError, IndexError, ValueError):
        return False
    return isinstance(rec, dict) and rec.get("type") == "end" and not rec.get("truncated", False)


def load_sample(path: Path) -> list[dict]:
    with Path(path).open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        missing = [c for c in SAMPLE_COLUMNS if c not in (rd.fieldnames or [])]
        if missing:
            raise SystemExit(f"run_pvt_batch: sample is missing columns {missing}: abstaining")
        return list(rd)


def load_done(path: Path) -> dict[str, dict]:
    """The checkpoint rows by replay id. Refuses (SystemExit, nothing written) a header that is
    not exactly COLUMNS: a row from an older format would be skipped and rewritten with empty
    columns, so the old file must be moved aside and every row recomputed from the exports."""
    if not Path(path).is_file():
        return {}
    with Path(path).open(newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames is None:
            return {}
        if list(rd.fieldnames) != COLUMNS:
            raise SystemExit(
                f"run_pvt_batch: {Path(path).name} has a different column header than the current "
                "format: abstaining, nothing written. Move that file aside so every row is "
                "recomputed from the cached exports.")
        return {r["replay"]: r for r in rd}


def save(path: Path, rows: list[dict]) -> None:
    """Write the checkpoint through an exclusively created temp file in the same directory."""
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".partial", dir=path.parent)
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def base_row(s: dict) -> dict:
    row = {c: "" for c in COLUMNS}
    row.update({"stratum": s["stratum"], "replay": s["replay"], "map": s["map"],
                "protoss_result": s["protoss_result"], "protoss_mmr": s["protoss_mmr"],
                "terran_mmr": s["terran_mmr"]})
    return row


def fill_from_export(row: dict, jsonl: Path) -> None:
    """Fill the timings columns from a complete export. Raises ReplayFormatError (a ValueError) if
    unusable, also for a malformed record that the parsing and timing code reject with a KeyError
    (a frame without its timestamp), IndexError, TypeError or AttributeError (a field of the wrong
    shape): one bad export never aborts the run."""
    try:
        meta, frames, end = render.load_jsonl(jsonl)
        tim = timings.compute_timings(meta, frames, end)
        race = timings._race(meta) or ""
        result, note = timings.benchmark_result(meta, end)
        shortfall = timings._fmt(timings.end_shortfall(meta, end))
        length = (end or {}).get("t", frames[-1]["t"])
    except (KeyError, IndexError, TypeError, AttributeError) as e:
        raise render.ReplayFormatError(f"malformed record: {type(e).__name__}: {e}") from e
    row["observed_race"] = race
    row["end_shortfall_loops"] = shortfall
    row["result"], row["result_reason"] = result or "", note or ""
    row["observed_result"] = (end or {}).get("observed_result") or ""
    row["game_length_s"] = length
    row["jsonl_bytes"] = jsonl.stat().st_size
    for k in TIMING_COLS:
        v = tim[k]["value"]
        row[k] = "" if v is None else v
    row["missing"] = "; ".join(f"{k}: {d['reason']}" for k, d in tim.items() if d["value"] is None)


def export_perspective(jsonl: Path):
    """The player_id in the export's meta record, or None when unreadable."""
    pid = (export_meta(jsonl) or {}).get("player_id")
    return pid if isinstance(pid, int) and not isinstance(pid, bool) else None


def fail(row: dict, error: str) -> dict:
    row["status"], row["error"] = "failed", clean(error)
    return row


SAMPLE_DERIVED = ["stratum", "map", "protoss_result", "protoss_mmr", "terran_mmr"]


def is_done(prev: dict, s: dict, jsonl: Path) -> bool:
    """A checkpoint row that needs no work: ok, observed as Protoss, its sample-derived columns
    equal to the sample's, and its cached export present and passing the same reuse test as a fresh
    run (a legacy or stats-only row, or a missing export, is reprocessed: fail closed)."""
    return (prev.get("status") == "ok" and prev.get("observed_race") == "Protoss"
            and all(prev.get(c) == s[c] for c in SAMPLE_DERIVED)
            and usable_cache(jsonl, int(s["protoss_player_id"]), s["replay"]))


HELD = ("failed", "unverified")  # not retried without --retry-failed, counted by the stop rules
MEASURED = ("ok", "unverified")  # rows that carry measured values, never overwritten by a failure


def build_row(s: dict, jsonl: Path, want: int) -> dict:
    """A fresh row from an export on disk: ok only if the export passes every check, else failed
    (never raises for an unreadable export)."""
    rid, row = s["replay"], base_row(s)
    try:
        fill_from_export(row, jsonl)
        got = export_perspective(jsonl)
        if is_stats_only(jsonl):
            row["result"] = row["result_reason"] = ""
            fail(row, "export is stats-only (no unit rows), the benchmark needs units")
        elif got != want:
            row["result"] = row["result_reason"] = ""
            fail(row, f"export is from player {got}, the sample's Protoss player is {want}")
        elif export_interval(jsonl) != EVERY_LOOPS:
            row["result"] = row["result_reason"] = ""
            fail(row, f"export is sampled every {export_interval(jsonl)} loops, the "
                 f"benchmark needs {EVERY_LOOPS}")
        elif (export_meta(jsonl) or {}).get("replay") != f"{rid}.SC2Replay":
            row["result"] = row["result_reason"] = ""
            fail(row, "export is from a different replay than the sample row")
        elif row["observed_race"] != "Protoss":
            row["result"] = row["result_reason"] = ""
            fail(row, f"export observed race is {row['observed_race'] or 'unknown'}, not Protoss")
        else:
            row["status"] = "ok"
    except (OSError, ValueError) as e:  # ReplayFormatError is a ValueError
        fail(row, f"export unusable: {type(e).__name__}: {e}")
    return row


def run_batch(sample, replay_dir, out_dir, csv_path, extract_fn, *, max_failures=20, max_repeat=5,
              min_free_gb=10.0, retry_failed=False, log=print, free_fn=None, limit=None,
              sample_path=None):
    """Process the sample in order (only its first `limit` rows when given; every other checkpoint
    row is kept). Returns a summary dict; raises Stop (after saving) on a rule."""
    replay_dir, out_dir, csv_path = Path(replay_dir), Path(out_dir), Path(csv_path)
    full = list(sample)
    sample = full[:limit]
    guard_outputs(sample_path, sample, out_dir)
    done = load_done(csv_path)
    in_sample = {s["replay"] for s in full}
    foreign = sorted(rid for rid in done if rid not in in_sample)
    if foreign:
        raise SystemExit(
            f"run_pvt_batch: {csv_path.name} has {len(foreign)} replay(s) that are not in this "
            "sample (it belongs to a different sample): abstaining, nothing written. Move that "
            "file aside to start this sample.")
    out_dir.mkdir(parents=True, exist_ok=True)
    free_fn = free_fn or (lambda: shutil.disk_usage(out_dir).free / 1e9)
    rows = {s["replay"]: done[s["replay"]] for s in full if s["replay"] in done}
    selected = {s["replay"] for s in sample}
    played = reused = failed_now = refreshed = 0
    last_err, repeat = None, 0

    def persist():
        save(csv_path, [rows[s["replay"]] for s in full if s["replay"] in rows])

    def count(*statuses):  # the selected rows only: the other checkpoint rows are kept, not counted
        return sum(1 for k, r in rows.items() if k in selected and r["status"] in statuses)

    def n_failed():
        return count(*HELD)

    for s in sample:
        rid = s["replay"]
        prev = rows.get(rid)
        jsonl = out_dir / f"{rid}.jsonl"
        want = int(s["protoss_player_id"])
        row = None
        if prev and is_done(prev, s, jsonl):
            # not trusted as written: recompute from the usable cached export (no extraction)
            new = build_row(s, jsonl, want)
            new["extract_s"] = prev["extract_s"]  # extraction time is not in the export
            changed = [c for c in COLUMNS if str(new[c]) != prev[c]]
            if new["status"] == "ok" and not changed:
                continue
            if new["status"] == "ok":
                rows[rid] = new
                refreshed += 1
                log(f"refreshed {rid[:8]} from its cached export: {', '.join(changed)}")
                persist()
                continue
            row = new  # the usable export could not be read: kept below as unverified
        elif prev and prev["status"] in HELD and not retry_failed:
            current = dict(prev, **{c: s[c] for c in SAMPLE_DERIVED})  # sample columns are current
            if current != prev:
                rows[rid] = current
                persist()
            continue
        if row is not None and row["status"] != "ok" and retry_failed:
            row = None  # an explicit retry does not trust a cache it cannot read: extract once
        if row is None and free_fn() < min_free_gb:
            persist()
            raise Stop(f"free disk below {min_free_gb} GB")
        if row is None and usable_cache(jsonl, want, rid):
            row = build_row(s, jsonl, want)
            if row["status"] != "ok" and retry_failed:
                row = None  # same: fall back to the source replay instead of reusing it again
            else:
                reused += 1
        if row is not None:
            pass
        else:
            t0 = time.monotonic()
            try:
                extract_fn(replay_dir / f"{rid}.SC2Replay", jsonl, want)
                row = build_row(s, jsonl, want)
            except ExtractError as e:
                row = fail(base_row(s), str(e))
            row["extract_s"] = round(time.monotonic() - t0, 2)
            played += 1
        if row["status"] != "ok" and prev and prev["status"] in MEASURED:
            # never replace measured values with a failure: keep them, record why they are stale
            # (the sample-derived columns still come from the current sample, never from prev)
            row = dict(prev, status="unverified", error=row["error"],
                       **{c: s[c] for c in SAMPLE_DERIVED})
        rows[rid] = row
        persist()
        if rows[rid]["status"] in HELD:
            failed_now += 1
            err = rows[rid]["error"]
            repeat = repeat + 1 if err == last_err else 1
            last_err = err
            log(f"FAILED {rid[:8]}: {err}")
            if n_failed() > max_failures:
                raise Stop(f"more than {max_failures} failures")
            if repeat >= max_repeat:
                raise Stop(f"the same error {repeat} times in a row: {err}")
        else:
            last_err, repeat = None, 0
            log(f"ok {rid[:8]} {rows[rid]['extract_s'] or 'reused'}")
    return {"played": played, "reused": reused, "failed_this_run": failed_now,
            "failed_total": n_failed(), "unverified_total": count("unverified"),
            "refreshed_from_cache": refreshed, "ok_total": count("ok"), "total": len(sample)}


def make_extractor(python: str, timeout: int):
    script = HERE.parent / "replay_view" / "extract.py"

    def run(replay: Path, out: Path, player_id: int) -> None:
        if not replay.is_file():
            raise ExtractError(f"replay file not found: {replay.name}")
        cmd = [python, str(script), str(replay), str(out), "--player-id", str(player_id),
               "--every-loops", str(EVERY_LOOPS)]
        p = subprocess.Popen(cmd,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                             start_new_session=True)
        try:
            output, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            raise ExtractError(f"timeout after {timeout} s") from None
        finally:
            if p.poll() is None:
                os.killpg(p.pid, signal.SIGKILL)
        if p.returncode != 0:
            lines = [ln for ln in output.splitlines() if ln.strip()]
            raise ExtractError(f"extract.py exit {p.returncode}: " + " | ".join(lines[-3:]))
    return run


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("sample", type=Path)
    ap.add_argument("replay_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("timings_csv", type=Path)
    ap.add_argument("--extract-python", default=sys.executable)
    ap.add_argument("--timeout", type=int, default=900, help="seconds per extraction")
    ap.add_argument("--max-failures", type=int, default=20)
    ap.add_argument("--max-repeat", type=int, default=5)
    ap.add_argument("--min-free-gb", type=float, default=10.0)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--limit", type=int, help="process only the first N sample rows")
    a = ap.parse_args()
    if not os.environ.get("SC2PATH"):
        print("abstain: SC2PATH is not set", file=sys.stderr)
        return 2
    refuse_alias(a.timings_csv, a.sample, what="sample")
    sample = load_sample(a.sample)
    guard_outputs(a.sample, sample[:a.limit], a.out_dir)
    a.out_dir.mkdir(parents=True, exist_ok=True)
    lock = a.out_dir / ".batch.lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        print(f"abstain: {lock.name} exists, another batch may be running (delete it if not)",
              file=sys.stderr)
        return 2
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    try:
        summary = run_batch(sample, a.replay_dir, a.out_dir, a.timings_csv,
                            make_extractor(a.extract_python, a.timeout),
                            max_failures=a.max_failures,
                            max_repeat=a.max_repeat, min_free_gb=a.min_free_gb,
                            retry_failed=a.retry_failed, limit=a.limit, sample_path=a.sample,
                            log=lambda m: print(m, flush=True))
    except Stop as e:
        print(f"STOPPED: {e}", file=sys.stderr)
        return 3
    finally:
        lock.unlink(missing_ok=True)
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
