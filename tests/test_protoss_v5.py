"""Offline decision tests for bot version 5."""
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
    bot.enemy_units = Units([], bot)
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


def test_second_assimilator_waits_for_a_ready_natural(v5_bot):
    bot = v5_bot
    main = _unit(bot, UnitTypeId.NEXUS, 1)
    natural = _unit(bot, UnitTypeId.NEXUS, 2, progress=0.5)
    natural._proto.pos.x = 25
    gateway = _unit(bot, UnitTypeId.GATEWAY, 3)
    assimilator = _unit(bot, UnitTypeId.ASSIMILATOR, 4)
    free_geyser = _unit(bot, UnitTypeId.VESPENEGEYSER, 5)
    free_geyser._proto.pos.x = 5
    probe = SimpleNamespace(build_gas=Mock(), stop=Mock())
    bot.townhalls = Units([main, natural], bot)
    bot.structures = Units([main, natural, gateway, assimilator], bot)
    bot.gas_buildings = Units([assimilator], bot)
    bot.vespene_geyser = Units([free_geyser], bot)
    bot.already_pending = Mock(return_value=0)
    bot.can_afford = Mock(return_value=True)
    bot._pick_builder = Mock(return_value=probe)

    asyncio.run(bot.build_gas())

    bot._pick_builder.assert_not_called()
    natural._proto.build_progress = 1

    asyncio.run(bot.build_gas())

    probe.build_gas.assert_called_once_with(free_geyser)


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


def test_ready_units_defend_natural_while_nexus_is_under_construction(v5_bot):
    bot = v5_bot
    bot.game_info = SimpleNamespace(
        player_start_location=Point2((0, 0)),
        map_center=Point2((50, 0)),
        start_locations=[Point2((100, 0))],
    )
    main = _unit(bot, UnitTypeId.NEXUS, 1)
    natural = _unit(bot, UnitTypeId.NEXUS, 2, progress=0.5)
    natural._proto.pos.x = 25
    bot.townhalls = Units([main, natural], bot)
    marine = _unit(bot, UnitTypeId.MARINE, 3)
    marine._proto.pos.x = 35
    marine.can_attack_ground = True
    scv = _unit(bot, UnitTypeId.SCV, 4)
    scv._proto.pos.x = 5
    scv.can_attack_ground = True
    bot.enemy_units = Units([marine, scv], bot)

    ready = _unit(bot, UnitTypeId.ZEALOT, 5)
    warping = _unit(bot, UnitTypeId.STALKER, 6, progress=0.5)
    bot.units = Units([ready, warping], bot)
    for unit in bot.units:
        unit.attack = Mock()
    bot._wave_tags = {ready.tag}
    bot.expand = AsyncMock(return_value=True)
    for action in (
        "train_workers", "build_pylons", "build_gas", "build_infrastructure",
        "research_warpgate", "train_army",
    ):
        setattr(bot, action, AsyncMock())

    asyncio.run(bot.on_step(1))

    assert bot._defense_base is natural
    bot.expand.assert_not_awaited()
    bot.train_army.assert_awaited_once()
    ready.attack.assert_called_once_with(Point2((19, 0)))
    warping.attack.assert_not_called()
    assert not bot._wave_tags


@pytest.mark.parametrize("losses,retreat", [(3, False), (4, True)])
def test_attack_wave_retreats_after_losing_quarter_of_deployed_units(v5_bot, losses, retreat):
    bot = v5_bot
    rally = Point2((0, 0))
    target = Point2((100, 100))
    wave = [_unit(bot, UnitTypeId.ZEALOT, tag) for tag in range(1, 17)]
    bot.units = Units(wave, bot)
    bot.rally_point = lambda: rally
    bot.attack_target = Mock(return_value=target)
    for unit in wave:
        unit.attack = Mock()
        unit.move = Mock()

    asyncio.run(bot.attack())

    assert bot._wave_tags == bot.units.tags
    assert bot._wave_peak == 16
    for unit in wave:
        unit.attack.assert_called_once_with(target)
        unit.attack.reset_mock()

    survivors = wave[losses:]
    bot.units = Units(survivors, bot)
    asyncio.run(bot.attack())

    if retreat:
        assert not bot._wave_tags
        assert bot._wave_peak == 0
        for unit in survivors:
            unit.move.assert_called_once_with(rally)
            unit.attack.assert_not_called()
    else:
        assert bot._wave_tags == bot.units.tags
        assert bot._wave_peak == 16
        for unit in survivors:
            unit.move.assert_not_called()
            unit.attack.assert_called_once_with(target)


