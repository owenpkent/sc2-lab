"""Play the macro bot against the built-in Computer and save a replay under replays/.

Example: uv run python scripts/run_local.py --race terran --difficulty medium --map AcropolisLE
Requires StarCraft II installed (see SETUP.md). Never run in CI.
"""
from __future__ import annotations

import argparse
import random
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
from bots.protoss_v5 import ATTACK_MODES, ProtossV5  # noqa: E402

BOTS = {"v4": ProtossMacroBot, "v5": ProtossV5}  # v5 is development only, not evaluated

V5_FLAGS = {
    "defense": "DEFENSE_FILTER",
    "gas": "GAS_BY_NEED",
    "waves": "WAVE_GATE",
    "natural": "EARLY_NATURAL",
    "third": "THIRD_BASE",
    "micro": "MICRO",
    "ball": "BALL",
    "caution": "CAUTION",
    "tech": "TECH",
}
V5_FLAG_NAMES = ",".join(V5_FLAGS)

RACES = ["terran", "zerg", "protoss", "random"]


def parse_v5_flags(text: str) -> dict[str, bool]:
    """Map a comma-separated subset of the V5_FLAGS names ("none": all off) to ProtossV5 attributes.

    Raises ValueError on an unknown name, so a typo never silently runs the wrong variant."""
    names = [name.strip().lower() for name in text.split(",") if name.strip()]
    if not names:
        raise ValueError(f"--v5-flags is empty; use {V5_FLAG_NAMES} or none")
    if "none" in names:
        if names != ["none"]:
            raise ValueError("--v5-flags: 'none' cannot be combined with other names")
        names = []
    unknown = [name for name in names if name not in V5_FLAGS]
    if unknown:
        raise ValueError(f"unknown --v5-flags {unknown}; choose from {sorted(V5_FLAGS)} or none")
    return {attr: name in names for name, attr in V5_FLAGS.items()}


def seed_everything(seed: int | None) -> None:
    """Seed Python's random and NumPy; the game engine seed is passed to run_game separately."""
    if seed is None:
        return
    import numpy

    random.seed(seed)
    numpy.random.seed(seed)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--race", default="random", choices=RACES)
    p.add_argument("--difficulty", default="medium", choices=[d.name.lower() for d in Difficulty])
    p.add_argument("--build", default="randombuild", choices=[b.name.lower() for b in AIBuild])
    p.add_argument("--map", default="AcropolisLE", dest="map_name")
    p.add_argument("--bot", default="v4", choices=sorted(BOTS))
    p.add_argument("--realtime", action="store_true")
    p.add_argument("--seed", type=int, default=None, help="seeds the game, Python random and NumPy")
    p.add_argument(
        "--v5-flags",
        default=None,
        help=(
            f"v5 only: exactly these of {V5_FLAG_NAMES} are on and the rest off (none = all off); "
            "absent = class defaults (defense, gas, waves on; natural, third, micro, ball, "
            "caution, tech off)"
        ),
    )
    p.add_argument(
        "--v5-attack",
        default=None,
        choices=ATTACK_MODES,
        help="v5 only: how attack waves path to the target; absent = the class default (direct)",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    a = parse_args(argv)
    flags = None
    if a.v5_flags is not None:
        if a.bot != "v5":
            raise SystemExit("--v5-flags only applies to --bot v5")
        try:
            flags = parse_v5_flags(a.v5_flags)
        except ValueError as error:
            raise SystemExit(str(error)) from error
    if a.v5_attack is not None and a.bot != "v5":
        raise SystemExit("--v5-attack only applies to --bot v5")
    seed_everything(a.seed)
    race = Race[a.race.capitalize()]
    diff = next(d for d in Difficulty if d.name.lower() == a.difficulty)
    build = next(b for b in AIBuild if b.name.lower() == a.build)
    replays = ROOT / "replays"
    replays.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    replay = replays / f"{a.map_name}_{a.race}_{a.difficulty}_{stamp}.SC2Replay"
    bot = BOTS[a.bot]()
    for attr, on in (flags or {}).items():
        setattr(bot, attr, on)  # on the instance, so one process can play differently set games
    if a.v5_attack is not None:
        bot.ATTACK_PATHS = a.v5_attack
    result = run_game(
        maps.get(a.map_name),
        [Bot(Race.Protoss, bot, name="Sc2LabMacro"), Computer(race, diff, build)],
        realtime=a.realtime,
        save_replay_as=str(replay),
        random_seed=a.seed,
    )
    print(f"result={result} replay={replay}")


if __name__ == "__main__":
    main()
