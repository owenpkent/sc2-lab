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
        THIRD_BASE=False,
        supply_workers=supply_workers,
        workers=SimpleNamespace(amount=supply_workers - 2),
        already_pending=Mock(return_value=pending),
        townhalls=SimpleNamespace(amount=2, ready=SimpleNamespace(idle=nexuses)),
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


def _unit(bot, unit_type, tag, *, progress=1, snapshot=False):
    display = raw_pb2.Snapshot if snapshot else raw_pb2.Visible
    proto = raw_pb2.Unit(
        tag=tag, unit_type=unit_type.value, build_progress=progress, display_type=display
    )
    return Unit(proto, bot, base_build=90000)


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
    bot.DEFENSE_FILTER = False  # this test pins the unfiltered behaviour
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


# Combat fixes: DEFENSE_FILTER, GAS_BY_NEED, WAVE_GATE and the runner's --v5-flags.


@pytest.fixture
def combat_bot(v5_bot):
    """Two Nexuses; enemy units are added per test. Unit supply: Banshee 3, Marine 1, others 2."""
    bot = v5_bot
    bot.game_info = SimpleNamespace(
        player_start_location=Point2((0, 0)),
        map_center=Point2((50, 0)),
        start_locations=[Point2((100, 0))],
    )
    main = _unit(bot, UnitTypeId.NEXUS, 1)
    natural = _unit(bot, UnitTypeId.NEXUS, 2)
    natural._proto.pos.x = 25
    bot.townhalls = Units([main, natural], bot)
    supply = {UnitTypeId.BANSHEE: 3, UnitTypeId.MARINE: 1}
    bot._unit_supply = lambda unit: supply.get(unit.type_id, 2)
    return bot


def _enemy(bot, unit_type, tag, x=30, *, flying=False, cloaked=False):
    unit = _unit(bot, unit_type, tag)
    unit._proto.pos.x = x
    unit._proto.is_flying = flying
    if cloaked:
        unit._proto.cloak = raw_pb2.Cloaked
    unit.can_attack_ground = True
    return unit


def _army(bot, kinds):
    units = [_unit(bot, kind, tag) for tag, kind in enumerate(kinds, start=10)]
    for unit in units:
        unit.attack = Mock()
        unit.move = Mock()
    bot.units = Units(units, bot)
    return units


def _run_attack(bot):
    bot._defense_base = bot._find_defense_base()
    bot.rally_point = lambda: Point2((19, 0)) if bot._defense_base is not None else Point2((50, 0))
    bot._rally_for = lambda base: Point2((50, 0))
    bot.attack_target = Mock(return_value=Point2((100, 0)))
    asyncio.run(bot.attack())


def test_air_threat_without_stalkers_is_ignored(combat_bot):
    bot = combat_bot
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.BANSHEE, 5, flying=True)], bot)
    zealots = _army(bot, [UnitTypeId.ZEALOT] * 3)
    bot._wave_tags = {zealots[0].tag}
    bot._wave_peak = 1

    _run_attack(bot)

    assert bot._defense_base is None
    assert bot._wave_tags == {zealots[0].tag}
    assert bot._wave_peak == 1
    for unit in zealots:
        assert Point2((19, 0)) not in [c.args[0] for c in unit.attack.call_args_list]


def test_air_threat_with_stalkers_only_stalkers_defend(combat_bot):
    bot = combat_bot
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.BANSHEE, 5, flying=True)], bot)
    zealot, stalker = _army(bot, [UnitTypeId.ZEALOT, UnitTypeId.STALKER])

    _run_attack(bot)

    assert bot._defense_base is not None
    stalker.attack.assert_called_once_with(Point2((19, 0)))
    zealot.attack.assert_not_called()
    zealot.move.assert_called_once_with(Point2((50, 0)))  # carries on to the normal rally


def test_cloaked_threat_is_ignored(combat_bot):
    bot = combat_bot
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.BANSHEE, 5, cloaked=True)], bot)
    _army(bot, [UnitTypeId.ZEALOT])

    assert bot._find_defense_base() is None


def test_small_ground_threat_leaves_deployed_wave_alone(combat_bot):
    bot = combat_bot
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.MARINE, 5)], bot)  # 1 supply
    wave, home = _army(bot, [UnitTypeId.ZEALOT, UnitTypeId.ZEALOT])
    bot._wave_tags = {wave.tag}
    bot._wave_peak = 1

    _run_attack(bot)

    home.attack.assert_called_once_with(Point2((19, 0)))
    assert bot._wave_tags == {wave.tag}
    assert bot._wave_peak == 1
    assert Point2((19, 0)) not in [c.args[0] for c in wave.attack.call_args_list]


def test_major_ground_threat_recalls_the_wave(combat_bot):
    bot = combat_bot
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.STALKER, tag) for tag in range(5, 9)], bot)  # 8
    wave, home = _army(bot, [UnitTypeId.ZEALOT, UnitTypeId.ZEALOT])
    bot._wave_tags = {wave.tag}
    bot._wave_peak = 1

    _run_attack(bot)

    wave.attack.assert_called_once_with(Point2((19, 0)))
    home.attack.assert_called_once_with(Point2((19, 0)))
    assert not bot._wave_tags
    assert bot._wave_peak == 0


def test_major_threat_at_the_natural_beats_a_harasser_at_the_main(combat_bot):
    bot = combat_bot
    harasser = _enemy(bot, UnitTypeId.MARINE, 5, x=5)  # main: 1 supply
    pack = [_enemy(bot, UnitTypeId.MARINE, tag, x=35) for tag in range(6, 14)]  # natural: 8
    bot.enemy_units = Units([harasser, *pack], bot)
    zealots = _army(bot, [UnitTypeId.ZEALOT] * 15)
    bot._wave_tags = {unit.tag for unit in zealots}
    bot._wave_peak = 15

    _run_attack(bot)

    assert bot._defense_base.tag == 2
    assert not bot._wave_tags
    for unit in zealots:
        unit.attack.assert_called_once_with(Point2((19, 0)))


def test_defense_filter_off_keeps_the_base_closest_to_the_start(combat_bot):
    bot = combat_bot
    bot.DEFENSE_FILTER = False
    harasser = _enemy(bot, UnitTypeId.MARINE, 5, x=5)
    pack = [_enemy(bot, UnitTypeId.MARINE, tag, x=35) for tag in range(6, 14)]
    bot.enemy_units = Units([harasser, *pack], bot)

    assert bot._find_defense_base().tag == 1


def test_air_defense_keeps_the_wave_peak_so_casualties_still_retreat(combat_bot):
    bot = combat_bot
    banshees = [_enemy(bot, UnitTypeId.BANSHEE, tag, flying=True) for tag in (5, 6, 7)]  # 9 supply
    bot.enemy_units = Units(banshees, bot)
    stalker = _unit(bot, UnitTypeId.STALKER, 99)
    zealots = [_unit(bot, UnitTypeId.ZEALOT, tag) for tag in range(100, 120)]
    for unit in (stalker, *zealots):
        unit.attack = Mock()
        unit.move = Mock()
    bot._wave_tags = {unit.tag for unit in zealots}
    bot._wave_peak = 20

    for alive in (20, 17, 14):
        bot.units = Units([stalker, *zealots[:alive]], bot)
        _run_attack(bot)

    assert bot._wave_peak == 0  # the retreat reset it
    assert bot._retreat_tags == {unit.tag for unit in zealots[:14]}
    for unit in zealots[:14]:
        unit.move.assert_called_with(Point2((50, 0)))
    assert not bot._wave_tags


def test_defense_filter_off_reproduces_old_behaviour(combat_bot):
    bot = combat_bot
    bot.DEFENSE_FILTER = False
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.BANSHEE, 5, flying=True)], bot)
    wave, home = _army(bot, [UnitTypeId.ZEALOT, UnitTypeId.ZEALOT])
    bot._wave_tags = {wave.tag}
    bot._wave_peak = 1

    _run_attack(bot)

    assert bot._defense_base is not None
    wave.attack.assert_called_once_with(Point2((19, 0)))
    home.attack.assert_called_once_with(Point2((19, 0)))
    assert not bot._wave_tags


def test_major_threat_arithmetic():
    assert not helpers.is_major_threat([2, 2, 3])
    assert helpers.is_major_threat([2, 2, 2, 2])
    assert not helpers.is_major_threat([])


@pytest.mark.parametrize(
    "townhalls,buildings,gas,minerals,want",
    [
        (1, 0, 0, 0, 2),  # one base: gas_target (build_gas applies its opening cap of 1)
        (2, 2, 500, 0, 2),  # two bases, not short
        (2, 2, 50, 300, 2),  # low gas but minerals are low too
        (2, 2, 50, 500, 3),  # short of gas: one more
        (2, 4, 50, 500, 4),  # never above gas_target
        (2, 4, 500, 500, 2),  # not short: back to the base target
    ],
)
def test_gas_by_need_target(townhalls, buildings, gas, minerals, want):
    assert helpers.gas_by_need_target(townhalls, buildings, gas, minerals) == want


