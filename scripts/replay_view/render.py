"""Render an extract.py JSONL to a top-down MP4, a stats chart PNG and a stats table (Windows, uv).

Usage: uv run --group viz python scripts/replay_view/render.py <in.jsonl> [--out-dir DIR]
           [--seconds-per-frame 1.0] [--fps 10] [--no-video] [--no-page] [--opponent PATH]

Writes <stem>.mp4, <stem>_stats.png, <stem>_stats.md and <stem>.html (interactive page, page.py) next
to the input unless --out-dir is given. The opponent's curves come from <stem>.opp.jsonl beside the input
(extract.py --player-id <other> --stats-only) or from --opponent PATH; a file that does not match the main
export (other replay, same player, other game length) makes the run abstain.
Frames are piped to ffmpeg (H.264, yuv420p); no PNG sequence is written. Colours follow the okstudio
arctic palette (deep navy, cyan accent), copied as plain hex values.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import textwrap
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


def players_of(meta: dict) -> tuple[dict, dict]:
    """(ours, opponent) entries of meta["players"]; an empty dict when the export lacks them."""
    ours, opp = {}, {}
    for p in meta.get("players") or []:
        if p.get("id") == meta.get("player_id"):
            ours = p
        else:
            opp = p
    return ours, opp


def opponent_label(meta: dict) -> str:
    """Race, difficulty and AI build of the opponent, e.g. "Terran MediumHard". Never inferred from a
    file name: an export without the header fields says "difficulty not recorded"."""
    _, opp = players_of(meta)
    race = (opp.get("race") or "unknown race").title()
    kind = opp.get("type")
    if kind == "Computer" and opp.get("difficulty"):
        label = f"{race} {opp['difficulty']}"
        if opp.get("ai_build") and opp["ai_build"] != "RandomBuild":
            label += f" {opp['ai_build']}"
        return label
    if kind == "Participant":
        return f"{race} (player)"
    return f"{race} (difficulty not recorded)"


def matchup_text(meta: dict) -> str:
    ours, _ = players_of(meta)
    return f"{(ours.get('race') or 'unknown race').title()} (our bot) vs {opponent_label(meta)}"


# the four graphs shared by the video, the stats PNG and the page: (id, title, value of one frame's stats)
GRAPHS = [
    ("army", "Army supply", lambda s: s["food_army"]),
    ("workers", "Workers", lambda s: s["food_workers"]),
    ("income", "Income per min", lambda s: s["collection_rate_minerals"] + s["collection_rate_vespene"]),
    ("lost", "Army value lost", lambda s: s["lost_army_value"]),
]
OPP_CAPTION = "Opponent curves come from replay data the bot could not see during the game."
NO_OPP_CAPTION = "opponent stats not extracted"
NOT_RECORDED = "not recorded, re-extract"
THEIR_NOT_EXTRACTED = "their units not extracted"
THEIR_LOOP_MISMATCH = ("their units not drawn: the two exports were sampled at different loops, "
                       "re-extract with the same --every-loops")
SEEN_TOL = 0.05  # map units: an opponent row this close to a seen enemy row is the same unit
LEGEND_SEEN = "solid: enemy the bot saw at that moment"
LEGEND_FADED = "faded: enemy units the bot could not see (replay data)"
LIST_CAP = 12
UNIT_TEXT_HOLD_S = 1.0  # video seconds between refreshes of the unit lists
FADE = 0.55  # alpha of opponent marks the bot could not see


def has_units(opp_frames: list[dict] | None, ometa: dict | None = None) -> bool:
    """True when an opponent export carries unit rows (extracted without --stats-only)."""
    if not opp_frames or (ometa or {}).get("stats_only"):
        return False
    return any(fr["units"] for fr in opp_frames)


def their_rows(fr: dict) -> list:
    """The opponent's own units in its export: alliance 1 there. Its view of our units (4) and its
    neutral rows are not used."""
    return [u for u in fr["units"] if u[0] == SELF and u[1] not in ALWAYS_SKIP]


def unit_order(rows_per_frame) -> list[str]:
    """Stable row order for a unit list, computed once per game from all frames: army units first
    (non-worker, non-structure), then workers, then structures; inside a category by first appearance.
    A type never moves relative to the others."""
    first: dict[str, tuple[int, int]] = {}
    for rows in rows_per_frame:
        for u in rows:
            if u[1] not in first:
                first[u[1]] = (2 if u[5] else 1 if u[1] in WORKERS else 0, len(first))
    return sorted(first, key=first.__getitem__)


def our_rows(fr: dict) -> list:
    return [u for u in fr["units"] if u[0] == SELF and u[1] not in ALWAYS_SKIP]


def text_refresh_flags(n: int, fps: float, hold: float) -> list[bool]:
    """Per video frame: refresh the unit text? Frame 0, then once the video time since the last refresh
    reaches `hold` seconds, and always the last frame."""
    flags, last = [], None
    for k in range(n):
        if k == n - 1 or last is None or (k - last) / fps >= hold - 1e-9:
            flags.append(True)
            last = k
        else:
            flags.append(False)
    return flags


def list_lines(title: str, counts: Counter, cap: int = LIST_CAP, width: int = 15,
               order: list[str] | None = None) -> list[str]:
    """A unit list capped at `cap` rows, with a "+N more" line when cut. With `order` the rows keep that
    fixed order and types whose count is zero are hidden; without it they sort by count."""
    items = ([(n, counts[n]) for n in order if counts.get(n)] if order is not None
             else counts.most_common())
    lines = [title] + [f"{n[:width]:<{width}}{c:>3}" for n, c in items[:cap]]
    if len(items) > cap:
        lines.append(f"+{len(items) - cap} more")
    return lines


def legend_lines(opp_units: bool) -> list[str]:
    lines = ["cyan: ours", LEGEND_SEEN]
    if opp_units:
        lines.append(LEGEND_FADED)
    lines.append("grey-green: minerals, geysers")
    return lines


def series_values(frames: list[dict] | None, fn) -> list | None:
    """One value per frame (None for a gap frame), or None when any frame lacks a field the series
    needs (older export)."""
    if not frames or all(fr is None for fr in frames):
        return None
    try:
        return [None if fr is None else fn(fr["stats"]) for fr in frames]
    except (KeyError, TypeError):
        return None


def align_opponent(frames: list[dict], opp_frames: list[dict]) -> list[dict | None]:
    """For each main frame the opponent frame of the same loop, else the nearest loop. None where the
    main loop is strictly before the opponent's first sample or strictly after its last one (no
    tolerance): an opponent value is never shown outside the times it was observed."""
    import bisect

    loops = [f["loop"] for f in opp_frames]
    out = []
    for fr in frames:
        if not loops or fr["loop"] < loops[0] or fr["loop"] > loops[-1]:
            out.append(None)
            continue
        i = bisect.bisect_left(loops, fr["loop"])
        cand = [j for j in (i - 1, i) if 0 <= j < len(loops)]
        out.append(opp_frames[min(cand, key=lambda j: abs(loops[j] - fr["loop"]))])
    return out


def exact_opponent(frames: list[dict], opp_frames: list[dict]) -> list[dict] | None:
    """For each main frame the opponent frame of exactly the same loop, or None when any loop has no
    match (the two exports were sampled differently). Unit overlays use only this."""
    by_loop = {f["loop"]: f for f in opp_frames}
    out = [by_loop.get(fr["loop"]) for fr in frames]
    return None if any(o is None for o in out) else out


def unseen_rows(main_fr: dict, theirs: list) -> list:
    """The opponent rows the bot did not see: those without a matching enemy row (same type, same
    position) in the main frame at the same loop, so a seen unit is never drawn twice."""
    seen = [u for u in main_fr["units"] if u[0] == ENEMY_A]
    out = []
    for u in theirs:
        hit = next((s for s in seen if s[1] == u[1] and abs(s[2] - u[2]) <= SEEN_TOL
                    and abs(s[3] - u[3]) <= SEEN_TOL), None)
        if hit is None:
            out.append(u)
        else:
            seen.remove(hit)
    return out


def graph_data(frames: list[dict], opp_frames: list[dict] | None) -> list[dict]:
    """The four two-player graphs. ours/opp is a list per frame, or None when not recorded."""
    opp = align_opponent(frames, opp_frames) if opp_frames else None
    return [{"id": gid, "title": title, "ours": series_values(frames, fn),
             "opp": series_values(opp, fn) if opp else None} for gid, title, fn in GRAPHS]


def load_opponent(path: Path, meta: dict) -> tuple[dict, list[dict]]:
    """Load an opponent stats export and check it belongs to this game. Fails closed: another replay,
    the same player as the main file, or another game length makes render abstain."""
    path = Path(path)
    if not path.is_file():
        raise ReplayFormatError(f"opponent file not found: {path}")
    ometa, oframes, oend = load_jsonl(path)
    if ometa.get("replay") != meta.get("replay"):
        raise ReplayFormatError(f"opponent file {path.name} is from replay {ometa.get('replay')!r}, "
                                f"not {meta.get('replay')!r}: opponent stats not drawn")
    if ometa.get("player_id") is None or ometa.get("player_id") == meta.get("player_id"):
        raise ReplayFormatError(f"opponent file {path.name} has player_id {ometa.get('player_id')}, the same "
                                "as the main file (or none): opponent stats not drawn")
    if ometa.get("game_duration_loops") != meta.get("game_duration_loops"):
        raise ReplayFormatError(f"opponent file {path.name} has game_duration_loops "
                                f"{ometa.get('game_duration_loops')}, the main file has "
                                f"{meta.get('game_duration_loops')}: opponent stats not drawn")
    if not is_complete(oend, ometa):
        raise ReplayFormatError(f"opponent file {path.name} is a partial capture (no valid terminal "
                                "record or it ends before the game does): opponent stats not drawn")
    return ometa, oframes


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


def resource_stats(frames: list[dict]) -> dict:
    """Unspent resources at 5, 8 and 10 minutes, totals at the last sample, and when each upgrade
    was first seen finished. Totals and upgrades are None for exports made before they were kept."""
    unspent = {}
    for minutes in (5, 8, 10):
        fr = nearest_frame(frames, minutes * 60)
        unspent[minutes] = (fr["stats"]["minerals"], fr["stats"]["vespene"], fr["t"]) if fr else None
    last = frames[-1]["stats"]
    totals = None
    if "minerals_collected" in last:
        totals = {k: (round(last[f"{k}_collected"]), round(last[f"{k}_spent"]), last[k])
                  for k in ("minerals", "vespene")}
    upgrades = None
    if any("upgrades" in fr for fr in frames):
        upgrades = {}
        for fr in frames:
            for name in fr.get("upgrades", ()):
                upgrades.setdefault(name, fr["t"])
    return {"unspent": unspent, "totals": totals, "upgrades": upgrades}


def resource_rows(res: dict, who: str = "") -> list[tuple[str, str]]:
    old = "not recorded in this export"
    rows = [(f"{who}Unspent minerals / gas at {m} min",
             f"{v[0]} / {v[1]} (sampled at {fmt_time(v[2])})" if v else "no sample that late")
            for m, v in res["unspent"].items()]
    for key, label in (("minerals", "Minerals"), ("vespene", "Gas")):
        t = res["totals"] and res["totals"][key]
        rows.append((f"{who}{label} collected / spent / left",
                     f"{t[0]} / {t[1]} / {t[2]}" if t else old))
    ups = res["upgrades"]
    rows.append((f"{who}Upgrades finished", old if ups is None else (
        ", ".join(f"{n} {fmt_time(t)}" for n, t in sorted(ups.items(), key=lambda x: x[1])) or "none")))
    return rows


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
        "resources": resource_stats(frames),
        "frames": len(frames),
    }


def stats_markdown(meta: dict, stats: dict, opp_extracted: bool = False) -> str:
    c = stats["contact"]
    complete = stats["complete"]
    _, opp = players_of(meta)

    def when(t):
        return fmt_time(t) if t is not None else "not seen"

    rows = [
        ("Replay", meta.get("replay", "")),
        ("Map", meta.get("map_name", "")),
        ("Game version", meta.get("game_version", "")),
        ("Capture", "complete" if complete else "PARTIAL (no valid terminal record)"),
        ("Opponent race", (opp.get("race") or "not recorded").title() if opp.get("race") else "not recorded"),
        ("Opponent difficulty", opp.get("difficulty") or (
            "not applicable (human or bot player)" if opp.get("type") == "Participant"
            else "not recorded")),
        ("Opponent AI build", opp.get("ai_build") or "not recorded"),
        ("Their units", "drawn (same loop as ours)" if stats.get("opponent_units")
         else stats.get("their_note", THEIR_NOT_EXTRACTED)),
        ("Opponent stats", "extracted (replay data, not seen by the bot)" if opp_extracted
         else NO_OPP_CAPTION),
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
    rows += resource_rows(stats["resources"])
    if stats.get("opponent_resources"):
        rows += resource_rows(stats["opponent_resources"], "Opponent: ")
    rows.append(("First enemy unit seen", when(c["any_enemy_t"])))
    army = when(c["enemy_army_t"]) + (f" ({c['enemy_army_type']})" if c["enemy_army_t"] is not None else "")
    rows.append(("First enemy army unit seen", army))
    out = ["| Stat | Value |", "|---|---|"] + [f"| {k} | {v} |" for k, v in rows]
    out += ["", "Enemy contact is the first time our bot observed the enemy (fog of war). The enemy may "
            "have been present earlier."]
    return "\n".join(out) + "\n"


def draw_graph(ax, t, graph: dict, has_opp: bool, fontsize: float = 8) -> None:
    """One two-player graph on ax: ours in the accent, the opponent in the enemy red. A series that is
    missing from the export shows a note instead of a line."""
    ax.set_facecolor(PANEL)
    ours, opp = graph["ours"], graph["opp"]
    if ours is None:
        ax.text(0.5, 0.5, f"ours: {NOT_RECORDED}", transform=ax.transAxes, ha="center", va="center",
                color=MUTED, fontsize=fontsize, family="monospace")
    else:
        ax.plot(t, ours, color=ACCENT, lw=1.6, label="ours")
    if has_opp and opp is None:
        ax.text(0.5, 0.12 if ours is not None else 0.3, f"opponent: {NOT_RECORDED}",
                transform=ax.transAxes, ha="center", va="center", color=ENEMY, fontsize=fontsize,
                family="monospace")
    elif opp is not None:
        ax.plot(t, [float("nan") if v is None else v for v in opp], color=ENEMY, lw=1.6,
                label="opponent")  # a None gap (loops past the opponent's last sample) draws no line
    ax.grid(color=GRID, lw=0.5)
    ax.tick_params(colors=MUTED, labelsize=fontsize, length=2, pad=1)
    for sp in ax.spines.values():
        sp.set_color(AXIS)
    ax.set_xlim(0, max(t) if max(t) > 0 else 1)
    ax.set_ylim(bottom=0)


def draw_stats_chart(meta: dict, frames: list[dict], stats: dict, out: Path,
                     opp_frames: list[dict] | None = None) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t = [fr["t"] / 60 for fr in frames]
    s = [fr["stats"] for fr in frames]
    fig, axes = plt.subplots(3, 2, figsize=(12.8, 9.6), dpi=100, facecolor=BG)
    graphs = {g["id"]: g for g in graph_data(frames, opp_frames)}
    opp = align_opponent(frames, opp_frames) if opp_frames else None
    used_opp = series_values(opp, lambda r: r["food_used"]) if opp else None
    panels = [
        ("Supply used", {"ours": series_values(frames, lambda r: r["food_used"]), "opp": used_opp}),
        ("Workers", graphs["workers"]),
        ("Army supply", graphs["army"]),
        ("Income per min (minerals + gas)", graphs["income"]),
        ("Army value lost", graphs["lost"]),
    ]
    for ax, (title, graph) in zip(axes.flat, panels):
        draw_graph(ax, t, graph, opp_frames is not None, fontsize=8)
        ax.set_title(title.upper(), color=INK, loc="left", fontsize=10, fontweight="bold")
        ax.set_xlabel("Game time, min", color=MUTED, fontsize=9)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=INK, fontsize=8, loc="upper left")
    ax = axes.flat[5]  # banked resources: ours only (the opponent's bank is not drawn)
    ax.set_facecolor(PANEL)
    for label, key, colour in (("minerals", "minerals", S4), ("gas", "vespene", GOOD)):
        ax.plot(t, [r[key] for r in s], color=colour, lw=1.6, label=label)
    ax.set_title("BANKED RESOURCES (OURS)", color=INK, loc="left", fontsize=10, fontweight="bold")
    ax.set_xlabel("Game time, min", color=MUTED, fontsize=9)
    ax.grid(color=GRID, lw=0.6)
    ax.tick_params(colors=MUTED, labelsize=8)
    for sp in ax.spines.values():
        sp.set_color(AXIS)
    ax.legend(facecolor=PANEL, edgecolor=GRID, labelcolor=INK, fontsize=8, loc="upper left")
    ax.set_xlim(0, max(t) if max(t) > 0 else 1)
    ax.set_ylim(bottom=0)
    result = stats["result"] or ("PARTIAL CAPTURE" if not stats["complete"] else "result not available")
    length = fmt_time(stats["length_s"]) + ("" if stats["complete"] else " (captured)")
    fig.suptitle(f"{meta.get('replay', '')}   {meta.get('map_name', '')}   {matchup_text(meta)}   "
                 f"{result}   {length}", color=ACCENT, fontsize=11, x=0.01, ha="left")
    fig.text(0.01, 0.005, OPP_CAPTION if opp_frames else NO_OPP_CAPTION, color=MUTED, fontsize=8,
             family="monospace")
    fig.tight_layout(rect=(0, 0.02, 1, 0.95))
    fig.savefig(out, facecolor=BG)
    plt.close(fig)


def render_video(meta: dict, frames: list[dict], out: Path, seconds_per_frame: float, fps: int,
                 result: str | None = None, opp_frames: list[dict] | None = None,
                 opp_units: bool = False, unit_text_hold: float = UNIT_TEXT_HOLD_S,
                 their_note: str = THEIR_NOT_EXTRACTED) -> int:
    """Draw frames and pipe raw RGB to ffmpeg. Returns the number of video frames written."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np

    opp_al = exact_opponent(frames, opp_frames) if opp_units else None
    if opp_units and opp_al is None:  # fail closed: no same-loop frames, so no unit overlay
        opp_units, their_note = False, THEIR_LOOP_MISMATCH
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
        return ax.scatter([], [], marker=marker, c=[colour], s=1, linewidths=0, zorder=z)

    neutral = layer("s", "#2c3b50", 1)
    geysers = layer("s", "#3f6b5f", 2)
    import matplotlib.colors as mc

    def faded(c):
        return (*mc.to_rgb(c), FADE)

    f_struct = layer("s", faded(ENEMY_STRUCT), 2.5)
    f_unit = layer("o", faded(ENEMY), 2.6)
    e_struct = layer("s", ENEMY_STRUCT, 3)
    s_struct = layer("s", ACCENT, 4)
    e_unit = layer("o", ENEMY, 5)
    s_unit = layer("o", "#8fe8f2", 6)
    head = fig.text(0.012, 0.955, "", color=ACCENT, fontsize=13, fontweight="bold", va="center",
                    family="monospace")
    sub = fig.text(0.012, 0.915, "", color=MUTED, fontsize=10, va="center", family="monospace")
    side = fig.text(0.50, 0.885, "", color=INK, fontsize=8, va="top", family="monospace", linespacing=1.35)
    fig.text(0.50, 0.02, "\n".join(textwrap.fill(x, 38, subsequent_indent="  ")
                                   for x in legend_lines(opp_units)),
             color=MUTED, fontsize=7, family="monospace", va="bottom", linespacing=1.3)
    opp_by_loop = {fr["loop"]: o for fr, o in zip(frames, opp_al)} if opp_al else {}

    # four stacked two-player graphs on the right, sharing the time axis, each with a moving cursor
    gx, gw = 0.69, 0.295
    graphs = graph_data(frames, opp_frames)
    t_min = [fr["t"] / 60 for fr in frames]
    gh, gap, gtop = 0.16, 0.045, 0.885
    cursors = []
    for k, g in enumerate(graphs):
        gy = gtop - (k + 1) * gh - k * gap
        gax = fig.add_axes((gx, gy, gw, gh))
        draw_graph(gax, t_min, g, opp_frames is not None, fontsize=8)
        gax.set_title(g["title"].upper(), color=INK, loc="left", fontsize=8.5, fontweight="bold", pad=3)
        if k < len(graphs) - 1:
            gax.tick_params(labelbottom=False)
        else:
            gax.set_xlabel("game time, min", color=MUTED, fontsize=8, labelpad=1)
        cursors.append(gax.axvline(0, color=INK, lw=1.0, alpha=0.9))
    fig.text(gx, 0.915, "ours", color=ACCENT, fontsize=8.5, family="monospace", va="center")
    fig.text(gx + 0.045, 0.915, "opponent" if opp_frames else "", color=ENEMY, fontsize=8.5,
             family="monospace", va="center")
    fig.text(gx, 0.03, textwrap.fill(OPP_CAPTION if opp_frames else NO_OPP_CAPTION, 54), color=MUTED,
             fontsize=7.5, family="monospace", va="bottom", linespacing=1.4)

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
    header = f"{meta.get('map_name', '')}  {matchup_text(meta)}"
    own_order = unit_order(our_rows(f) for f in frames)
    their_order = unit_order(their_rows(o) for o in opp_al) if opp_al else []
    refresh = text_refresh_flags(len(picked), fps, unit_text_hold)
    lines: list[str] = []
    try:
        for k, fr in enumerate(picked):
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
            theirs = their_rows(opp_by_loop[fr["loop"]]) if opp_units else []
            hidden = unseen_rows(fr, theirs)
            update(f_struct, [u for u in hidden if u[5]])
            update(f_unit, [u for u in hidden if not u[5]])
            update(e_struct, groups["es"])
            update(s_struct, groups["ss"])
            update(e_unit, groups["eu"])
            update(s_unit, groups["su"])
            for c in cursors:
                c.set_xdata([fr["t"] / 60, fr["t"] / 60])
            st = fr["stats"]
            head.set_text(f"{fmt_time(fr['t'])}  {header}")
            sub.set_text(f"supply {st['food_used']}/{st['food_cap']}   workers {st['food_workers']}   "
                         f"army {st['food_army']}   minerals {st['minerals']}   gas {st['vespene']}")
            if refresh[k]:
                lines = list_lines("OUR UNITS", counts, order=own_order)
                ne = len(groups["eu"]) + len(groups["es"])
                if opp_units:
                    lines += [""] + list_lines("THEIR UNITS", Counter(u[1] for u in theirs),
                                               order=their_order)
                else:
                    lines += ["", "THEIR UNITS", their_note]
                lines += ["", f"enemy visible  {ne:>3}"]
                if fr is picked[-1]:
                    lines.append(f"result: {result}")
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
               fps: int = 10, video: bool = True, opponent: Path | None = None,
               page: bool = True, unit_text_hold: float = UNIT_TEXT_HOLD_S) -> dict:
    jsonl = Path(jsonl)
    out_dir = Path(out_dir) if out_dir else jsonl.parent
    meta, frames, end = load_jsonl(jsonl)
    stem = jsonl.stem
    opp_path = Path(opponent) if opponent else jsonl.with_name(f"{stem}.opp.jsonl")
    opp_frames, opp_units, their_note = None, False, THEIR_NOT_EXTRACTED
    if opponent or opp_path.is_file():
        ometa, opp_frames = load_opponent(opp_path, meta)  # abstains before anything is written
        opp_units = has_units(opp_frames, ometa)
        if opp_units and exact_opponent(frames, opp_frames) is None:
            opp_units, their_note = False, THEIR_LOOP_MISMATCH
    out_dir.mkdir(parents=True, exist_ok=True)
    stats = compute_stats(meta, frames, end)
    stats["opponent_stats"] = opp_frames is not None
    stats["opponent_units"] = opp_units
    stats["opponent_resources"] = resource_stats(opp_frames) if opp_frames else None
    stats["their_note"] = their_note
    (out_dir / f"{stem}_stats.md").write_text(stats_markdown(meta, stats, opp_frames is not None),
                                              encoding="utf-8")
    draw_stats_chart(meta, frames, stats, out_dir / f"{stem}_stats.png", opp_frames)
    stats["video_frames"] = render_video(meta, frames, out_dir / f"{stem}.mp4", seconds_per_frame,
                                         fps, stats["result"] or "not available", opp_frames,
                                         opp_units, unit_text_hold, their_note) if video else 0
    if page:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import page as page_mod  # noqa: PLC0415 (kept lazy: page.py needs nothing from this module)

        stats["page"] = page_mod.write_page(out_dir / f"{stem}.html", meta, frames, stats,
                                            matchup_text(meta), graph_data, opp_frames,
                                            OPP_CAPTION if opp_frames else NO_OPP_CAPTION,
                                            opp_units, exact_opponent, legend_lines(opp_units),
                                            their_note,
                                            (unit_order(our_rows(f) for f in frames),
                                             unit_order(their_rows(o) for o in opp_frames)
                                             if opp_units else []), unseen_rows)
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("jsonl", type=Path)
    ap.add_argument("--out-dir", type=Path)
    ap.add_argument("--seconds-per-frame", type=float, default=1.0)
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--no-video", action="store_true")
    ap.add_argument("--no-page", action="store_true", help="skip the interactive <stem>.html page")
    ap.add_argument("--unit-text-hold", type=float, default=UNIT_TEXT_HOLD_S, metavar="SECONDS",
                    help="video seconds between refreshes of the unit lists (default 1.0)")
    ap.add_argument("--opponent", type=Path, help="opponent stats JSONL (default: <stem>.opp.jsonl)")
    a = ap.parse_args()
    try:
        stats = render_all(a.jsonl, a.out_dir, a.seconds_per_frame, a.fps, not a.no_video,
                           a.opponent, not a.no_page, a.unit_text_hold)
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
