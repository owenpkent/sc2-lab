"""Play the macro bot against the built-in Computer and save a replay under replays/.

Example: uv run python scripts/run_local.py --race terran --difficulty medium --map AcropolisLE
Requires StarCraft II installed (see SETUP.md). Never run in CI.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sc2 import maps  # noqa: E402
from sc2.data import AIBuild, Difficulty, Race  # noqa: E402
from sc2.main import run_game  # noqa: E402
from sc2.player import Bot, Computer  # noqa: E402

from bots.protoss_macro import ProtossMacroBot  # noqa: E402
from bots.protoss_v5 import ProtossV5  # noqa: E402

BOTS = {"v4": ProtossMacroBot, "v5": ProtossV5}  # v5 is development only, not evaluated

RACES = ["terran", "zerg", "protoss", "random"]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--race", default="random", choices=RACES)
    p.add_argument("--difficulty", default="medium", choices=[d.name.lower() for d in Difficulty])
    p.add_argument("--build", default="randombuild", choices=[b.name.lower() for b in AIBuild])
    p.add_argument("--map", default="AcropolisLE", dest="map_name")
    p.add_argument("--bot", default="v4", choices=sorted(BOTS))
    p.add_argument("--realtime", action="store_true")
    p.add_argument("--seed", type=int, default=None)
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    a = parse_args(argv)
    race = Race[a.race.capitalize()]
    diff = next(d for d in Difficulty if d.name.lower() == a.difficulty)
    build = next(b for b in AIBuild if b.name.lower() == a.build)
    replays = ROOT / "replays"
    replays.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    replay = replays / f"{a.map_name}_{a.race}_{a.difficulty}_{stamp}.SC2Replay"
    result = run_game(
        maps.get(a.map_name),
        [Bot(Race.Protoss, BOTS[a.bot](), name="Sc2LabMacro"), Computer(race, diff, build)],
        realtime=a.realtime,
        save_replay_as=str(replay),
        random_seed=a.seed,
    )
    print(f"result={result} replay={replay}")


if __name__ == "__main__":
    main()