@pytest.mark.parametrize("by_need,want_build", [(True, False), (False, True)])
def test_build_gas_uses_need_rule_on_two_bases(v5_bot, by_need, want_build):
    bot = v5_bot
    bot.GAS_BY_NEED = by_need
    main = _unit(bot, UnitTypeId.NEXUS, 1)
    natural = _unit(bot, UnitTypeId.NEXUS, 2)
    natural._proto.pos.x = 25
    gateway = _unit(bot, UnitTypeId.GATEWAY, 3)
    assimilators = [_unit(bot, UnitTypeId.ASSIMILATOR, tag) for tag in (4, 5)]
    geyser = _unit(bot, UnitTypeId.VESPENEGEYSER, 6)
    geyser._proto.pos.x = 5
    probe = SimpleNamespace(build_gas=Mock(), stop=Mock())
    bot.townhalls = Units([main, natural], bot)
    bot.structures = Units([main, natural, gateway, *assimilators], bot)
    bot.gas_buildings = Units(assimilators, bot)
    bot.vespene_geyser = Units([geyser], bot)
    bot.vespene = 500
    bot.minerals = 300
    bot.already_pending = Mock(return_value=0)
    bot.can_afford = Mock(return_value=True)
    bot._pick_builder = Mock(return_value=probe)

    asyncio.run(bot.build_gas())

    assert probe.build_gas.called == want_build


def test_wave_threshold_rises_with_remembered_enemy_and_is_capped():
    assert helpers.wave_threshold(30, 0) == 30
    assert helpers.wave_threshold(30, 20) == 30  # 24 is below the base threshold
    assert helpers.wave_threshold(30, 40) == pytest.approx(48)
    assert helpers.wave_threshold(30, 100) == 70


def test_remembered_enemy_supply_ages_out_after_120_seconds():
    sightings = [(0.0, 40), (100.0, 10)]
    assert helpers.remembered_enemy_supply(sightings, 120.0) == 40
    assert helpers.remembered_enemy_supply(sightings, 120.1) == 10
    assert helpers.remembered_enemy_supply(sightings, 220.1) == 0


@pytest.mark.parametrize("gate,launches", [(True, False), (False, True)])
def test_remembered_enemy_delays_the_wave(v5_bot, gate, launches):
    bot = v5_bot
    bot.WAVE_GATE = gate
    zealots = [_unit(bot, UnitTypeId.ZEALOT, tag) for tag in range(1, 17)]  # 32 supply
    for unit in zealots:
        unit.attack = Mock()
    bot.units = Units(zealots, bot)
    bot.rally_point = lambda: Point2((0, 0))
    bot.attack_target = Mock(return_value=Point2((100, 100)))
    bot._enemy_sightings = [(0.0, 40)]  # wants 48 supply; the game clock is at 0 seconds

    asyncio.run(bot.attack())

    assert bool(bot._wave_tags) == launches


def test_enemy_memory_records_peak_and_forgets(v5_bot):
    bot = v5_bot
    bot._unit_supply = lambda unit: 2
    marines = [_unit(bot, UnitTypeId.MARINE, tag) for tag in (1, 2, 3)]
    scv = _unit(bot, UnitTypeId.SCV, 4)
    bot.enemy_units = Units([*marines, scv], bot)
    bot._observe_enemy_army()
    assert bot._enemy_sightings == [(0.0, 6)]

    bot.enemy_units = Units([], bot)
    bot.state.game_loop = int(121 * 22.4)
    bot._observe_enemy_army()
    assert bot._enemy_sightings == []


def test_fog_snapshots_do_not_refresh_the_enemy_sighting(v5_bot):
    bot = v5_bot
    bot._unit_supply = lambda unit: 2
    bot._enemy_sightings = [(0.0, 40)]
    bot.state.game_loop = int(121 * 22.4)  # the real sighting is just past 120 seconds
    bot.enemy_units = Units(
        [_unit(bot, UnitTypeId.STALKER, tag, snapshot=True) for tag in range(1, 21)], bot
    )

    bot._observe_enemy_army()

    assert bot._enemy_sightings == []
    remembered = helpers.remembered_enemy_supply(bot._enemy_sightings, bot.time)
    assert helpers.wave_threshold(48 - 18, remembered) == 48 - 18


def test_v5_flags_parsing_and_refusal():
    from scripts import run_local

    assert run_local.parse_v5_flags("defense,gas,waves") == {
        "DEFENSE_FILTER": True, "GAS_BY_NEED": True, "WAVE_GATE": True,
        "EARLY_NATURAL": False, "THIRD_BASE": False, "MICRO": False,
        "BALL": False, "CAUTION": False, "TECH": False,
    }
    assert run_local.parse_v5_flags("gas") == {
        "DEFENSE_FILTER": False, "GAS_BY_NEED": True, "WAVE_GATE": False,
        "EARLY_NATURAL": False, "THIRD_BASE": False, "MICRO": False,
        "BALL": False, "CAUTION": False, "TECH": False,
    }
    assert run_local.parse_v5_flags("natural,third") == {
        "DEFENSE_FILTER": False, "GAS_BY_NEED": False, "WAVE_GATE": False,
        "EARLY_NATURAL": True, "THIRD_BASE": True, "MICRO": False,
        "BALL": False, "CAUTION": False, "TECH": False,
    }
    assert run_local.parse_v5_flags("micro")["MICRO"] is True
    wave_flags = run_local.parse_v5_flags("ball,caution,tech")
    assert (wave_flags["BALL"], wave_flags["CAUTION"], wave_flags["TECH"]) == (True,) * 3
    assert not wave_flags["DEFENSE_FILTER"]
    assert not any(run_local.parse_v5_flags("none").values())
    for bad in ("defence", "defense,none", "", "gas,bogus", "natural,thirds", "none,third"):
        with pytest.raises(ValueError):
            run_local.parse_v5_flags(bad)


def test_runner_flags_set_attributes_and_seed_everything(monkeypatch):
    import random

    import numpy

    from scripts import run_local

    monkeypatch.setattr(run_local, "run_game", Mock(return_value="Victory"))
    monkeypatch.setattr(run_local.maps, "get", Mock(return_value="map"))

    run_local.main(["--bot", "v5", "--v5-flags", "gas,natural", "--seed", "7"])

    bot = run_local.run_game.call_args.args[1][0].ai
    flags = (bot.DEFENSE_FILTER, bot.GAS_BY_NEED, bot.WAVE_GATE, bot.EARLY_NATURAL,
             bot.THIRD_BASE, bot.MICRO, bot.BALL, bot.CAUTION, bot.TECH)
    assert flags == (False, True, False, True, False, False, False, False, False)
    defaults = (ProtossV5.DEFENSE_FILTER, ProtossV5.GAS_BY_NEED, ProtossV5.WAVE_GATE,
                ProtossV5.EARLY_NATURAL, ProtossV5.THIRD_BASE, ProtossV5.MICRO,
                ProtossV5.BALL, ProtossV5.CAUTION, ProtossV5.TECH)
    assert defaults == (True, True, True, False, False, False, False, False, False)
    first = (random.random(), numpy.random.random())
    run_local.seed_everything(7)
    assert (random.random(), numpy.random.random()) == first
    with pytest.raises(SystemExit):
        run_local.main(["--bot", "v5", "--v5-flags", "bogus"])
    with pytest.raises(SystemExit):
        run_local.main(["--bot", "v4", "--v5-flags", "gas"])


def test_runner_flags_do_not_leak_between_games_in_one_process(monkeypatch):
    from scripts import run_local

    monkeypatch.setattr(run_local, "run_game", Mock(return_value="Victory"))
    monkeypatch.setattr(run_local.maps, "get", Mock(return_value="map"))

    run_local.main(["--bot", "v5", "--v5-flags", "none"])
    first = run_local.run_game.call_args.args[1][0].ai
    run_local.main(["--bot", "v5"])
    second = run_local.run_game.call_args.args[1][0].ai

    assert (first.DEFENSE_FILTER, first.GAS_BY_NEED, first.WAVE_GATE) == (False,) * 3
    assert (second.DEFENSE_FILTER, second.GAS_BY_NEED, second.WAVE_GATE) == (True,) * 3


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
    bot.DEFENSE_FILTER = False
    bot._defense_base = object()

    asyncio.run(bot.attack())

    assert not bot._retreat_tags
    for unit in survivors:
        unit.attack.assert_called_once_with(Point2((0, 0)))


def test_retreating_unit_is_not_counted_while_stalkers_handle_an_air_threat(combat_bot):
    bot = combat_bot
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.BANSHEE, 5, flying=True)], bot)
    stalker, *zealots = _army(bot, [UnitTypeId.STALKER] + [UnitTypeId.ZEALOT] * 15)
    for unit in zealots:
        unit._proto.pos.x = 45  # at the normal rally (50, 0): 14 of them wait, 28 supply
    retreating = zealots[0]
    retreating._proto.pos.x = 35  # 15 from the rally and still moving
    retreating._proto.orders.add(ability_id=AbilityId.MOVE_MOVE.value)
    bot._retreat_tags = {retreating.tag}

    _run_attack(bot)

    # Only the Stalker defends. The retreating Zealot would make 30 supply, but is not counted.
    stalker.attack.assert_called_once_with(Point2((19, 0)))
    assert bot._retreat_tags == {retreating.tag}
    assert not bot._wave_tags
    for unit in zealots:
        unit.attack.assert_not_called()


