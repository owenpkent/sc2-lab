"""Import smoke tests: no StarCraft II needed (importing sc2 does not launch the game)."""
from sc2.bot_ai import BotAI

from bots.protoss_macro import ProtossMacroBot


def test_bot_is_botai():
    assert issubclass(ProtossMacroBot, BotAI)
    assert hasattr(ProtossMacroBot, "on_step")


def test_entry_points_import():
    import ladder
    import run

    assert callable(ladder.run_ladder_game)
    assert run.make_bot().ai.__class__ is ProtossMacroBot


def test_run_local_args():
    from scripts import run_local

    a = run_local.parse_args(["--race", "zerg", "--difficulty", "hard"])
    assert a.race == "zerg" and a.difficulty == "hard" and a.map_name == "AcropolisLE"