def _retreated_survivors(bot, rally, target, count=15):
    """A 20-Zealot wave loses five units and retreats; return the survivors, all near the rally."""
    wave = [_unit(bot, UnitTypeId.ZEALOT, tag) for tag in range(1, 21)]
    for unit in wave:
        unit.attack = Mock()
        unit.move = Mock()
    bot.units = Units(wave, bot)
    bot.rally_point = lambda: rally
    bot.attack_target = Mock(return_value=target)
    asyncio.run(bot.attack())
    assert bot._wave_peak == 20
    survivors = wave[20 - count:]
    for unit in survivors:
        unit.attack.reset_mock()
        unit.move.reset_mock()
        unit._proto.pos.x = 8  # within HOME_RADIUS (20) but beyond RALLY_SLACK (5)
        unit._proto.orders.add(ability_id=AbilityId.MOVE_MOVE.value)  # still moving: not idle
    bot.units = Units(survivors, bot)
    asyncio.run(bot.attack())
    assert not bot._wave_tags
    assert bot._retreat_tags == {unit.tag for unit in survivors}
    for unit in survivors:
        unit.move.assert_called_once_with(rally)
        unit.attack.reset_mock()
        unit.move.reset_mock()
    return survivors


def test_retreating_units_do_not_relaunch_until_regrouped(v5_bot):
    bot = v5_bot
    rally = Point2((0, 0))
    target = Point2((100, 100))
    survivors = _retreated_survivors(bot, rally, target)  # 30 supply, inside HOME_RADIUS

    asyncio.run(bot.attack())  # still moving, 8 from the rally
    assert not bot._wave_tags
    for unit in survivors:
        unit.attack.assert_not_called()

    for unit in survivors:
        unit._proto.pos.x = 3  # within RALLY_SLACK
    asyncio.run(bot.attack())
    assert not bot._retreat_tags
    assert bot._wave_tags == {unit.tag for unit in survivors}
    for unit in survivors:
        unit.attack.assert_called_once_with(target)


def test_idle_retreating_units_within_home_radius_count_again(v5_bot):
    bot = v5_bot
    rally = Point2((0, 0))
    target = Point2((100, 100))
    survivors = _retreated_survivors(bot, rally, target)

    for unit in survivors:
        del unit._proto.orders[:]  # idle at 8, e.g. blocked from a crowded rally point
    asyncio.run(bot.attack())

    assert not bot._retreat_tags
    for unit in survivors:
        unit.attack.assert_called_once_with(target)


def test_idle_retreating_units_beyond_home_radius_are_sent_back(v5_bot):
    bot = v5_bot
    rally = Point2((0, 0))
    survivors = _retreated_survivors(bot, rally, Point2((100, 100)))

    for unit in survivors:
        unit._proto.pos.x = 30
        del unit._proto.orders[:]
    asyncio.run(bot.attack())

    assert bot._retreat_tags == {unit.tag for unit in survivors}
    for unit in survivors:
        unit.move.assert_called_once_with(rally)
        unit.attack.assert_not_called()


def test_defense_clears_the_retreat_set(v5_bot):
    bot = v5_bot
    survivors = _retreated_survivors(bot, Point2((0, 0)), Point2((100, 100)))
    bot._defense_base = object()

    asyncio.run(bot.attack())

    assert not bot._retreat_tags
    for unit in survivors:
        unit.attack.assert_called_once_with(Point2((0, 0)))