# Economy switches: EARLY_NATURAL and THIRD_BASE.

SPENDING = ["build_gas", "build_infrastructure", "research_warpgate", "train_army"]


def test_economy_switches_default_off():
    assert ProtossV5.EARLY_NATURAL is False
    assert ProtossV5.THIRD_BASE is False


@pytest.mark.parametrize(
    "seconds,gateway,townhalls,major,want",
    [
        (60, True, 1, False, True),
        (60, False, 1, False, False),  # no Gateway placed yet
        (60, True, 2, False, False),  # Nexus started or ordered
        (60, True, 1, True, False),  # major threat at home
        (179.9, True, 1, False, True),
        (180, True, 1, False, False),  # deadline
    ],
)
def test_natural_reserved(seconds, gateway, townhalls, major, want):
    assert helpers.natural_reserved(seconds, gateway, townhalls, major) is want


@pytest.mark.parametrize(
    "ready,total,probes,major,want",
    [
        (2, 2, 38, False, True),
        (2, 2, 37, False, False),  # too few Probes
        (1, 2, 40, False, False),  # natural still building
        (2, 2, 40, True, False),  # major threat at home
        (2, 3, 40, False, False),  # third already started
        (3, 3, 60, False, False),
    ],
)
def test_should_take_third(ready, total, probes, major, want):
    assert helpers.should_take_third(ready, total, probes, major) is want


@pytest.mark.parametrize(
    "townhalls,third,want",
    [(1, True, 44), (2, True, 44), (3, True, 60), (3, False, 44), (2, False, 44)],
)
def test_worker_cap(townhalls, third, want):
    assert helpers.worker_cap(townhalls, third) == want


@pytest.mark.parametrize(
    "bases,third,supply,trains",
    [
        (2, True, 44, False),
        (3, True, 44, True),  # third in progress or complete: cap 60
        (3, True, 60, False),
        (3, False, 44, False),
        (2, True, 50, False),  # third lost: back to 44, nothing is killed, production stops
    ],
)
def test_train_workers_cap_follows_third_base(bases, third, supply, trains):
    nexus = SimpleNamespace(train=Mock(return_value=True))
    bot = SimpleNamespace(
        base_count=lambda: bases,
        THIRD_BASE=third,
        supply_workers=supply,
        already_pending=Mock(return_value=0),
        townhalls=SimpleNamespace(amount=bases, ready=SimpleNamespace(idle=[nexus])),
        can_afford=lambda _: True,
    )

    asyncio.run(ProtossV5.train_workers(bot))

    assert nexus.train.called == trains


@pytest.mark.parametrize("existing,trains", [(2, False), (3, True)])
def test_probe_cap_counts_existing_nexuses_not_the_builder_en_route(existing, trains):
    nexus = SimpleNamespace(train=Mock(return_value=True))
    bot = SimpleNamespace(
        base_count=lambda: 3,  # pending-aware: the order counts once placed or en route
        THIRD_BASE=True,
        supply_workers=44,
        already_pending=Mock(return_value=0),
        townhalls=SimpleNamespace(amount=existing, ready=SimpleNamespace(idle=[nexus])),
        can_afford=lambda _: True,
    )

    asyncio.run(ProtossV5.train_workers(bot))

    assert nexus.train.called == trains


@pytest.fixture
def early_bot(expanding_bot):
    bot = expanding_bot
    bot.EARLY_NATURAL = True
    bot.state.game_loop = int(100 * 22.4)
    bot.structures = Units([_unit(bot, UnitTypeId.GATEWAY, 3, progress=0.5)], bot)
    for name in ["train_workers", "build_pylons", "attack", *SPENDING]:
        setattr(bot, name, AsyncMock())
    return bot


def test_early_natural_holds_other_spending_then_places_nexus(early_bot):
    bot = early_bot
    bot.minerals = 300
    asyncio.run(bot.on_step(1))
    bot.train_workers.assert_awaited_once()
    bot.build_pylons.assert_awaited_once()
    for name in SPENDING:
        getattr(bot, name).assert_not_awaited()
    bot.build.assert_not_awaited()

    bot.minerals = 400
    asyncio.run(bot.on_step(2))
    bot.build.assert_awaited_once()
    assert bot.build.await_args.args[0] == UnitTypeId.NEXUS
    for name in SPENDING:
        getattr(bot, name).assert_not_awaited()

    bot.townhalls = Units([*bot.townhalls, _unit(bot, UnitTypeId.NEXUS, 9, progress=0.1)], bot)
    asyncio.run(bot.on_step(3))  # Nexus started: normal spending resumes
    for name in SPENDING:
        getattr(bot, name).assert_awaited_once()


def test_early_natural_waits_for_the_first_gateway(early_bot):
    bot = early_bot
    bot.structures = Units([], bot)
    bot.minerals = 300
    asyncio.run(bot.on_step(1))
    for name in SPENDING:
        getattr(bot, name).assert_awaited_once()


@pytest.mark.parametrize("threat_supply,dropped", [(2, False), (8, True)])
def test_early_natural_dropped_by_major_threat_only(early_bot, threat_supply, dropped):
    bot = early_bot
    bot.minerals = 300
    bot._unit_supply = lambda unit: threat_supply / 2
    threats = [_enemy(bot, UnitTypeId.MARINE, tag) for tag in (5, 6)]
    nexus = bot.townhalls.first

    def find():
        bot._defense_threats = tuple(threats)
        return nexus

    bot._find_defense_base = find
    asyncio.run(bot.on_step(1))
    for name in SPENDING:
        assert getattr(bot, name).await_count == int(dropped)


def test_early_natural_deadline_returns_to_existing_behaviour(early_bot):
    bot = early_bot
    bot.minerals = 300
    bot.state.game_loop = int(179 * 22.4)
    asyncio.run(bot.on_step(1))
    bot.train_workers.assert_awaited_once()  # early reservation still lets Probes through
    bot.state.game_loop = int(181 * 22.4)
    asyncio.run(bot.on_step(2))
    assert bot.train_workers.await_count == 1  # existing 3:00 reservation holds everything
    for name in SPENDING:
        getattr(bot, name).assert_not_awaited()
    bot.minerals = 399
    bot.already_pending.return_value = 1  # a Nexus order is out: spending is released
    asyncio.run(bot.on_step(3))
    for name in SPENDING:
        getattr(bot, name).assert_awaited_once()


def test_flags_off_do_not_touch_early_or_third_state(expanding_bot):
    bot = expanding_bot
    bot.structures = None  # would raise if the new code read it
    bot.minerals = 399
    assert bot._early_natural_reserved() is False
    assert bot._third_base_due() is False
    assert asyncio.run(bot.expand()) is True  # the existing 3:00 reservation, unchanged


@pytest.mark.parametrize("early", [True, False])
def test_core_comes_before_more_gateways_only_with_early_natural(v5_bot, early):
    bot = v5_bot
    bot.EARLY_NATURAL = early
    pylon = _unit(bot, UnitTypeId.PYLON, 1)
    gateway = _unit(bot, UnitTypeId.GATEWAY, 2)
    nexuses = [_unit(bot, UnitTypeId.NEXUS, 3), _unit(bot, UnitTypeId.NEXUS, 4)]
    bot.townhalls = Units(nexuses, bot)
    bot.structures = Units([pylon, gateway, *nexuses], bot)
    bot.already_pending = Mock(return_value=0)
    bot.can_afford = Mock(return_value=True)
    bot.tech_requirement_progress = Mock(return_value=1)
    bot._build_with_free_worker = AsyncMock()

    asyncio.run(bot.build_infrastructure())

    bot._build_with_free_worker.assert_awaited_once()
    built = bot._build_with_free_worker.await_args.args[0]
    assert built == (UnitTypeId.CYBERNETICSCORE if early else UnitTypeId.GATEWAY)


@pytest.fixture
def third_bot(expanding_bot):
    bot = expanding_bot
    bot.THIRD_BASE = True
    bot.state.game_loop = int(300 * 22.4)
    bot.supply_workers = 38
    bot.minerals = 400
    natural = _unit(bot, UnitTypeId.NEXUS, 5)
    natural._proto.assigned_harvesters = 16
    bot.townhalls = Units([*bot.townhalls, natural], bot)
    return bot


def test_third_nexus_when_natural_ready_and_probes_enough(third_bot):
    bot = third_bot
    assert asyncio.run(bot.expand()) is False  # placed: nothing left to reserve
    bot.build.assert_awaited_once()
    assert bot.build.await_args.args[0] == UnitTypeId.NEXUS


