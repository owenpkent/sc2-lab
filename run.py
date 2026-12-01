"""AI Arena entry point. Ladder: run.py --LadderServer ...; otherwise a local game."""
from __future__ import annotations

import sys

from sc2 import maps
from sc2.data import Difficulty, Race
from sc2.main import run_game
from sc2.player import Bot, Computer

from bots.protoss_macro import ProtossMacroBot
from ladder import run_ladder_game


def make_bot() -> Bot:
    return Bot(Race.Protoss, ProtossMacroBot(), name="Sc2LabMacro")


def main() -> None:
    bot = make_bot()
    if "--LadderServer" in sys.argv:
        print("Starting ladder game...")
        result, opponent_id = run_ladder_game(bot)
        print(result, "against opponent", opponent_id)
    else:
        print("Starting local game...")
        run_game(
            maps.get("AcropolisLE"),
            [bot, Computer(Race.Terran, Difficulty.Medium)],
            realtime=False,
        )


if __name__ == "__main__":
    main()
