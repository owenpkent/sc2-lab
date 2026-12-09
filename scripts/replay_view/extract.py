"""Extract a top-down record of a replay to JSONL (runs in WSL with the burnysc2 venv).

Usage: extract.py <replay> <out.jsonl> [--every-loops 11] [--player-id 1] [--stats-only]

--stats-only writes frames without unit rows ("units": []) and sets "stats_only": true in meta. It is for
the opponent pass: extract the same replay with --player-id set to the other player, saved as
<stem>.opp.jsonl beside <stem>.jsonl, and render.py draws that player's curves next to ours.

Route: raw protocol through python-sc2's SC2Process (start the game process, RequestStartReplay with
raw and score interfaces, then repeated RequestStep plus RequestObservation). Needs the game, so it is
not covered by the tests; render.py and the stats code are.

Records: first {"type":"meta"}, then {"type":"frame"} every N loops, last {"type":"end"}.
The meta record carries "schema" (current: 2, enemies filtered to what the player sees).
Unit rows are [alliance, type_name, x, y, radius, is_structure, health_fraction] with alliance
1 self, 2 ally, 3 neutral, 4 enemy (the SC2 API values).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path

STRUCTURE_ATTR = 8  # s2clientprotocol Attribute.Structure
RESULT_NAMES = {1: "Victory", 2: "Defeat", 3: "Tie", 4: "Undecided"}


TERMINAL_LOOP = 4294967295  # SC2's result-only terminal observation carries this unsigned sentinel
VISIBLE = 1  # raw.proto DisplayType.Visible (Snapshot 2, Hidden 3, Placeholder 4)
MAP_VISIBLE = 2  # visibility image: 0 hidden, 1 fogged, 2 visible, 3 FullHidden (not visible)
SCHEMA = 2  # 1 = first export (no marker, hidden enemies kept); 2 = player-visible enemies only
STATUS_ENDED = 5  # sc2api Status.ended
MAX_ENDED_POLLS = 100


def same_file(a: Path, b: Path) -> bool:
    """True when two paths name the same file: identical, resolving to each other, or linked."""
    if Path(os.path.abspath(a)) == Path(os.path.abspath(b)) or Path(a).resolve() == Path(b).resolve():
        return True
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def staging_file(out: Path):
    """Create a unique staging file next to out (exclusive create). Returns (path, text handle)."""
    fd, name = tempfile.mkstemp(prefix=out.name + ".", suffix=".partial", dir=out.parent)
    return Path(name), os.fdopen(fd, "w", encoding="utf-8")


def _vis_lookup(obs):
    """Return f(x, y) -> visibility value from the map_state image, or None when unavailable."""
    try:
        img = obs.raw_data.map_state.visibility
        w, h, bpp, data = img.size.x, img.size.y, img.bits_per_pixel, img.data
    except AttributeError:
        return None
    if not data or w <= 0 or h <= 0 or bpp != 8 or len(data) < w * h:
        return None

    def at(x: float, y: float) -> int:
        xi, yi = int(x), int(y)
        if not (0 <= xi < w and 0 <= yi < h):
            return 0
        return data[yi * w + xi]  # row 0 is the map's y = 0 row (pysc2 flips only when drawing)
    return at


def visible_units(obs):
    """Units the observed player can actually see now. Enemy snapshots and hidden units are dropped
    (display type not Visible, or the unit's map cell not currently visible); own and neutral rows stay."""
    vis = _vis_lookup(obs)
    out = []
    for u in obs.raw_data.units:
        if int(u.alliance) == 4:
            if int(u.display_type) != VISIBLE:
                continue
            if vis is not None and vis(u.pos.x, u.pos.y) != MAP_VISIBLE:
                continue
        out.append(u)
    return out


def type_name(tid: int) -> str:
    from sc2.ids.unit_typeid import UnitTypeId
    try:
        return UnitTypeId(tid).name
    except ValueError:
        return f"UNKNOWN_{tid}"


def unit_row(u, structure_types: set[int]) -> list:
    hp = u.health / u.health_max if u.health_max else 1.0
    return [
        int(u.alliance),
        type_name(u.unit_type),
        round(u.pos.x, 2),
        round(u.pos.y, 2),
        round(u.radius, 2),
        u.unit_type in structure_types,
        round(hp, 2),
    ]


def upgrade_names(obs) -> list[str]:
    """Upgrades the observed player has finished, by name."""
    from sc2.ids.upgrade_id import UpgradeId
    names = []
    for uid in obs.raw_data.player.upgrade_ids:
        try:
            names.append(UpgradeId(uid).name)
        except ValueError:
            names.append(f"UNKNOWN_{uid}")
    return sorted(names)


def frame_record(obs, structure_types: set[int], stats_only: bool = False) -> dict:
    pc = obs.player_common
    sc = obs.score.score_details
    loop = obs.game_loop
    return {
        "type": "frame",
        "loop": loop,
        "t": round(loop / 22.4, 2),
        "units": [] if stats_only else [unit_row(u, structure_types) for u in visible_units(obs)],
        "stats": {
            "minerals": pc.minerals,
            "vespene": pc.vespene,
            "food_used": pc.food_used,
            "food_cap": pc.food_cap,
            "food_workers": pc.food_workers,
            "food_army": pc.food_army,
            "army_count": pc.army_count,
            "idle_workers": pc.idle_worker_count,
            "collection_rate_minerals": sc.collection_rate_minerals,
            "collection_rate_vespene": sc.collection_rate_vespene,
            "lost_army_value": sc.lost_minerals.army + sc.lost_vespene.army,
            "minerals_collected": sc.collected_minerals,
            "vespene_collected": sc.collected_vespene,
            "minerals_spent": sc.spent_minerals,
            "vespene_spent": sc.spent_vespene,
        },
        "upgrades": upgrade_names(obs),
    }


def result_name(player_result) -> str | None:
    """Name of a PlayerResult's result, or None when the field is unset. The protocol is proto2 and
    Victory is the first enum value, so an unset `result` reads back as Victory: check HasField."""
    if player_result is None or not player_result.HasField("result"):
        return None
    return RESULT_NAMES.get(int(player_result.result))


def _enum_name(msg, field: str, enum_type) -> str | None:
    """Enum name of a proto2 field, or None when unset (an unset enum reads back as its first value)."""
    if not msg.HasField(field):
        return None
    return enum_type.Name(int(getattr(msg, field)))


def player_meta(pi) -> dict:
    """Meta entry for one PlayerInfoExtra: id, race, result, type, difficulty, ai_build and name.
    Difficulty and AI build come from the replay header only; a field the header leaves unset is None."""
    from s2clientprotocol import common_pb2 as common_pb
    from s2clientprotocol import sc2api_pb2 as sc_pb

    p = pi.player_info
    return {
        "id": p.player_id,
        "race": common_pb.Race.Name(p.race_actual),
        "result": metadata_result(pi),
        "type": _enum_name(p, "type", sc_pb.PlayerType),
        "difficulty": _enum_name(p, "difficulty", sc_pb.Difficulty),
        "ai_build": _enum_name(p, "ai_build", sc_pb.AIBuild),
        "name": p.player_name if p.HasField("player_name") else None,
    }


def metadata_result(player_info_extra) -> str | None:
    """The replay header's result for one player, or None when the header omits it."""
    if not player_info_extra.HasField("player_result"):
        return None
    return result_name(player_info_extra.player_result)


def observed_result(player_results, player_id: int) -> str | None:
    """Name of the observed player's result in a terminal observation, or None."""
    for pr in player_results:
        if int(pr.player_id) == player_id:
            return result_name(pr)
    return None


async def capture(server, f, every: int, structure_types: set[int], header_loops: int,
                  player_id: int = 1, stats_only: bool = False):
    """Step and record until SC2 reports a player result. Returns
    (frames, last_loop, duration_loops, observed_result).

    Any step or observation error propagates: only a protocol player_result ends the capture. The
    result-only terminal observation (loop sentinel) is not written as a frame; the duration then comes
    from the replay header."""
    from s2clientprotocol import sc2api_pb2 as sc_pb
    last_loop, n, duration, ended_polls, result = 0, 0, None, 0, None
    while True:
        obs_resp = await server._execute(observation=sc_pb.RequestObservation())
        obs = obs_resp.observation.observation
        done = bool(obs_resp.observation.player_result)
        if done:
            result = observed_result(obs_resp.observation.player_result, player_id)
        if obs.game_loop == TERMINAL_LOOP:
            if not done:
                raise RuntimeError("terminal loop sentinel without a player_result")
            duration = header_loops or last_loop
            break
        ended = getattr(obs_resp, "status", None) == STATUS_ENDED
        if not (n and obs.game_loop == last_loop):  # a repeated poll of the same loop is not a new frame
            last_loop = obs.game_loop
            rec = (frame_record(obs, structure_types, stats_only=True) if stats_only
                   else frame_record(obs, structure_types))
            f.write(json.dumps(rec, separators=(",", ":")) + "\n")
            n += 1
        if done:
            duration = last_loop
            break
        if ended:
            # the game has ended but the player result lags: observe again, never step an ended game
            ended_polls += 1
            if ended_polls > MAX_ENDED_POLLS:
                raise RuntimeError("game ended but no player_result arrived")
            continue
        await server._execute(step=sc_pb.RequestStep(count=every))
    return n, last_loop, duration, result


async def extract(replay: Path, out: Path, every: int, player_id: int, stats_only: bool = False) -> None:
    from s2clientprotocol import sc2api_pb2 as sc_pb
    from sc2.main import get_replay_version
    from sc2.sc2process import SC2Process

    if same_file(replay, out):
        raise RuntimeError(f"refusing to write {out}: it is the input replay")
    base_build, data_version = get_replay_version(replay)
    out.parent.mkdir(parents=True, exist_ok=True)
    async with SC2Process(fullscreen=False, base_build=base_build, data_hash=data_version) as server:
        info = (await server._execute(replay_info=sc_pb.RequestReplayInfo(
            replay_path=str(replay), download_data=False))).replay_info
        result = None
        for pi in info.player_info:
            if pi.player_info.player_id == player_id:
                result = metadata_result(pi)
        opts = sc_pb.InterfaceOptions(
            raw=True, score=True, show_cloaked=True, raw_affects_selection=True,
            raw_crop_to_playable_area=False)
        r = await server._execute(start_replay=sc_pb.RequestStartReplay(
            replay_path=str(replay), observed_player_id=player_id, realtime=False, options=opts))
        if r.status != 4 or r.start_replay.HasField("error"):
            raise RuntimeError(f"start_replay failed: {r.start_replay.error} {r.start_replay.error_details}")
        gi = (await server._execute(game_info=sc_pb.RequestGameInfo())).game_info
        data = (await server._execute(data=sc_pb.RequestData(unit_type_id=True))).data
        structure_types = {u.unit_id for u in data.units if STRUCTURE_ATTR in u.attributes}
        pa = gi.start_raw.playable_area
        meta = {
            "type": "meta",
            "schema": SCHEMA,
            "visibility": "player_visible_enemies_only",
            "replay": replay.name,
            "map_name": info.map_name or gi.map_name,
            "map_size": [gi.start_raw.map_size.x, gi.start_raw.map_size.y],
            "playable_area": [pa.p0.x, pa.p0.y, pa.p1.x, pa.p1.y],
            "game_version": info.game_version,
            "base_build": info.base_build,
            "game_duration_loops": info.game_duration_loops,
            "player_id": player_id,
            "every_loops": every,
            "result": result,
            "stats_only": stats_only,
            "players": [player_meta(p) for p in info.player_info],
        }
        # write to a sibling temp file and publish only after the protocol confirmed the end
        tmp, fh = staging_file(out)
        try:
            with fh as f:
                f.write(json.dumps(meta) + "\n")
                n, last_loop, duration, observed = await capture(
                    server, f, every, structure_types, info.game_duration_loops, player_id,
                    stats_only)
                f.write(json.dumps({"type": "end", "loop": duration, "t": round(duration / 22.4, 2),
                                    "last_frame_loop": last_loop, "observed_result": observed, "frames": n,
                                    "truncated": False}) + "\n")
            if same_file(replay, out):
                raise RuntimeError(f"refusing to write {out}: it is the input replay")
            os.replace(tmp, out)
        finally:
            tmp.unlink(missing_ok=True)
    print(f"{replay.name}: {n} frames, last loop {last_loop}, observed result {observed}"
          f" (metadata {result}) -> {out}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("replay", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--every-loops", type=int, default=11)
    ap.add_argument("--player-id", type=int, default=1)
    ap.add_argument("--stats-only", action="store_true",
                    help="write frames without unit rows (the opponent pass)")
    a = ap.parse_args()
    if not a.replay.is_file():
        print(f"abstain: replay not found: {a.replay}", file=sys.stderr)
        return 2
    if not os.environ.get("SC2PATH"):
        print("abstain: SC2PATH is not set", file=sys.stderr)
        return 2
    if same_file(a.replay, a.out):
        print(f"abstain: output path {a.out} is the input replay", file=sys.stderr)
        return 2
    asyncio.run(extract(a.replay.resolve(), a.out, a.every_loops, a.player_id, a.stats_only))
    return 0


if __name__ == "__main__":
    sys.exit(main())
