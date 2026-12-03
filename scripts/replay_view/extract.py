"""Extract a top-down record of a replay to JSONL (runs in WSL with the burnysc2 venv).

Usage: extract.py <replay> <out.jsonl> [--every-loops 11] [--player-id 1]

Route: raw protocol through python-sc2's SC2Process (start the game process, RequestStartReplay with
raw and score interfaces, then repeated RequestStep plus RequestObservation). Needs the game, so it is
not covered by the tests; render.py and the stats code are.

Records: first {"type":"meta"}, then {"type":"frame"} every N loops, last {"type":"end"}.
Unit rows are [alliance, type_name, x, y, radius, is_structure, health_fraction] with alliance
1 self, 2 ally, 3 neutral, 4 enemy (the SC2 API values).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

from s2clientprotocol import common_pb2 as common_pb
from s2clientprotocol import sc2api_pb2 as sc_pb
from sc2.ids.unit_typeid import UnitTypeId
from sc2.main import get_replay_version
from sc2.sc2process import SC2Process

STRUCTURE_ATTR = 8  # s2clientprotocol Attribute.Structure
RESULT_NAMES = {1: "Victory", 2: "Defeat", 3: "Tie", 4: "Undecided"}


def type_name(tid: int) -> str:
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


def frame_record(obs, structure_types: set[int]) -> dict:
    pc = obs.player_common
    sc = obs.score.score_details
    loop = obs.game_loop
    return {
        "type": "frame",
        "loop": loop,
        "t": round(loop / 22.4, 2),
        "units": [unit_row(u, structure_types) for u in obs.raw_data.units],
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
        },
    }


async def extract(replay: Path, out: Path, every: int, player_id: int) -> None:
    base_build, data_version = get_replay_version(replay)
    out.parent.mkdir(parents=True, exist_ok=True)
    async with SC2Process(fullscreen=False, base_build=base_build, data_hash=data_version) as server:
        info = (await server._execute(replay_info=sc_pb.RequestReplayInfo(
            replay_path=str(replay), download_data=False))).replay_info
        result = None
        for pi in info.player_info:
            if pi.player_info.player_id == player_id:
                result = RESULT_NAMES.get(int(pi.player_result.result), str(pi.player_result.result))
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
            "players": [
                {"id": p.player_info.player_id, "race": common_pb.Race.Name(p.player_info.race_actual),
                 "result": RESULT_NAMES.get(int(p.player_result.result))}
                for p in info.player_info
            ],
        }
        last_loop = 0
        n = 0
        with out.open("w", encoding="utf-8") as f:
            f.write(json.dumps(meta) + "\n")
            while True:
                obs_resp = await server._execute(observation=sc_pb.RequestObservation())
                obs = obs_resp.observation.observation
                last_loop = obs.game_loop
                f.write(json.dumps(frame_record(obs, structure_types), separators=(",", ":")) + "\n")
                n += 1
                if obs_resp.observation.player_result:
                    break
                try:
                    await server._execute(step=sc_pb.RequestStep(count=every))
                except Exception as e:  # game over closes the step
                    print(f"step ended: {e}", file=sys.stderr)
                    break
            f.write(json.dumps({"type": "end", "loop": last_loop, "t": round(last_loop / 22.4, 2),
                                "result": result, "frames": n}) + "\n")
    print(f"{replay.name}: {n} frames, last loop {last_loop}, result {result} -> {out}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("replay", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--every-loops", type=int, default=11)
    ap.add_argument("--player-id", type=int, default=1)
    a = ap.parse_args()
    if not a.replay.is_file():
        print(f"abstain: replay not found: {a.replay}", file=sys.stderr)
        return 2
    if not os.environ.get("SC2PATH"):
        print("abstain: SC2PATH is not set", file=sys.stderr)
        return 2
    asyncio.run(extract(a.replay.resolve(), a.out, a.every_loops, a.player_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())
