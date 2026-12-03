"""Render an extract.py JSONL to a top-down MP4, a stats chart PNG and a stats table (Windows, uv).

Usage: uv run --group viz python scripts/replay_view/render.py <in.jsonl> [--out-dir DIR]
           [--seconds-per-frame 1.0] [--fps 10] [--no-video]

Writes <stem>.mp4, <stem>_stats.png and <stem>_stats.md next to the input unless --out-dir is given.
Frames are piped to ffmpeg (H.264, yuv420p); no PNG sequence is written. Colours follow the okstudio
arctic palette (deep navy, cyan accent), copied as plain hex values.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

# okstudio arctic palette (dark)
BG, PANEL, GRID, AXIS = "#0c1118", "#131c29", "#233245", "#5d7087"
INK, MUTED, ACCENT = "#e2ecf5", "#7f93a8", "#35c4d7"
ENEMY, ENEMY_STRUCT, GOOD, S1, S4 = "#ff6f85", "#ff9f43", "#2fae74", "#5b9cff", "#a193ff"

SELF, ALLY, NEUTRAL, ENEMY_A = 1, 2, 3, 4
WORKERS = {"PROBE", "SCV", "DRONE", "MULE"}
ALWAYS_SKIP = {"LARVA", "EGG"}
SCHEMA_CURRENT = 2  # extract.py meta "schema": 2 = enemies filtered to the player's view
LOOPS_PER_S = 22.4
TERMINAL_LOOP = 4294967295  # SC2 result-only terminal observation sentinel; never a real frame


class ReplayFormatError(ValueError):
    pass


def load_jsonl(path: Path) -> tuple[dict, list[dict], dict | None]:
    """Return (meta, frames, end). Fails closed on a file without a meta record or frames."""
    meta, end, frames = None, None, []
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            kind = rec.get("type")
            if kind == "meta":
                meta = rec
            elif kind == "frame":
                frames.append(rec)
            elif kind == "end":
                end = rec
    if meta is None:
        raise ReplayFormatError(f"{path}: no meta record")
    if meta.get("schema") != SCHEMA_CURRENT:
        raise ReplayFormatError("legacy or unknown export: re-extract with extract.py")
    if not frames:
        raise ReplayFormatError(f"{path}: no frame records")
    dur = meta.get("game_duration_loops")
    for fr in frames:
        loop = fr.get("loop")
        if loop == TERMINAL_LOOP or (dur and loop is not None and loop > dur):
            raise ReplayFormatError(f"{path}: corrupt export (frame at loop {loop} beyond the game)")
    return meta, frames, end


def fmt_time(t: float) -> str:
    return f"{int(t // 60):d}:{int(t % 60):02d}"


def _at_or_after(frames: list[dict], t: float) -> dict | None:
    for fr in frames:
        if fr["t"] >= t:
            return fr
    return None


def first_enemy_contact(frames: list[dict]) -> dict:
    """First time any enemy unit, and any enemy army unit (non-worker, non-structure), was visible."""
    any_t, army_t, army_type = None, None, None
    for fr in frames:
        for u in fr["units"]:
            if u[0] != ENEMY_A:
                continue
            if any_t is None:
                any_t = fr["t"]
            if not u[5] and u[1] not in WORKERS and u[1] not in ALWAYS_SKIP and army_t is None:
                army_t, army_type = fr["t"], u[1]
        if any_t is not None and army_t is not None:
            break
    return {"any_enemy_t": any_t, "enemy_army_t": army_t, "enemy_army_type": army_type}


def nearest_frame(frames: list[dict], t: float) -> dict | None:
    """Sampled frame nearest to t, or None when the capture ends before t."""
    if frames[-1]["t"] < t:
        return None
    return min(frames, key=lambda fr: abs(fr["t"] - t))


def resolve_result(meta: dict, end: dict | None, complete: bool) -> tuple[str | None, str | None]:
    """(result, reason). Only the terminal observation's player result counts; the replay metadata
    may confirm it but never supplies it, and a disagreement hides both."""
    if not complete:
        return None, "partial capture"
    observed = (end or {}).get("observed_result")
    if not observed:
        return None, "no terminal observation result"
    declared = meta.get("result")
    if declared and declared != observed:
        return None, f"conflict: observation {observed}, metadata {declared}"
    return observed, None


def is_complete(end: dict | None, meta: dict | None = None) -> bool:
    """A terminal record that is not flagged truncated and, when the header gives the duration,
    reaches it (within one sampling step); older exports wrote a normal-looking end after a failure."""
    if not end or end.get("truncated", False):
        return False
    dur = (meta or {}).get("game_duration_loops")
    if dur:
        tol = max(1, int((meta or {}).get("every_loops") or 11)) * 2
        if end.get("loop") is None or end["loop"] < dur - tol:
            return False
    return True


def compute_stats(meta: dict, frames: list[dict], end: dict | None) -> dict:
    last = frames[-1]
    complete = is_complete(end, meta)
    result, result_note = resolve_result(meta, end, complete)
    length = end.get("t", last["t"]) if complete else last["t"]
    peak_supply = max(fr["stats"]["food_used"] for fr in frames)
    peak_army = max(fr["stats"]["food_army"] for fr in frames)
    workers_at = {}
    for minutes in (3, 5, 8):
        fr = nearest_frame(frames, minutes * 60)
        if fr is None and complete and length >= minutes * 60:
            fr = last  # the game reached the milestone but no sample did: show the last sample
            workers_at[minutes] = {"workers": fr["stats"]["food_workers"], "t": fr["t"], "unsampled": True}
            continue
        workers_at[minutes] = {"workers": fr["stats"]["food_workers"], "t": fr["t"]} if fr else None
    return {
        "length_s": length,
        "complete": complete,
        "result": result,
        "result_note": result_note,
        "peak_supply": peak_supply,
        "peak_army": peak_army,
        "peak_army_t": next(fr["t"] for fr in frames if fr["stats"]["food_army"] == peak_army),
        "workers_at": workers_at,
        "contact": first_enemy_contact(frames),
        "frames": len(frames),
    }


def stats_markdown(meta: dict, stats: dict) -> str:
    c = stats["contact"]
    complete = stats["complete"]

    def when(t):
        return fmt_time(t) if t is not None else "not seen"

    rows = [
        ("Replay", meta.get("replay", "")),
        ("Map", meta.get("map_name", "")),
        ("Game version", meta.get("game_version", "")),
        ("Capture", "complete" if complete else "PARTIAL (no valid terminal record)"),
        ("Result (our bot)", stats["result"] or f"not available ({stats['result_note']})"),
        ("Game length", f"{fmt_time(stats['length_s'])} ({stats['length_s']:.0f} s)" if complete
         else f"not available (captured up to {fmt_time(stats['length_s'])})"),
        ("Peak supply used", stats["peak_supply"]),
        ("Peak army supply", f"{stats['peak_army']} at {fmt_time(stats['peak_army_t'])}"),
    ]
    for m, w in stats["workers_at"].items():
        rows.append((f"Workers at {m} min",
                     (f"{w['workers']} (last sample at {fmt_time(w['t'])}; milestone unsampled)"
                      if w.get("unsampled") else f"{w['workers']} (sampled at {fmt_time(w['t'])})")
                     if w is not None
                     else ("game ended earlier" if complete else "capture ended earlier")))
    rows.append(("First enemy unit seen", when(c["any_enemy_t"])))
    army = when(c["enemy_army_t"]) + (f" ({c['enemy_army_type']})" if c["enemy_army_t"] is not None else "")
    rows.append(("First enemy army unit seen", army))
    out = ["| Stat | Value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rows]
    out += ["", "Enemy contact is the first time our bot observed the enemy (fog of war). The enemy may "
            "have been present earlier."]
    return "\n".join(out) + "\n"


def draw_stats_chart(meta: dict, frames: list[dict], stats: dict, out: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = [fr["t"] / 60 for fr in frames]
    s = [fr["stats"] for fr in frames]
    fig, axes = plt.subplots(2, 2, figsize=(12.8, 7.2), dpi=100, facecolor=BG)
    panels = [
        ("Supply", [("used", "food_used", ACCENT), ("cap", "food_cap", AXIS)]),
        ("Workers", [("workers", "food_workers", S1)]),
        ("Army supply", [("army", "food_army", ENEMY)]),
        ("Banked resources", [("minerals", "minerals", S4), ("gas", "vespene", GOOD)]),
    ]
    for ax, (title, series) in zip(axes.flat, panels):
        ax.set_facecolor(PANEL)
        for label, key, colour in series:
            ax.plot(t, [r[key] for r in s], color=colour, lw=1.6, label=label)
        ax.set_title(title.upper(), color=INK, loc="left", fontsize=10, fontweight="bold")
        ax.set_xlabel("Game time, min", color=MUTED, fontsize=9)
        ax.grid(color=GRID, lw=0.6)
        ax.tick_params(colors=MUTED, labelsize=8)
        for sp in ax.spines.values():
            sp.set_color(AXIS)
        ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=INK, fontsize=8, loc="upper left")
        ax.set_xlim(0, max(t))
        ax.set_ylim(bottom=0)
    result = stats["result"] or ("PARTIAL CAPTURE" if not stats["complete"] else "result not available")
    length = fmt_time(stats["length_s"]) + ("" if stats["complete"] else " (captured)")
    fig.suptitle(f"{meta.get('replay', '')}   {meta.get('map_name', '')}   {result}   {length}",
                 color=ACCENT, fontsize=11, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out, facecolor=BG)
    plt.close(fig)


def render_video(meta: dict, frames: list[dict], out: Path, seconds_per_frame: float, fps: int,
                 result: str | None = None) -> int:
    """Draw frames and pipe raw RGB to ffmpeg. Returns the number of video frames written."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    W, H, DPI = 1280, 720, 100
    x0, y0, x1, y1 = meta.get("playable_area") or [0, 0, *meta["map_size"]]
    span = max(x1 - x0, y1 - y0)
    fig = plt.figure(figsize=(W / DPI, H / DPI), dpi=DPI, facecolor=BG)
    map_h = 0.86
    ax = fig.add_axes((0.01, 0.02, map_h * H / W, map_h), facecolor=PANEL)
    ax.set_xlim(x0, x0 + span)
    ax.set_ylim(y0, y0 + span)
    ax.set_xticks([])
    ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_color(GRID)
    pts_per_unit = (map_h * H) / span * 72 / DPI

    def layer(marker, colour, z):
        return ax.scatter([], [], marker=marker, c=colour, s=1, linewidths=0, zorder=z)

    neutral = layer("s", "#2c3b50", 1)
    geysers = layer("s", "#3f6b5f", 2)
    e_struct = layer("s", ENEMY_STRUCT, 3)
    s_struct = layer("s", ACCENT, 4)
    e_unit = layer("o", ENEMY, 5)
    s_unit = layer("o", "#8fe8f2", 6)
    head = fig.text(0.012, 0.955, "", color=ACCENT, fontsize=15, fontweight="bold", va="center",
                    family="monospace")
    sub = fig.text(0.012, 0.915, "", color=MUTED, fontsize=10, va="center", family="monospace")
    side = fig.text(0.54, 0.86, "", color=INK, fontsize=11, va="top", family="monospace",
                    linespacing=1.5)
    fig.text(0.54, 0.03, "cyan: ours   orange/red: enemy (visible only)   grey-green: minerals, geysers",
             color=MUTED, fontsize=8, family="monospace")

    def update(layer_, rows):
        if not rows:
            layer_.set_offsets(np.empty((0, 2)))
            return
        xy = np.array([[r[2], r[3]] for r in rows])
        sz = np.array([max(2.5, 2 * r[4] * pts_per_unit) ** 2 for r in rows])
        layer_.set_offsets(xy)
        layer_.set_sizes(sz)

    step = max(1, round(seconds_per_frame / max(1e-9, frames[1]["t"] - frames[0]["t"]))) \
        if len(frames) > 1 else 1
    picked = frames[::step]
    if picked[-1] is not frames[-1]:
        picked.append(frames[-1])
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264",
           "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "veryfast", "-movflags", "+faststart",
           str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    result = result or "not available"
    try:
        for fr in picked:
            groups = {"n": [], "g": [], "es": [], "ss": [], "eu": [], "su": []}
            counts = Counter()
            for u in fr["units"]:
                al, name = u[0], u[1]
                if name in ALWAYS_SKIP:
                    continue
                if al == NEUTRAL:
                    if "GEYSER" in name:
                        groups["g"].append(u)
                    elif "MINERAL" in name:
                        groups["n"].append(u)
                elif al == ENEMY_A:
                    groups["es" if u[5] else "eu"].append(u)
                elif al in (SELF, ALLY):
                    groups["ss" if u[5] else "su"].append(u)
                    if al == SELF:
                        counts[name] += 1
            update(neutral, groups["n"])
            update(geysers, groups["g"])
            update(e_struct, groups["es"])
            update(s_struct, groups["ss"])
            update(e_unit, groups["eu"])
            update(s_unit, groups["su"])
            st = fr["stats"]
            head.set_text(f"{fmt_time(fr['t'])}   {meta.get('map_name', '')}")
            sub.set_text(f"supply {st['food_used']}/{st['food_cap']}   workers {st['food_workers']}   "
                         f"army {st['food_army']}   minerals {st['minerals']}   gas {st['vespene']}")
            lines = ["OUR UNITS"] + [f"{n:<18}{c:>3}" for n, c in counts.most_common(18)]
            ne = len(groups["eu"]) + len(groups["es"])
            lines += ["", f"enemy visible     {ne:>3}", "", f"result: {result}" if fr is picked[-1] else ""]
            side.set_text("\n".join(lines))
            fig.canvas.draw()
            proc.stdin.write(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].tobytes())
    finally:
        proc.stdin.close()
        rc = proc.wait()
        plt.close(fig)
    if rc != 0:
        raise RuntimeError(f"ffmpeg exited with {rc}")
    return len(picked)


