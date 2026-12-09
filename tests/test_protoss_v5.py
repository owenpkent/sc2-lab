"""Bot version 5 (change 1) decision helpers and import checks: no StarCraft II needed."""
import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sc2.bot_ai import BotAI
from sc2.ids.unit_typeid import UnitTypeId
from sc2.ids.upgrade_id import UpgradeId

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


@pytest.mark.parametrize(
    ("changes", "wait"),
    [({}, True), ({"vespene": 99}, False), ({"STALKERS_FIRST": False}, False)],
)
def test_wait_for_stalker_only_with_gas(changes, wait):
    state = dict(STALKERS_FIRST=True, vespene=100,
                 structures=lambda _: SimpleNamespace(ready=[1]))
    assert ProtossV5._wait_for_stalker(SimpleNamespace(**{**state, **changes})) is wait


def _upgrader(minerals, vespene, **changes):
    research, build = Mock(), AsyncMock()
    state = dict(
        UPGRADES=True, _first_wave_sent=True, minerals=minerals, vespene=vespene,
        townhalls=SimpleNamespace(ready=[1]), _gateway_total=lambda: 3,
        _next_upgrade=lambda: UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1, already_pending=lambda _: 0,
        calculate_cost=lambda _: SimpleNamespace(minerals=100, vespene=100), research=research,
        _build_with_free_worker=build,
    )
    return SimpleNamespace(**{**state, **changes}), research


def test_upgrade_holds_minerals_only_when_the_gas_is_there():
    short, research = _upgrader(50, 100)
    assert asyncio.run(ProtossV5.buy_upgrades(short)) is True
    no_gas, _ = _upgrader(50, 50)
    assert asyncio.run(ProtossV5.buy_upgrades(no_gas)) is False
    assert not research.called


def test_upgrade_is_bought_when_affordable():
    bot, research = _upgrader(100, 100)
    assert asyncio.run(ProtossV5.buy_upgrades(bot)) is False
    research.assert_called_once_with(UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1)


@pytest.mark.parametrize(
    "changes", [{"UPGRADES": False}, {"_first_wave_sent": False}, {"_gateway_total": lambda: 2}]
)
def test_upgrades_off(changes):
    bot, research = _upgrader(100, 100, **changes)
    assert asyncio.run(ProtossV5.buy_upgrades(bot)) is False
    assert not research.called


@pytest.mark.parametrize(
    ("gas", "have", "switch", "asks"),
    [(300, 2, True, False), (299, 2, True, True), (300, 1, True, True), (300, 2, False, True)],
)
def test_no_third_assimilator_while_gas_is_banked(gas, have, switch, asks):
    affordable = Mock(return_value=False)
    bot = SimpleNamespace(
        GAS_WHEN_NEEDED=switch, vespene=gas, structures=lambda _: [1], can_afford=affordable,
        townhalls=SimpleNamespace(ready=SimpleNamespace(amount=2)),
        gas_buildings=SimpleNamespace(amount=have), already_pending=lambda _: 0,
    )
    asyncio.run(ProtossV5.build_gas(bot))
    assert affordable.called is asks


class _Wave(list):
    """Distances of wave units from the gather point."""

    amount = property(len)

    def closer_than(self, radius, _):
        return _Wave(d for d in self if d < radius)


@pytest.mark.parametrize(
    ("distances", "seconds", "gathering"),
    [([1] * 8 + [30] * 2, 300, True), ([1] * 9 + [30], 300, False), ([30] * 10, 340, False),
     ([], 300, False)],
)
def test_first_wave_gathers_until_most_arrive_or_time_runs_out(distances, seconds, gathering):
    bot = SimpleNamespace(_gather_point=(1, 1), _gather_deadline=340, time=seconds, note=Mock())
    assert ProtossV5._gathering(bot, _Wave(distances)) is gathering
    assert (bot._gather_point is None) is not gathering


def test_no_gathering_without_a_gather_point():
    bot = SimpleNamespace(_gather_point=None, note=Mock())
    assert ProtossV5._gathering(bot, _Wave([30])) is False
    assert not bot.note.called


