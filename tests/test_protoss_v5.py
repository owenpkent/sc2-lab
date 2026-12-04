"""Bot version 5 (change 1) decision helpers and import checks: no StarCraft II needed."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from s2clientprotocol import raw_pb2
from sc2.bot_ai import BotAI
from sc2.data import Race
from sc2.ids.ability_id import AbilityId
from sc2.ids.unit_typeid import UnitTypeId
from sc2.position import Point2
from sc2.unit import Unit
from sc2.units import Units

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


@pytest.fixture
def v5_bot():
    bot = ProtossV5()
    bot.state = SimpleNamespace(game_loop=0)
    bot.race = Race.Protoss
    bot.game_data = SimpleNamespace(units={})
    bot._distances_override_functions(0)
    return bot


def _unit(bot, unit_type, tag, *, progress=1):
    return Unit(raw_pb2.Unit(tag=tag, unit_type=unit_type.value, build_progress=progress), bot)


@pytest.fixture
def expanding_bot(v5_bot):
    bot = v5_bot
    bot.state.game_loop = 4032  # 3:00
    probe = _unit(bot, UnitTypeId.PROBE, 1)
    bot.workers = Units([probe], bot)
    nexus = _unit(bot, UnitTypeId.NEXUS, 2)
    nexus._proto.assigned_harvesters = 16
    bot.townhalls = Units([nexus], bot)
    bot.already_pending = Mock(return_value=0)
    bot.can_afford = lambda _unit_type: bot.minerals >= 400
    bot.get_next_expansion = AsyncMock(return_value=Point2((12, 12)))
    bot.select_build_worker = Mock(return_value=probe)
    bot.build = AsyncMock(return_value=True)
    return bot


def test_on_step_reserves_minerals_until_nexus_is_affordable(expanding_bot):
    bot = expanding_bot
    spending_steps = [
        "train_workers", "build_pylons", "build_gas", "build_infrastructure",
        "research_warpgate", "train_army",
    ]
    for name in spending_steps:
        setattr(bot, name, AsyncMock())
    bot.attack = AsyncMock()

    bot.minerals = 399
    asyncio.run(bot.on_step(1))
    bot.attack.assert_awaited_once()
    bot.get_next_expansion.assert_not_awaited()
    for name in spending_steps:
        getattr(bot, name).assert_not_awaited()

    bot.minerals = 400
    asyncio.run(bot.on_step(2))
    bot.build.assert_awaited_once_with(
        UnitTypeId.NEXUS,
        near=Point2((12, 12)),
        build_worker=bot.workers.first,
        max_distance=10,
        random_alternative=False,
        placement_step=1,
    )
    assert bot.workers.first.tag in bot._step_builders
    for name in spending_steps:
        getattr(bot, name).assert_awaited_once()

    bot.minerals = 399
    bot.already_pending.return_value = 1
    asyncio.run(bot.on_step(3))
    bot.build.assert_awaited_once()
    assert bot.train_army.await_count == 2


@pytest.mark.parametrize("site_available", [True, False])
def test_failed_nexus_attempt_allows_spending_before_retry(expanding_bot, site_available):
    bot = expanding_bot
    bot.minerals = 400
    bot.build.return_value = False
    if not site_available:
        bot.get_next_expansion.return_value = None

    assert not asyncio.run(bot.expand())
    assert not bot._step_builders
    bot.minerals = 399
    bot.state.game_loop += 22  # about one second later
    assert not asyncio.run(bot.expand())
    bot.get_next_expansion.assert_awaited_once()

    bot.state.game_loop += 112  # five more seconds
    assert asyncio.run(bot.expand())
    bot.get_next_expansion.assert_awaited_once()


@pytest.mark.parametrize("has_nexus", [True, False])
def test_nexus_reservation_requires_mineral_harvesting(expanding_bot, has_nexus):
    bot = expanding_bot
    if has_nexus:
        bot.townhalls.first._proto.assigned_harvesters = 0
    else:
        bot.townhalls.clear()
    bot.minerals = 399

    assert not asyncio.run(bot.expand())
    bot.get_next_expansion.assert_not_awaited()


def test_replaces_assimilator_when_all_gateways_have_morphed(v5_bot):
    bot = v5_bot
    nexus = _unit(bot, UnitTypeId.NEXUS, 1)
    gate = _unit(bot, UnitTypeId.WARPGATE, 2)
    geyser = _unit(bot, UnitTypeId.VESPENEGEYSER, 3)
    probe = SimpleNamespace(build_gas=Mock(), stop=Mock())
    bot.townhalls = Units([nexus], bot)
    bot.structures = Units([nexus, gate], bot)
    bot.vespene_geyser = Units([geyser], bot)
    bot.already_pending = Mock(return_value=0)
    bot.can_afford = Mock(return_value=True)
    bot._pick_builder = Mock(return_value=probe)

    asyncio.run(bot.build_gas())

    probe.build_gas.assert_called_once_with(geyser)
    probe.stop.assert_called_once_with(queue=True)


@pytest.mark.parametrize("pending", [0, 1])
def test_rebuilds_cybernetics_core_at_warpgate_cap(v5_bot, pending):
    bot = v5_bot
    nexus = _unit(bot, UnitTypeId.NEXUS, 1)
    pylon = _unit(bot, UnitTypeId.PYLON, 2)
    warpgates = [_unit(bot, UnitTypeId.WARPGATE, tag) for tag in range(3, 6)]
    bot.townhalls = Units([nexus], bot)
    bot.structures = Units([nexus, pylon, *warpgates], bot)
    bot.already_pending = Mock(
        side_effect=lambda unit: pending * (unit == UnitTypeId.CYBERNETICSCORE),
    )
    bot.can_afford = Mock(return_value=True)
    bot._build_with_free_worker = AsyncMock()

    asyncio.run(bot.build_infrastructure())

    if pending:
        bot._build_with_free_worker.assert_not_awaited()
    else:
        bot._build_with_free_worker.assert_awaited_once_with(UnitTypeId.CYBERNETICSCORE, pylon)


def test_warpgate_query_batches_and_falls_back_to_available_zealot(v5_bot):
    bot = v5_bot
    pylon = _unit(bot, UnitTypeId.PYLON, 1)
    warpgates = [_unit(bot, UnitTypeId.WARPGATE, tag) for tag in range(2, 5)]
    zealot_ability = AbilityId.WARPGATETRAIN_ZEALOT
    stalker_ability = AbilityId.WARPGATETRAIN_STALKER
    costs = {UnitTypeId.ZEALOT: 100, UnitTypeId.STALKER: 125}
    placement = Point2((4, 4))
    bot.structures = Units([pylon, *warpgates], bot)
    bot.minerals = 225
    bot.can_afford = lambda unit: bot.minerals >= costs[unit]
    bot.rally_point = lambda: pylon.position
    bot.get_available_abilities = AsyncMock(
        return_value=[[zealot_ability], [stalker_ability, zealot_ability], [zealot_ability]],
    )
    bot.find_placement = AsyncMock(return_value=placement)

    def spend(unit, _placement):
        bot.minerals -= costs[unit]
        return True

    for warpgate in warpgates:
        warpgate.warp_in = Mock(side_effect=spend)

    asyncio.run(bot.warp_in_army())

    bot.get_available_abilities.assert_awaited_once()
    assert [gate.tag for gate in bot.get_available_abilities.await_args.args[0]] == [2, 3, 4]
    warpgates[0].warp_in.assert_called_once_with(UnitTypeId.ZEALOT, placement)
    warpgates[1].warp_in.assert_called_once_with(UnitTypeId.STALKER, placement)
    warpgates[2].warp_in.assert_not_called()
    assert bot.minerals == 0


def test_unfinished_warp_in_does_not_release_a_wave(v5_bot):
    bot = v5_bot
    ready = [_unit(bot, UnitTypeId.ZEALOT, tag) for tag in range(1, 15)]
    warping = _unit(bot, UnitTypeId.ZEALOT, 15, progress=0.5)
    bot.units = Units([*ready, warping], bot)
    bot.rally_point = lambda: Point2((0, 0))
    target = Point2((100, 100))
    bot.attack_target = Mock(return_value=target)
    for unit in bot.units:
        unit.attack = Mock()

    asyncio.run(bot.attack())

    assert not bot._wave_tags
    for unit in bot.units:
        unit.attack.assert_not_called()

    warping._proto.build_progress = 1
    asyncio.run(bot.attack())

    assert bot._wave_tags == bot.units.tags
    for unit in bot.units:
        unit.attack.assert_called_once_with(target)