@pytest.mark.parametrize("change", ["flag", "probes", "natural", "threat", "pending"])
def test_third_nexus_conditions(third_bot, change):
    bot = third_bot
    if change == "flag":
        bot.THIRD_BASE = False
    elif change == "probes":
        bot.supply_workers = 37
    elif change == "natural":
        bot.townhalls[1]._proto.build_progress = 0.5
    elif change == "threat":
        bot._unit_supply = lambda unit: 8
        bot._defense_base = bot.townhalls.first
        bot._defense_threats = (_enemy(bot, UnitTypeId.MARINE, 7),)
    else:
        bot.already_pending.return_value = 1
    bot.minerals = 399  # affordability alone must not start a reservation either
    assert asyncio.run(bot.expand()) is False
    bot.build.assert_not_awaited()
    bot.get_next_expansion.assert_not_awaited()


@pytest.mark.parametrize("marines,ordered", [(1, True), (8, False)])
def test_third_nexus_proceeds_through_minor_harassment_only(third_bot, marines, ordered):
    bot = third_bot
    bot.game_info = SimpleNamespace(
        player_start_location=Point2((0, 0)),
        map_center=Point2((50, 0)),
        start_locations=[Point2((100, 0))],
    )
    bot.townhalls[1]._proto.pos.x = 25
    bot._unit_supply = lambda unit: 1
    bot.enemy_units = Units(
        [_enemy(bot, UnitTypeId.MARINE, 20 + tag, x=30) for tag in range(marines)], bot
    )
    for name in ["train_workers", "build_pylons", "attack", *SPENDING]:
        setattr(bot, name, AsyncMock())

    asyncio.run(bot.on_step(1))

    assert bot._defense_base is not None
    assert (bot.build.await_count == 1) == ordered
    if ordered:
        assert bot.build.await_args.args[0] == UnitTypeId.NEXUS


def test_legacy_natural_still_skips_expansion_under_any_threat(expanding_bot):
    bot = expanding_bot
    bot.game_info = SimpleNamespace(
        player_start_location=Point2((0, 0)),
        map_center=Point2((50, 0)),
        start_locations=[Point2((100, 0))],
    )
    bot.state.game_loop = int(200 * 22.4)
    bot.minerals = 400
    bot._unit_supply = lambda unit: 1
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.MARINE, 20, x=5)], bot)
    for name in ["train_workers", "build_pylons", "attack", *SPENDING]:
        setattr(bot, name, AsyncMock())

    asyncio.run(bot.on_step(1))

    bot.build.assert_not_awaited()
    bot.train_army.assert_awaited_once()


@pytest.fixture
def gateway_core_bot(v5_bot):
    bot = v5_bot
    bot.EARLY_NATURAL = True
    bot.minerals = 150
    bot.already_pending = Mock(return_value=0)
    bot.can_afford = lambda _unit_type: bot.minerals >= 150
    bot._build_with_free_worker = AsyncMock()
    return bot


def _gateway_state(bot, progress):
    pylon = _unit(bot, UnitTypeId.PYLON, 1)
    gateway = _unit(bot, UnitTypeId.GATEWAY, 2, progress=progress)
    nexuses = [_unit(bot, UnitTypeId.NEXUS, 3), _unit(bot, UnitTypeId.NEXUS, 4, progress=0.1)]
    bot.townhalls = Units(nexuses, bot)
    bot.structures = Units([pylon, gateway, *nexuses], bot)
    bot.tech_requirement_progress = Mock(return_value=1 if progress == 1 else progress)


def test_core_minerals_held_while_first_gateway_finishes_then_core_ordered(gateway_core_bot):
    bot = gateway_core_bot
    _gateway_state(bot, 0.95)
    asyncio.run(bot.build_infrastructure())
    bot._build_with_free_worker.assert_not_awaited()  # no second Gateway, no Core yet

    _gateway_state(bot, 1)
    asyncio.run(bot.build_infrastructure())
    bot._build_with_free_worker.assert_awaited_once()
    assert bot._build_with_free_worker.await_args.args[0] == UnitTypeId.CYBERNETICSCORE


def test_initial_gateway_is_still_built_with_early_natural(gateway_core_bot):
    bot = gateway_core_bot
    pylon = _unit(bot, UnitTypeId.PYLON, 1)
    bot.townhalls = Units([_unit(bot, UnitTypeId.NEXUS, 3)], bot)
    bot.structures = Units([pylon, *bot.townhalls], bot)
    bot.tech_requirement_progress = Mock(return_value=0)
    asyncio.run(bot.build_infrastructure())
    assert bot._build_with_free_worker.await_args.args[0] == UnitTypeId.GATEWAY


# Attack paths: ATTACK_PATHS direct, rotate, pincer, raid.

RALLY = Point2((0, 0))
MAIN_TARGET = Point2((100, 0))


@pytest.fixture
def path_bot(v5_bot):
    bot = v5_bot
    area = SimpleNamespace(x=-100, y=-100, width=300, height=300)
    bot.game_info = SimpleNamespace(playable_area=area)
    bot.in_pathing_grid = lambda _point: True
    bot.rally_point = lambda: RALLY
    bot.attack_target = Mock(return_value=MAIN_TARGET)
    bot.enemy_structures = Units([], bot)
    return bot


def _wave(bot, kinds, ys=None):
    units = [_unit(bot, kind, tag) for tag, kind in enumerate(kinds, start=1)]
    for unit, y in zip(units, ys or [0] * len(units)):
        unit._proto.pos.y = y
        unit.attack = Mock()
        unit.move = Mock()
    bot.units = Units(units, bot)
    return units


def _flank_point(side, start=RALLY, target=MAIN_TARGET):
    bounds = (-100, -100, 200, 200)
    return Point2(helpers.flank_waypoint(start, target, side, lambda _p: True, bounds))


def test_attack_paths_default_is_direct_and_counts_waves(path_bot):
    from unittest.mock import call

    bot = path_bot
    assert ProtossV5.ATTACK_PATHS == "direct"
    units = _wave(bot, [UnitTypeId.ZEALOT] * 15)
    asyncio.run(bot.attack())
    for unit in units:
        assert unit.attack.call_args_list == [call(MAIN_TARGET)]
    assert bot._wave_count == 1


def test_unknown_attack_mode_fails_closed(path_bot):
    path_bot.ATTACK_PATHS = "bogus"
    _wave(path_bot, [UnitTypeId.ZEALOT] * 15)
    with pytest.raises(ValueError, match="bogus"):
        asyncio.run(path_bot.attack())
    with pytest.raises(ValueError, match="bogus"):
        asyncio.run(path_bot.on_start())


def test_rotate_cycles_direct_left_right(path_bot):
    from unittest.mock import call

    bot = path_bot
    bot.ATTACK_PATHS = "rotate"
    units = _wave(bot, [UnitTypeId.ZEALOT] * 15)
    expected = [
        [call(MAIN_TARGET)],
        [call(_flank_point(1)), call(MAIN_TARGET, queue=True)],
        [call(_flank_point(-1)), call(MAIN_TARGET, queue=True)],
        [call(MAIN_TARGET)],
    ]
    for want in expected:
        bot._wave_tags = set()
        bot._wave_peak = 0
        for unit in units:
            unit.attack.reset_mock()
        asyncio.run(bot.attack())
        for unit in units:
            assert unit.attack.call_args_list == want
        assert bot._wave_tags == bot.units.tags
    assert bot._wave_count == 4


def test_rotate_falls_back_to_direct_without_a_waypoint(path_bot):
    bot = path_bot
    bot.ATTACK_PATHS = "rotate"
    bot._wave_count = 1
    bot.in_pathing_grid = lambda _point: False
    units = _wave(bot, [UnitTypeId.ZEALOT] * 15)
    asyncio.run(bot.attack())
    for unit in units:
        unit.attack.assert_called_once_with(MAIN_TARGET)


def test_pincer_splits_flanks_and_holds_the_main_group(path_bot):
    from unittest.mock import call

    bot = path_bot
    bot.ATTACK_PATHS = "pincer"
    units = _wave(bot, [UnitTypeId.ZEALOT] * 15, ys=list(range(-7, 8)))
    asyncio.run(bot.attack())

    flank, main = units[10:], units[:10]  # wave 0 flanks left: the 5 units with the highest y
    waypoint = _flank_point(1)
    for unit in flank:
        assert unit.attack.call_args_list == [call(waypoint), call(MAIN_TARGET, queue=True)]
    for unit in main:
        unit.attack.assert_not_called()
    delay = helpers.pincer_delay(RALLY, waypoint, MAIN_TARGET, 2.8)
    assert delay > 0
    assert [bot._hold_until[unit.tag] for unit in main] == [pytest.approx(delay)] * 10
    assert bot._wave_tags == bot.units.tags
    assert bot._wave_peak == 15

    bot.state.game_loop = int(delay * 22.4) - 22  # a second early: still held, not re-ordered
    asyncio.run(bot.attack())
    for unit in main:
        unit.attack.assert_not_called()

    bot.state.game_loop = int(delay * 22.4) + 22
    asyncio.run(bot.attack())
    for unit in main:
        unit.attack.assert_called_once_with(MAIN_TARGET)
    assert not bot._hold_until