@pytest.mark.parametrize(
    ("gateways", "core", "switch", "builds"),
    [(3, True, True, True), (4, True, True, False), (3, False, True, False),
     (3, True, False, False)],
)
def test_fourth_gateway_waits_for_the_core(gateways, core, switch, builds):
    have = {UnitTypeId.CYBERNETICSCORE: [1] if core else []}

    class Found(list):
        ready = property(lambda self: self)
        random = 0

    build = AsyncMock()
    bot = SimpleNamespace(
        FOURTH_GATEWAY=switch, townhalls=SimpleNamespace(amount=1),
        structures=lambda kind: Found(have.get(kind, [1])), _gateway_total=lambda: gateways,
        can_afford=lambda kind: kind == UnitTypeId.GATEWAY, already_pending=lambda _: 0,
        tech_requirement_progress=lambda _: 1, _build_with_free_worker=build,
    )
    asyncio.run(ProtossV5.build_infrastructure(bot))
    assert build.called is builds


class _Units(list):
    ready = property(lambda self: self)
    first = property(lambda self: self[0])

    def filter(self, keep):
        return _Units(u for u in self if keep(u))

    def of_type(self, kinds):
        return _Units(u for u in self if u.type_id in kinds)

    def __call__(self, kind):
        return self.of_type({kind})


def _building(kind, busy=True, boosted=False):
    return SimpleNamespace(type_id=kind, is_idle=not busy, has_buff=lambda _: boosted)


NEXUS, CORE, GATE, WARP, FORGE = (
    UnitTypeId.NEXUS, UnitTypeId.CYBERNETICSCORE, UnitTypeId.GATEWAY, UnitTypeId.WARPGATE,
    UnitTypeId.FORGE,
)


@pytest.mark.parametrize(
    ("buildings", "probes", "sent", "energy", "expected"),
    [
        ([_building(NEXUS), _building(CORE), _building(GATE)], 15, False, 50, NEXUS),
        ([_building(NEXUS), _building(CORE), _building(GATE)], 20, False, 50, CORE),
        ([_building(NEXUS), _building(CORE, boosted=True), _building(GATE)], 22, False, 50, GATE),
        ([_building(WARP, busy=False), _building(CORE, busy=False)], 22, False, 50, WARP),
        ([_building(WARP, busy=False), _building(FORGE)], 22, True, 50, FORGE),
        ([_building(WARP, busy=False)], 22, True, 50, None),
        ([_building(WARP, busy=False)], 22, True, 100, WARP),
        ([_building(NEXUS, busy=False)], 22, False, 50, None),
    ],
)
def test_chrono_target(buildings, probes, sent, energy, expected):
    bot = SimpleNamespace(structures=_Units(buildings), supply_workers=probes,
                          _first_wave_sent=sent)
    target = ProtossV5._chrono_target(bot, energy)
    assert (target and target.type_id) == expected


@pytest.mark.parametrize(
    ("energy", "seconds", "switch", "casts"),
    [(50, 10, True, 1), (49, 10, True, 0), (50, 4, True, 0), (50, 10, False, 0)],
)
def test_chrono_boost_casts_once(energy, seconds, switch, casts):
    nexus = Mock(energy=energy)
    bot = SimpleNamespace(
        CHRONO_BOOST=switch, time=seconds, _next_chrono=5.0, note=Mock(),
        townhalls=SimpleNamespace(ready=_Units([nexus])), _chrono_target=lambda _: _building(CORE),
    )
    ProtossV5.chrono_boost(bot)
    assert nexus.call_count == casts
    assert bot._next_chrono == (seconds + 1.0 if casts else 5.0)


