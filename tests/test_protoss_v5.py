"""Bot version 5 (change 1) decision helpers and import checks: no StarCraft II needed."""
import asyncio
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sc2.bot_ai import BotAI
from sc2.ids.unit_typeid import UnitTypeId

from bots import helpers
from bots.protoss_v5 import ProtossV5


def test_bot_imports():
    assert issubclass(ProtossV5, BotAI)
    assert hasattr(ProtossV5, "on_step")


@pytest.mark.parametrize("townhalls,want", [(0, 0), (1, 22), (2, 44), (3, 44)])
def test_worker_target(townhalls, want):
    assert helpers.worker_target(townhalls) == want


@pytest.mark.parametrize("supply_workers,pending,orders", [(43, 0, 1), (43, 1, 0), (42, 0, 2)])
def test_train_workers_counts_gas_workers_and_new_orders(supply_workers, pending, orders):
    nexuses = [SimpleNamespace(train=Mock(return_value=True)) for _ in range(2)]
    bot = SimpleNamespace(
        base_count=lambda: 2,
        supply_workers=supply_workers,
        workers=SimpleNamespace(amount=supply_workers - 2),
        already_pending=Mock(return_value=pending),
        townhalls=SimpleNamespace(ready=SimpleNamespace(idle=nexuses)),
        can_afford=lambda _: True,
    )

    asyncio.run(ProtossV5.train_workers(bot))

    bot.already_pending.assert_called_once_with(UnitTypeId.PROBE)
    for nexus in nexuses[:orders]:
        nexus.train.assert_called_once_with(UnitTypeId.PROBE)
    for nexus in nexuses[orders:]:
        nexus.train.assert_not_called()


@pytest.mark.parametrize("townhalls,want", [(0, 3), (1, 3), (2, 8), (3, 8)])
def test_gateway_cap(townhalls, want):
    assert helpers.gateway_cap(townhalls) == want


def test_should_expand_by_time_or_minerals():
    assert not helpers.should_expand(120, 300, 1, 0)
    assert helpers.should_expand(180, 100, 1, 0)
    assert helpers.should_expand(100, 400, 1, 0)


def test_should_expand_never_beyond_two_bases():
    assert not helpers.should_expand(600, 2000, 2, 0)
    assert not helpers.should_expand(600, 2000, 1, 1)


@pytest.mark.parametrize("townhalls,want", [(0, 0), (1, 2), (2, 4)])
def test_gas_target(townhalls, want):
    assert helpers.gas_target(townhalls) == want


@pytest.mark.parametrize(
    ("wave_sent", "seconds", "switch", "tries"),
    [(False, 300, True, False), (True, 300, True, True), (False, 420, True, True),
     (False, 300, False, True)],
)
def test_late_natural_holds_the_nexus_until_the_first_wave(wave_sent, seconds, switch, tries):
    affordable = Mock(return_value=False)
    bot = SimpleNamespace(
        LATE_NATURAL=switch, _first_wave_sent=wave_sent, time=seconds, minerals=400,
        _next_expansion_attempt=0.0, workers=[1], base_count=lambda: 1,
        already_pending=lambda _: 0, can_afford=affordable, townhalls=SimpleNamespace(ready=[1]),
    )
    asyncio.run(ProtossV5.expand(bot))
    assert affordable.called is tries


class _Halls(list):
    amount = property(len)


@pytest.mark.parametrize(
    ("sent", "supply", "dead"), [(False, 0, False), (True, 10, False), (True, 8, True)]
)
def test_first_wave_counts_as_dead_below_ten_supply(sent, supply, dead):
    bot = SimpleNamespace(_first_wave_sent=sent, _first_wave_dead=False)
    ProtossV5._note_first_wave(bot, supply)
    assert bot._first_wave_dead is dead


def _saver(**changes):
    state = dict(SAVE_FOR_NATURAL=True, _first_wave_dead=True, _natural_taken=False,
                 _saving_since=None, time=350.0, townhalls=_Halls([1]), workers=[1])
    return SimpleNamespace(**{**state, **changes})


def test_saving_for_natural_starts_when_the_wave_is_dead_and_gives_up():
    bot = _saver()
    assert ProtossV5._saving_for_natural(bot)
    bot.time = 439.0
    assert ProtossV5._saving_for_natural(bot)
    bot.time = 440.0
    assert not ProtossV5._saving_for_natural(bot)


@pytest.mark.parametrize(
    "changes",
    [{"SAVE_FOR_NATURAL": False}, {"_first_wave_dead": False}, {"workers": []},
     {"townhalls": _Halls()}, {"townhalls": _Halls([1, 2])}],
)
def test_saving_for_natural_off(changes):
    assert not ProtossV5._saving_for_natural(_saver(**changes))


def test_saving_for_natural_happens_once():
    bot = _saver(townhalls=_Halls([1, 2]))
    ProtossV5._saving_for_natural(bot)
    bot.townhalls = _Halls([1])  # the natural was destroyed
    assert not ProtossV5._saving_for_natural(bot)