def test_pincer_alternates_sides_and_rounds_the_flank_up(path_bot):
    bot = path_bot
    bot.ATTACK_PATHS = "pincer"
    bot._wave_count = 1
    units = _wave(bot, [UnitTypeId.ZEALOT] * 15, ys=list(range(-7, 8)))
    asyncio.run(bot.attack())
    flank = [unit for unit in units if unit.attack.called]
    assert {unit.tag for unit in flank} == {unit.tag for unit in units[:5]}  # lowest y: right
    assert flank[0].attack.call_args_list[0].args == (_flank_point(-1),)


def test_pincer_without_a_waypoint_sends_everyone_direct(path_bot):
    bot = path_bot
    bot.ATTACK_PATHS = "pincer"
    bot.in_pathing_grid = lambda _point: False
    units = _wave(bot, [UnitTypeId.ZEALOT] * 15)
    asyncio.run(bot.attack())
    for unit in units:
        unit.attack.assert_called_once_with(MAIN_TARGET)
    assert not bot._hold_until


def test_pincer_held_units_count_for_the_retreat(path_bot):
    bot = path_bot
    bot.ATTACK_PATHS = "pincer"
    units = _wave(bot, [UnitTypeId.ZEALOT] * 16, ys=list(range(16)))
    asyncio.run(bot.attack())
    assert bot._wave_peak == 16
    survivors = units[4:]
    bot.units = Units(survivors, bot)
    asyncio.run(bot.attack())
    assert not bot._wave_tags and not bot._hold_until
    for unit in survivors:
        unit.move.assert_called_once_with(RALLY)


def _raid_setup(bot, stalkers=5, enemy_x=100, enemy_y=60):
    bot.ATTACK_PATHS = "raid"
    kinds = [UnitTypeId.STALKER] * stalkers + [UnitTypeId.ZEALOT] * (16 - stalkers)
    units = _wave(bot, kinds)
    for index, unit in enumerate(units[:stalkers]):
        unit._proto.pos.y = index * 2  # the highest y is closest to the raid townhall
    nexus = _unit(bot, UnitTypeId.NEXUS, 99)
    nexus._proto.pos.x, nexus._proto.pos.y = enemy_x, enemy_y
    bot.enemy_structures = Units([nexus], bot)
    return units


def test_raid_takes_the_four_stalkers_closest_to_the_townhall(path_bot):
    from unittest.mock import call

    bot = path_bot
    units = _raid_setup(bot)
    asyncio.run(bot.attack())

    goal = Point2((100, 60))
    raiders = units[1:5]  # y 2..8; the Stalker at y 0 stays in the wave
    waypoint = _flank_point(1, RALLY, goal)
    for unit in raiders:
        assert unit.attack.call_args_list == [call(waypoint), call(goal, queue=True)]
    for unit in units[:1] + units[5:]:
        assert unit.attack.call_args_list == [call(MAIN_TARGET)]
    assert bot._raid_tags == {unit.tag for unit in raiders}
    assert bot._wave_tags == bot.units.tags - bot._raid_tags
    assert bot._wave_peak == 12
    assert bot._wave_count == 1


@pytest.mark.parametrize(
    "stalkers,enemy",
    [(3, (100, 60)), (5, (100, 10)), (5, None)],
    ids=["few stalkers", "townhall near target", "no townhall"],
)
def test_raid_needs_stalkers_and_a_far_townhall(path_bot, stalkers, enemy):
    bot = path_bot
    units = _raid_setup(bot, stalkers, *(enemy or (100, 60)))
    if enemy is None:
        bot.enemy_structures = Units([], bot)
    asyncio.run(bot.attack())
    assert not bot._raid_tags
    for unit in units:
        unit.attack.assert_called_once_with(MAIN_TARGET)
    assert bot._wave_tags == bot.units.tags


def test_raid_members_leave_the_wave_peak_and_retreat_at_half(path_bot):
    bot = path_bot
    units = _raid_setup(bot)
    asyncio.run(bot.attack())
    raiders = units[1:5]
    rest = [unit for unit in units if unit not in raiders]
    for unit in units:
        unit.attack.reset_mock()
        unit._proto.orders.add(ability_id=AbilityId.ATTACK_ATTACK.value)  # busy, not idle

    bot.units = Units(rest + raiders[:3], bot)  # one raider lost: 3 of 4, still raiding
    asyncio.run(bot.attack())
    assert bot._raid_tags == {unit.tag for unit in raiders[:3]}
    for unit in raiders[:3]:
        unit.move.assert_not_called()
        unit.attack.assert_not_called()

    bot.units = Units(rest + raiders[:2], bot)  # half lost: all survivors go home
    asyncio.run(bot.attack())
    assert not bot._raid_tags
    assert bot._wave_peak == 12
    for unit in raiders[:2]:
        unit.move.assert_called_once_with(RALLY)


def test_idle_raiders_hit_the_nearest_structure_or_go_home(path_bot):
    bot = path_bot
    units = _raid_setup(bot)
    asyncio.run(bot.attack())
    raiders = units[1:5]
    for unit in units:
        if unit not in raiders:
            unit._proto.orders.add(ability_id=AbilityId.ATTACK_ATTACK.value)
        unit.attack.reset_mock()
    asyncio.run(bot.attack())  # raiders idle, the townhall still stands
    for unit in raiders:
        unit.attack.assert_called_once_with(Point2((100, 60)))
        unit.move.assert_not_called()

    bot.enemy_structures = Units([], bot)
    for unit in raiders:
        unit.attack.reset_mock()
    asyncio.run(bot.attack())
    for unit in raiders:
        unit.move.assert_called_with(RALLY)  # the idle-at-home loop may repeat the order
    assert not bot._raid_tags


def test_raid_members_are_only_recalled_for_a_major_threat(combat_bot):
    bot = combat_bot
    stalkers = _army(bot, [UnitTypeId.STALKER] * 4)
    bot._raid_tags = {unit.tag for unit in stalkers}
    bot._raid_peak = 4
    for unit in stalkers:
        unit._proto.orders.add(ability_id=AbilityId.ATTACK_ATTACK.value)  # raiding, not idle
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.MARINE, 5)], bot)  # minor threat
    _run_attack(bot)
    assert bot._raid_tags == {unit.tag for unit in stalkers}
    for unit in stalkers:
        unit.attack.assert_not_called()

    bot.enemy_units = Units([_enemy(bot, UnitTypeId.ZEALOT, 5 + n) for n in range(5)], bot)
    _run_attack(bot)
    assert not bot._raid_tags
    for unit in stalkers:
        unit.attack.assert_called_once_with(Point2((19, 0)))


def test_v5_attack_flag_parses_and_refuses_other_bots(monkeypatch):
    from scripts import run_local

    monkeypatch.setattr(run_local, "run_game", Mock(return_value="Victory"))
    monkeypatch.setattr(run_local.maps, "get", Mock(return_value="map"))

    run_local.main(["--bot", "v5", "--v5-attack", "pincer"])
    assert run_local.run_game.call_args.args[1][0].ai.ATTACK_PATHS == "pincer"
    run_local.main(["--bot", "v5"])
    assert run_local.run_game.call_args.args[1][0].ai.ATTACK_PATHS == "direct"
    assert ProtossV5.ATTACK_PATHS == "direct"
    with pytest.raises(SystemExit):
        run_local.main(["--bot", "v4", "--v5-attack", "rotate"])
    with pytest.raises(SystemExit):
        run_local.main(["--bot", "v5", "--v5-attack", "bogus"])


# Combat micro: MICRO.

def _fighter(bot, kind, tag, x, *, rng=0, air_rng=None, health=100, shield=0, shield_max=0,
             cooldown=0, flying=False, attacks=True, radius=0):
    """A unit with weapon ranges set directly, since the fake game data has no weapons."""
    unit = _unit(bot, kind, tag)
    unit._proto.pos.x = x
    unit._proto.health = health
    unit._proto.health_max = 100
    unit._proto.shield = shield
    unit._proto.shield_max = shield_max
    unit._proto.weapon_cooldown = cooldown
    unit._proto.is_flying = flying
    unit._proto.radius = radius
    unit.can_attack = attacks
    unit.can_attack_ground = attacks
    unit.ground_range = rng
    unit.can_attack_air = air_rng is not None
    unit.air_range = air_rng or 0
    unit.attack = Mock()
    unit.move = Mock()
    return unit


def _refresh(*units):
    """Drop cached properties so edits to the proto show up on the next step."""
    for unit in units:
        for name in ("position", "orders", "order_target", "shield_percentage",
                     "health_percentage"):
            unit.__dict__.pop(name, None)


def _stalker(bot, tag, x=0, **kwargs):
    return _fighter(bot, UnitTypeId.STALKER, tag, x, rng=6, air_rng=6, **kwargs)


def _zealot(bot, tag, x=0, **kwargs):
    return _fighter(bot, UnitTypeId.ZEALOT, tag, x, rng=0.1, **kwargs)


@pytest.fixture
def micro_bot(v5_bot):
    bot = v5_bot
    bot.MICRO = True
    bot.rally_point = lambda: Point2((-50, 0))
    bot.in_pathing_grid = lambda _p: True
    return bot