def _miner(gas_bank, full=False, ideal=16, on_gas=True, carrying=False, returning=True,
           switch=True):
    probe = Mock(is_carrying_vespene=carrying, is_returning=returning, is_gathering=False,
                 is_idle=False,
                 order_target=7 if on_gas else 8, distance_to=lambda _: 5.0)
    field = Mock(distance_to=lambda _: 6.0)
    bot = SimpleNamespace(
        GAS_BALANCE=switch, _gas_full=full, vespene=gas_bank, supply_workers=22,
        townhalls=SimpleNamespace(ready=[SimpleNamespace(ideal_harvesters=ideal)]),
        mineral_field=[field], gas_buildings=SimpleNamespace(tags={7}), workers=[probe],
    )
    return ProtossV5.balance_gas(bot), probe, bot


@pytest.mark.parametrize(
    ("bank", "full", "holds"),
    [(299, False, False), (300, False, True), (151, True, True), (150, True, False)],
)
def test_gas_probes_leave_at_the_high_mark_and_may_return_at_the_low_mark(bank, full, holds):
    held, probe, bot = _miner(bank, full)
    assert held is holds and bot._gas_full is holds
    assert probe.gather.called is holds


def test_gas_balance_leaves_mineral_probes_and_crowded_minerals_alone():
    held, probe, _ = _miner(300, on_gas=False)
    assert held and not probe.gather.called
    held, probe, _ = _miner(300, ideal=14)
    assert not held and not probe.gather.called
    assert not _miner(300, switch=False)[0]


def test_a_probe_carrying_gas_delivers_it_first():
    _, probe, _ = _miner(300, carrying=True)
    assert probe.return_resource.called and probe.gather.call_args.kwargs == {"queue": True}


def test_a_probe_carrying_gas_to_a_building_site_is_left_alone():
    _, probe, _ = _miner(300, on_gas=False, carrying=True, returning=False)
    assert not probe.return_resource.called and not probe.gather.called


class _Gates(list):
    ready = property(lambda self: self)
    idle = property(lambda self: self)
    first = property(lambda self: self[0])
    random = property(lambda self: self[0])


def _pilot(minerals, gas, stargate=True, **changes):
    gate, build = Mock(), AsyncMock()
    have = {UnitTypeId.STARGATE: _Gates([gate] if stargate else [])}
    state = dict(
        VOID_RAYS=True, _first_wave_sent=True, minerals=minerals, vespene=gas, supply_left=8,
        structures=lambda kind: have.get(kind, _Gates([1])), already_pending=lambda _: 0,
        calculate_cost=lambda kind: SimpleNamespace(
            minerals=250 if kind == UnitTypeId.VOIDRAY else 150, vespene=150),
        _build_with_free_worker=build,
    )
    return SimpleNamespace(**{**state, **changes}), gate, build


def test_void_ray_is_trained_when_affordable_and_held_for_when_only_minerals_are_short():
    bot, gate, _ = _pilot(250, 150)
    assert asyncio.run(ProtossV5.buy_air(bot)) is False
    gate.train.assert_called_once_with(UnitTypeId.VOIDRAY)
    for minerals, gas, hold in ((249, 150, True), (249, 149, False)):
        bot, gate, _ = _pilot(minerals, gas)
        assert asyncio.run(ProtossV5.buy_air(bot)) is hold
        assert not gate.train.called


def test_stargate_comes_first():
    bot, _, build = _pilot(150, 150, stargate=False)
    assert asyncio.run(ProtossV5.buy_air(bot)) is False
    assert build.call_args.args[0] == UnitTypeId.STARGATE


@pytest.mark.parametrize(
    "changes", [{"VOID_RAYS": False}, {"_first_wave_sent": False}, {"supply_left": 3}]
)
def test_no_air_units(changes):
    bot, gate, build = _pilot(100, 150, **changes)
    assert asyncio.run(ProtossV5.buy_air(bot)) is False
    assert not gate.train.called and not build.called


def test_army_supply_counts_void_rays():
    counts = {UnitTypeId.ZEALOT: 3, UnitTypeId.STALKER: 2, UnitTypeId.VOIDRAY: 2}
    assert ProtossV5._army_supply(lambda kind: SimpleNamespace(amount=counts[kind])) == 18