def render_all(jsonl: Path, out_dir: Path | None = None, seconds_per_frame: float = 1.0,
               fps: int = 10, video: bool = True) -> dict:
    jsonl = Path(jsonl)
    out_dir = Path(out_dir) if out_dir else jsonl.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    meta, frames, end = load_jsonl(jsonl)
    stem = jsonl.stem
    stats = compute_stats(meta, frames, end)
    (out_dir / f"{stem}_stats.md").write_text(stats_markdown(meta, stats), encoding="utf-8")
    draw_stats_chart(meta, frames, stats, out_dir / f"{stem}_stats.png")
    stats["video_frames"] = render_video(meta, frames, out_dir / f"{stem}.mp4", seconds_per_frame,
                                         fps, stats["result"] or "not available"
                                         ) if video else 0
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("jsonl", type=Path)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--seconds-per-frame", type=float, default=1.0)
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--no-video", action="store_true")
    a = ap.parse_args()
    try:
        stats = render_all(a.jsonl, a.out_dir, a.seconds_per_frame, a.fps, not a.no_video)
    except (OSError, ReplayFormatError) as e:
        print(f"abstain: {e}", file=sys.stderr)
        return 2
    outcome = stats["result"] or ("PARTIAL capture, no result" if not stats["complete"]
                                  else f"result not available ({stats['result_note']})")
    print(f"{a.jsonl.stem}: {fmt_time(stats['length_s'])} {outcome} "
          f"video frames {stats['video_frames']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