def _micro_run(bot, own, enemies):
    bot.units = Units(own, bot)
    bot.enemy_units = Units(enemies, bot)
    bot._micro()


def test_micro_defaults_off_and_on_step_skips_it(expanding_bot):
    assert ProtossV5.MICRO is False
    bot = expanding_bot
    for name in ["train_workers", "build_pylons", "build_gas", "build_infrastructure",
                 "research_warpgate", "train_army", "attack"]:
        setattr(bot, name, AsyncMock())
    bot._micro = Mock()
    bot.minerals = 0
    asyncio.run(bot.on_step(1))
    bot._micro.assert_not_called()
    bot.MICRO = True
    asyncio.run(bot.on_step(2))
    bot._micro.assert_called_once_with()


def test_micro_focus_fires_the_weakest_attacker_in_range(micro_bot):
    bot = micro_bot
    stalker = _stalker(bot, 1)
    tough = _fighter(bot, UnitTypeId.MARINE, 2, 5, rng=5, air_rng=5, health=50, shield=0)
    weak = _fighter(bot, UnitTypeId.MARINE, 3, 5, rng=5, air_rng=5, health=20)
    worker = _fighter(bot, UnitTypeId.SCV, 4, 4, rng=0.1, health=5)
    _micro_run(bot, [stalker], [tough, weak, worker])
    stalker.attack.assert_called_once_with(weak)

    stalker.attack.reset_mock()
    stalker._proto.orders.add(ability_id=AbilityId.ATTACK_ATTACK.value, target_unit_tag=weak.tag)
    bot.game_data.abilities = {AbilityId.ATTACK_ATTACK.value: None}
    _refresh(stalker)
    bot._micro()
    stalker.attack.assert_not_called()  # same target already: do not cancel the attack


def test_micro_prefers_units_that_can_attack(micro_bot):
    bot = micro_bot
    zealot = _zealot(bot, 1)
    harmless = _fighter(bot, UnitTypeId.OVERLORD, 2, 0.05, flying=True, attacks=False, health=1)
    harmless._proto.is_flying = False  # a ground unit that cannot attack
    armed = _fighter(bot, UnitTypeId.MARINE, 3, 0.05, rng=5, air_rng=5, health=90)
    _micro_run(bot, [zealot], [harmless, armed])
    zealot.attack.assert_called_once_with(armed)


def test_micro_stalker_kites_a_shorter_range_enemy_on_cooldown(micro_bot):
    bot = micro_bot
    stalker = _stalker(bot, 1, cooldown=20)
    marine = _fighter(bot, UnitTypeId.MARINE, 2, 5, rng=5, air_rng=5)  # 5 away: within 5 + 1
    _micro_run(bot, [stalker], [marine])
    (spot,), _ = stalker.move.call_args
    assert spot.x == pytest.approx(-2) and spot.y == pytest.approx(0)
    stalker.attack.assert_not_called()

    stalker.move.reset_mock()
    stalker._proto.weapon_cooldown = 0  # ready to fire: stand and shoot
    bot._micro()
    stalker.move.assert_not_called()
    stalker.attack.assert_called_once_with(marine)

    stalker.attack.reset_mock()
    stalker._proto.weapon_cooldown = 20
    bot.in_pathing_grid = lambda _p: False  # nowhere to step: shoot instead
    bot._micro()
    stalker.move.assert_not_called()
    stalker.attack.assert_called_once_with(marine)


def test_micro_stalker_does_not_kite_an_equal_range_enemy(micro_bot):
    bot = micro_bot
    stalker = _stalker(bot, 1, cooldown=20)
    marauder = _fighter(bot, UnitTypeId.MARAUDER, 2, 5, rng=6)
    _micro_run(bot, [stalker], [marauder])
    stalker.move.assert_not_called()
    stalker.attack.assert_called_once_with(marauder)


def test_micro_hurt_stalker_retreats_until_shield_recovers(micro_bot):
    bot = micro_bot
    hurt = _stalker(bot, 1, health=30, shield=0, shield_max=80)
    healthy = _stalker(bot, 2, health=100, shield=80, shield_max=80)
    marine = _fighter(bot, UnitTypeId.MARINE, 3, 5, rng=5, air_rng=5)
    _micro_run(bot, [hurt, healthy], [marine])
    assert bot._hurt_tags == {1}
    hurt.move.assert_called_once_with(Point2((-50, 0)))
    hurt.attack.assert_not_called()
    healthy.attack.assert_called_once_with(marine)

    hurt.move.reset_mock()
    hurt._proto.pos.x = -10  # far from the enemy now, but still hurt: keeps going
    _refresh(hurt)
    bot._micro()
    hurt.move.assert_called_once_with(Point2((-50, 0)))

    hurt.move.reset_mock()
    hurt._proto.shield = 50  # 0.625 of 80
    _refresh(hurt)
    bot._micro()
    assert bot._hurt_tags == set()
    hurt.move.assert_not_called()

    hurt._proto.shield = 0
    hurt._proto.pos.x = -47  # inside RALLY_SLACK of the rally: released, not re-sent
    bot._hurt_tags = {1}
    _refresh(hurt)
    bot._micro()
    assert bot._hurt_tags == set()
    hurt.move.assert_not_called()

    bot._hurt_tags = {1, 99}  # 99 is dead
    bot.units = Units([], bot)
    bot._micro()
    assert bot._hurt_tags == set()


def test_micro_leaves_units_that_are_not_engaged(micro_bot):
    bot = micro_bot
    stalker = _stalker(bot, 1, health=10)
    zealot = _zealot(bot, 2)
    far = _fighter(bot, UnitTypeId.MARINE, 3, 20, rng=5, air_rng=5)  # 20 > 6 + 3
    stealthy = _fighter(bot, UnitTypeId.BANSHEE, 4, 2, rng=6, flying=True)
    stealthy._proto.cloak = raw_pb2.Cloaked
    ghost = _fighter(bot, UnitTypeId.MARINE, 5, 2, rng=5)
    ghost._proto.display_type = raw_pb2.Snapshot
    worker_only = _fighter(bot, UnitTypeId.SCV, 6, 100, rng=0.1)
    held = _zealot(bot, 7)
    bot._hold_until = {7: 999.0}
    air = _fighter(bot, UnitTypeId.BANSHEE, 8, 0.2, rng=6, flying=True)  # Zealot cannot hit it
    _micro_run(bot, [stalker, zealot, held], [far, stealthy, ghost, worker_only])
    for unit in (stalker, zealot, held):
        unit.attack.assert_not_called()
        unit.move.assert_not_called()
    assert bot._hurt_tags == set()

    _micro_run(bot, [zealot], [air])
    zealot.attack.assert_not_called()


# Wave and tech switches: BALL, CAUTION, TECH.

def test_wave_switches_default_off():
    assert (ProtossV5.BALL, ProtossV5.CAUTION, ProtossV5.TECH) == (False, False, False)
    assert UnitTypeId.IMMORTAL in __import__("bots.protoss_v5", fromlist=["x"]).ARMY_TYPES


def test_ball_and_caution_helpers():
    assert helpers.ball_radius(16) == 8
    assert helpers.is_straggler(8.1, 16) and not helpers.is_straggler(8, 16)
    assert helpers.ball_step_point((0, 0), (100, 0)) == (6, 0)
    assert helpers.ball_step_point((0, 0), (3, 4)) == (3, 4)
    assert helpers.ball_step_point((10, 10), (10, 40), 6) == (10, 16)
    assert helpers.army_supply(1, 1) == 4
    assert helpers.army_supply(1, 1, immortals=2) == 12
    assert helpers.caution_retreat([10], 24, 30, False)
    assert not helpers.caution_retreat([10], 23.9, 30, False)
    assert not helpers.caution_retreat([16.1], 99, 30, False)
    assert not helpers.caution_retreat([], 99, 30, False)
    assert not helpers.caution_retreat([10], 99, 30, True)
    assert helpers.tech_unlocked(True, 2) and not helpers.tech_unlocked(True, 1)
    assert not helpers.tech_unlocked(False, 3)


def _ball_wave(bot, xs, mode="direct"):
    units = _wave(bot, [UnitTypeId.ZEALOT] * len(xs))
    for unit, x in zip(units, xs):
        unit._proto.pos.x = x
    bot.BALL = True
    bot.ATTACK_PATHS = mode
    bot._wave_tags = bot.units.tags
    bot._wave_peak = len(units)
    bot._wave_target = MAIN_TARGET
    bot._ball_tick = helpers.BALL_EVERY - 1
    return units


def test_ball_moves_stragglers_to_the_centroid_and_steps_the_rest(path_bot):
    bot = path_bot
    units = _ball_wave(bot, [0] * 14 + [30])
    asyncio.run(bot.attack())
    for unit in units[:14]:
        unit.attack.assert_called_once_with(Point2((8, 0)))
        unit.move.assert_not_called()
    units[14].move.assert_called_once_with(Point2((2, 0)))
    units[14].attack.assert_not_called()


