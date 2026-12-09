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
from scripts import game_log  # noqa: E402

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
    p.add_argument("--arm", default=None, help="label stored in the game summary")
    p.add_argument("--switch", action="append", default=[], metavar="NAME=on|off",
                   help="v5 only: set one class switch for this game, e.g. UPGRADES=off")
    return p.parse_args(argv)


def parse_switches(texts: list[str], bot_class) -> dict[str, bool]:
    """NAME=on|off pairs for existing boolean class switches, each once; else ValueError."""
    out = {}
    for text in texts:
        name, _, value = text.partition("=")
        if not name.isupper() or not isinstance(getattr(bot_class, name, None), bool):
            raise ValueError(f"{name!r} is not a switch of {bot_class.__name__}")
        if name in out:
            raise ValueError(f"{name} is given twice")
        if value not in ("on", "off"):
            raise ValueError(f"{text!r}: use {name}=on or {name}=off")
        out[name] = value == "on"
    return out


def main(argv: list[str] | None = None) -> None:
    a = parse_args(argv)
    try:
        switches = parse_switches(a.switch, BOTS[a.bot])
    except ValueError as error:
        raise SystemExit(str(error)) from error
    race = Race[a.race.capitalize()]
    diff = next(d for d in Difficulty if d.name.lower() == a.difficulty)
    build = next(b for b in AIBuild if b.name.lower() == a.build)
    replays = ROOT / "replays"
    replays.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    replay = replays / f"{a.map_name}_{a.race}_{a.difficulty}_{stamp}.SC2Replay"
    bot, log = BOTS[a.bot](), game_log.GameLog()
    for name, on in switches.items():
        setattr(bot, name, on)
    game_log.attach(bot, log)
    game = dict(arm=a.arm, seed=a.seed, map=a.map_name, race=a.race, difficulty=a.difficulty,
                build=a.build, bot=a.bot, switches=switches, replay=replay.name)
    try:
        result = run_game(
            maps.get(a.map_name),
            [Bot(Race.Protoss, bot, name="Sc2LabMacro"), Computer(race, diff, build)],
            realtime=a.realtime,
            save_replay_as=str(replay),
            random_seed=a.seed,
        )
    except BaseException as error:
        # A crash still leaves a summary, so a batch table counts the game. A process killed
        # from outside (a timeout) leaves none: batch_summary.py --expect catches that.
        record = log.record(result="Crash", error=repr(error), **game)
        game_log.write(replay.with_suffix(".summary.json"), record)
        print(f"result=Crash replay={replay}")
        raise
    print(f"result={result} replay={replay}")
    record = log.record(result=getattr(result, "name", str(result)), **game)
    game_log.write(replay.with_suffix(".summary.json"), record)
    print(game_log.one_line(record))


if __name__ == "__main__":
    main()