def test_ball_acts_only_every_fourth_step_and_not_with_idle_reattack(path_bot):
    bot = path_bot
    units = _ball_wave(bot, [0] * 15)
    bot._ball_tick = 0
    asyncio.run(bot.attack())  # idle wave units are not re-sent to the target either
    for unit in units:
        unit.attack.assert_not_called()
        unit.move.assert_not_called()
    for _ in range(helpers.BALL_EVERY - 1):
        asyncio.run(bot.attack())
    for unit in units:
        unit.attack.assert_called_once()


def test_ball_rotate_goes_to_the_waypoint_then_the_target(path_bot):
    bot = path_bot
    units = _ball_wave(bot, [0] * 15, mode="rotate")
    waypoint = Point2((0, 40))
    bot._wave_waypoint = waypoint
    asyncio.run(bot.attack())
    for unit in units:
        unit.attack.assert_called_once_with(Point2((0, 6)))
    for unit in units:
        unit._proto.pos.y = 38
        unit.__dict__.pop("position", None)
        unit.attack.reset_mock()
    bot._ball_tick = helpers.BALL_EVERY - 1
    asyncio.run(bot.attack())
    assert bot._wave_waypoint is None
    for unit in units:
        unit.attack.assert_called_once()
        assert unit.attack.call_args.args[0].x > 0  # now heads for the target at x = 100


def test_ball_attacks_the_target_once_the_goal_is_reached(path_bot):
    bot = path_bot
    units = _ball_wave(bot, [97] * 15)
    asyncio.run(bot.attack())
    for unit in units:
        unit.attack.assert_called_once_with(MAIN_TARGET)


def test_ball_engages_the_closest_enemy_as_one(path_bot):
    bot = path_bot
    units = _ball_wave(bot, [0] * 14 + [30])
    near = _enemy(bot, UnitTypeId.MARINE, 90, x=-8)
    far = _enemy(bot, UnitTypeId.MARINE, 91, x=-10)
    bot.enemy_units = Units([far, near], bot)
    asyncio.run(bot.attack())
    centroid_x = 2
    assert abs(near.position.x - centroid_x) < abs(far.position.x - centroid_x)
    for unit in units:
        unit.attack.assert_called_once_with(near.position)
        unit.move.assert_not_called()
    # An enemy beyond BALL_ENGAGE does not engage.
    for unit in units:
        unit.attack.reset_mock()
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.MARINE, 92, x=-20)], bot)
    bot._ball_tick = helpers.BALL_EVERY - 1
    asyncio.run(bot.attack())
    units[0].attack.assert_called_once_with(Point2((8, 0)))


@pytest.mark.parametrize("mode", ["pincer", "raid"])
def test_ball_with_pincer_or_raid_fails_closed(path_bot, mode):
    path_bot.BALL = True
    path_bot.ATTACK_PATHS = mode
    _wave(path_bot, [UnitTypeId.ZEALOT] * 15)
    with pytest.raises(ValueError, match="BALL"):
        asyncio.run(path_bot.attack())
    with pytest.raises(ValueError, match="BALL"):
        asyncio.run(path_bot.on_start())
    path_bot.BALL = False
    path_bot._check_attack_mode()  # the same mode is fine with BALL off


def test_launch_remembers_waypoint_and_target(path_bot):
    bot = path_bot
    bot.ATTACK_PATHS = "rotate"
    bot._wave_count = 1
    _wave(bot, [UnitTypeId.ZEALOT] * 15)
    asyncio.run(bot.attack())
    assert bot._wave_target == MAIN_TARGET
    assert bot._wave_waypoint == _flank_point(1)


def test_ball_off_keeps_idle_reattack(path_bot):
    bot = path_bot
    units = _ball_wave(bot, [0] * 15)
    bot.BALL = False
    asyncio.run(bot.attack())
    for unit in units:
        unit.attack.assert_called_once_with(MAIN_TARGET)


def _caution_wave(bot, wave_x=60, marines=24, tank_x=70, kind=UnitTypeId.SIEGETANKSIEGED):
    bot.CAUTION = True
    units = _army(bot, [UnitTypeId.ZEALOT] * 15)
    for unit in units:
        unit._proto.pos.x = wave_x
    bot._wave_tags = bot.units.tags
    bot._wave_peak = 15
    enemies = [_enemy(bot, UnitTypeId.MARINE, 100 + i, x=wave_x + 5) for i in range(marines)]
    if tank_x is not None:
        enemies.append(_enemy(bot, kind, 200, x=tank_x))
    bot.enemy_units = Units(enemies, bot)
    return units


def test_caution_retreats_from_a_sieged_tank_with_enough_enemy_supply(combat_bot):
    bot = combat_bot
    units = _caution_wave(bot)  # 24 marines (1 each) + tank (2) = 26 supply vs 0.8 x 30 = 24
    _run_attack(bot)
    for unit in units:
        unit.move.assert_called_once_with(Point2((50, 0)))
    assert bot._retreat_tags == bot.units.tags
    assert not bot._wave_tags


def test_caution_off_does_not_retreat(combat_bot):
    bot = combat_bot
    units = _caution_wave(bot)
    bot.CAUTION = False
    _run_attack(bot)
    for unit in units:
        unit.move.assert_not_called()
    assert bot._wave_tags


@pytest.mark.parametrize("marines,tank_x", [(5, 70), (24, None), (24, 80)])
def test_caution_needs_a_tank_in_radius_and_enough_enemy_supply(combat_bot, marines, tank_x):
    bot = combat_bot
    units = _caution_wave(bot, marines=marines, tank_x=tank_x)
    _run_attack(bot)
    for unit in units:
        unit.move.assert_not_called()
    assert bot._wave_tags


def test_caution_ignores_an_unsieged_tank(combat_bot):
    bot = combat_bot
    units = _caution_wave(bot, kind=UnitTypeId.SIEGETANK)
    _run_attack(bot)
    for unit in units:
        unit.move.assert_not_called()


def test_caution_does_not_retreat_a_wave_defending_at_home(combat_bot):
    bot = combat_bot
    units = _caution_wave(bot, wave_x=40, tank_x=52)  # centroid 15 from the natural at x=25
    _run_attack(bot)
    for unit in units:
        unit.move.assert_not_called()
    assert bot._wave_tags
    # The same fight farther out does retreat.
    units = _caution_wave(bot, wave_x=60, tank_x=70)
    _run_attack(bot)
    assert bot._retreat_tags


def test_caution_remembers_sieged_tanks_for_thirty_seconds(combat_bot):
    bot = combat_bot
    _caution_wave(bot, marines=0)
    _run_attack(bot)
    assert 200 in bot._sieged_tanks
    # The tank is out of sight, the enemy army is in view: the memory still counts.
    marines = [_enemy(bot, UnitTypeId.MARINE, 100 + i, x=65) for i in range(24)]
    bot.enemy_units = Units(marines, bot)
    bot.state.game_loop = int(29 * 22.4)
    _run_attack(bot)
    assert bot._retreat_tags
    # Past the memory window the tank is forgotten.
    units = _caution_wave(bot, marines=24, tank_x=None)
    bot._retreat_tags = set()
    bot.state.game_loop = int(31 * 22.4)
    _run_attack(bot)
    assert not bot._sieged_tanks
    for unit in units:
        unit.move.assert_not_called()


def test_caution_clears_a_tank_seen_unsieged(combat_bot):
    bot = combat_bot
    _caution_wave(bot, marines=0)
    _run_attack(bot)
    assert 200 in bot._sieged_tanks
    bot.enemy_units = Units([_enemy(bot, UnitTypeId.SIEGETANK, 200, x=70)], bot)
    _run_attack(bot)
    assert not bot._sieged_tanks


# TECH.

@pytest.fixture
def tech_bot(v5_bot):
    bot = v5_bot
    bot.TECH = True
    core = _unit(bot, UnitTypeId.CYBERNETICSCORE, 1)
    pylon = _unit(bot, UnitTypeId.PYLON, 2)
    bot.structures = Units([core, pylon], bot)
    bot.townhalls = Units([_unit(bot, UnitTypeId.NEXUS, 3), _unit(bot, UnitTypeId.NEXUS, 4)], bot)
    bot.units = Units([], bot)
    bot.already_pending = Mock(return_value=0)
    bot.already_pending_upgrade = Mock(return_value=0)
    bot.can_afford = lambda _item: True
    bot._build_with_free_worker = AsyncMock()
    return bot


def _built(bot):
    return [call.args[0] for call in bot._build_with_free_worker.call_args_list]


def test_tech_builds_forge_twilight_and_robotics_once_unlocked(tech_bot):
    asyncio.run(tech_bot.build_tech())
    assert _built(tech_bot) == [
        UnitTypeId.FORGE, UnitTypeId.TWILIGHTCOUNCIL, UnitTypeId.ROBOTICSFACILITY
    ]


@pytest.mark.parametrize("change", ["core_unready", "one_nexus", "no_pylon"])
def test_tech_waits_for_core_and_two_townhalls(tech_bot, change):
    bot = tech_bot
    if change == "core_unready":
        bot.structures = Units(
            [_unit(bot, UnitTypeId.CYBERNETICSCORE, 1, progress=0.5),
             _unit(bot, UnitTypeId.PYLON, 2)], bot,
        )
    elif change == "one_nexus":
        bot.townhalls = Units([_unit(bot, UnitTypeId.NEXUS, 3)], bot)
    else:
        bot.structures = Units([_unit(bot, UnitTypeId.CYBERNETICSCORE, 1)], bot)
    asyncio.run(bot.build_tech())
    assert _built(bot) == []


def test_tech_counts_a_second_nexus_under_construction(tech_bot):
    bot = tech_bot
    bot.townhalls = Units(
        [_unit(bot, UnitTypeId.NEXUS, 3), _unit(bot, UnitTypeId.NEXUS, 4, progress=0.1)], bot
    )
    asyncio.run(bot.build_tech())
    assert len(_built(bot)) == 3


def test_tech_builds_each_building_only_once(tech_bot):
    bot = tech_bot
    bot.structures = Units(
        [*bot.structures, _unit(bot, UnitTypeId.FORGE, 5, progress=0.2)], bot
    )
    bot.already_pending = lambda building: 1 if building == UnitTypeId.TWILIGHTCOUNCIL else 0
    asyncio.run(bot.build_tech())
    assert _built(bot) == [UnitTypeId.ROBOTICSFACILITY]


def _research_state(bot, done=(), busy=False):
    forge = _unit(bot, UnitTypeId.FORGE, 5)
    twilight = _unit(bot, UnitTypeId.TWILIGHTCOUNCIL, 6)
    for building in (forge, twilight):
        building.research = Mock()
    if busy:
        forge._proto.orders.add(ability_id=AbilityId.RESEARCH_PROTOSSGROUNDWEAPONS.value)
    bot.structures = Units([*bot.structures, forge, twilight], bot)
    bot.already_pending_upgrade = lambda upgrade: 1 if upgrade in done else 0
    return forge, twilight


def test_tech_research_order_weapons_then_armor_one_at_a_time(tech_bot):
    from sc2.ids.upgrade_id import UpgradeId

    forge, _ = _research_state(tech_bot)
    tech_bot.research_tech()
    forge.research.assert_called_once_with(UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1)

    forge, _ = _research_state(tech_bot, done={UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1})
    tech_bot.research_tech()
    forge.research.assert_called_once_with(UpgradeId.PROTOSSGROUNDARMORSLEVEL1)

    forge, _ = _research_state(tech_bot, done={UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1,
                                               UpgradeId.PROTOSSGROUNDARMORSLEVEL1})
    tech_bot.research_tech()
    forge.research.assert_not_called()


def test_tech_busy_forge_and_unaffordable_upgrades_wait(tech_bot):
    forge, twilight = _research_state(tech_bot, busy=True)
    tech_bot.research_tech()
    forge.research.assert_not_called()
    forge, twilight = _research_state(tech_bot)
    tech_bot.can_afford = lambda _item: False
    tech_bot.research_tech()
    forge.research.assert_not_called()
    twilight.research.assert_not_called()


def test_tech_charge_from_the_twilight_council_once(tech_bot):
    from sc2.ids.upgrade_id import UpgradeId

    forge, twilight = _research_state(tech_bot)
    tech_bot.research_tech()
    twilight.research.assert_called_once_with(UpgradeId.CHARGE)
    forge, twilight = _research_state(tech_bot, done={UpgradeId.CHARGE})
    tech_bot.research_tech()
    twilight.research.assert_not_called()


def _robo_state(bot, observers=0, pending=0, affordable=True):
    robo = _unit(bot, UnitTypeId.ROBOTICSFACILITY, 7)
    robo.train = Mock()
    bot.structures = Units([*bot.structures, robo], bot)
    bot.units = Units([_unit(bot, UnitTypeId.OBSERVER, 20 + i) for i in range(observers)], bot)
    bot.already_pending = lambda unit: pending if unit == UnitTypeId.OBSERVER else 0
    bot.can_afford = lambda _item: affordable
    return robo


def test_robotics_makes_one_observer_then_immortals(tech_bot):
    robo = _robo_state(tech_bot)
    tech_bot.train_robotics()
    robo.train.assert_called_once_with(UnitTypeId.OBSERVER)
    for kwargs in ({"observers": 1}, {"pending": 1}, {"observers": 2}):
        robo = _robo_state(tech_bot, **kwargs)
        tech_bot.train_robotics()
        robo.train.assert_called_once_with(UnitTypeId.IMMORTAL)


def test_robotics_waits_when_unaffordable_or_busy(tech_bot):
    robo = _robo_state(tech_bot, affordable=False)
    tech_bot.train_robotics()
    robo.train.assert_not_called()
    robo = _robo_state(tech_bot)
    robo._proto.orders.add(ability_id=AbilityId.ATTACK_ATTACK.value)
    tech_bot.train_robotics()
    robo.train.assert_not_called()


def test_spend_runs_tech_before_army_only_with_tech_on(tech_bot):
    bot = tech_bot
    order = []
    for name in ["train_workers", "build_pylons", "build_gas", "build_infrastructure",
                 "research_warpgate", "build_tech", "train_army"]:
        setattr(bot, name, AsyncMock(side_effect=lambda n=name: order.append(n)))
    bot.research_tech = Mock(side_effect=lambda: order.append("research_tech"))
    bot.train_robotics = Mock(side_effect=lambda: order.append("train_robotics"))
    bot._tech_reserve = Mock(return_value=False)
    asyncio.run(bot._spend())
    assert order[-4:] == ["build_tech", "research_tech", "train_robotics", "train_army"]
    order.clear()
    bot._tech_reserve = Mock(return_value=True)  # minerals held: no army this step
    asyncio.run(bot._spend())
    assert order[-3:] == ["build_tech", "research_tech", "train_robotics"]
    order.clear()
    bot.TECH = False
    asyncio.run(bot._spend())
    assert order == ["train_workers", "build_pylons", "build_gas", "build_infrastructure",
                     "research_warpgate", "train_army"]


def test_immortals_count_toward_wave_supply(path_bot):
    bot = path_bot
    units = _wave(bot, [UnitTypeId.IMMORTAL] * 7)  # 28 supply: no wave
    asyncio.run(bot.attack())
    assert bot._wave_count == 0
    units = _wave(bot, [UnitTypeId.IMMORTAL] * 8)  # 32 supply
    asyncio.run(bot.attack())
    assert bot._wave_count == 1
    for unit in units:
        unit.attack.assert_called_once_with(MAIN_TARGET)


def test_observer_follows_the_wave_else_the_rally(tech_bot):
    bot = tech_bot
    observer = _unit(bot, UnitTypeId.OBSERVER, 30)
    observer.move = Mock()
    zealots = [_unit(bot, UnitTypeId.ZEALOT, 40 + i) for i in range(2)]
    for zealot, x in zip(zealots, (40, 50)):
        zealot._proto.pos.x = x
    bot.units = Units([observer, *zealots], bot)
    bot.rally_point = lambda: Point2((-5, 0))
    bot._move_observer()
    observer.move.assert_called_once_with(Point2((-5, 0)))
    observer.move.reset_mock()
    bot._wave_tags = {40, 41}
    bot._move_observer()
    observer.move.assert_called_once_with(Point2((45, 0)))


def test_on_step_moves_the_observer_only_with_tech_on(expanding_bot):
    bot = expanding_bot
    for name in ["train_workers", "build_pylons", "build_gas", "build_infrastructure",
                 "research_warpgate", "train_army", "attack"]:
        setattr(bot, name, AsyncMock())
    bot._move_observer = Mock()
    bot.minerals = 0
    asyncio.run(bot.on_step(1))
    bot._move_observer.assert_not_called()
    bot.TECH = True
    asyncio.run(bot.on_step(2))
    bot._move_observer.assert_called_once_with()


# TECH mineral reserve.


def _cost(minerals, vespene):
    return Mock(minerals=minerals, vespene=vespene)


def test_tech_reserve_holds_minerals_for_a_due_item_with_its_gas(tech_bot):
    bot = tech_bot
    bot.calculate_cost = lambda _item: _cost(150, 0)  # the Forge is due
    bot.minerals, bot.vespene = 100, 0
    assert bot._tech_due()[0] == UnitTypeId.FORGE
    assert bot._tech_reserve() is True
    bot.minerals = 150
    assert bot._tech_reserve() is False


def test_tech_reserve_does_not_hold_the_army_for_an_item_short_of_gas(tech_bot):
    bot = tech_bot
    bot.calculate_cost = lambda _item: _cost(275, 100)
    bot.minerals, bot.vespene = 100, 50
    assert bot._tech_reserve() is False


def test_tech_reserve_is_off_before_tech_unlocks(tech_bot):
    bot = tech_bot
    bot.townhalls = Units([_unit(bot, UnitTypeId.NEXUS, 3)], bot)
    bot.calculate_cost = lambda _item: _cost(150, 0)
    bot.minerals, bot.vespene = 0, 0
    assert bot._tech_due() == []
    assert bot._tech_reserve() is False
