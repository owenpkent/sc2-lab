"""ProtossMacroBot decision tests with fakes: no StarCraft II needed."""
import asyncio
from types import SimpleNamespace

from sc2.bot_ai import BotAI
from sc2.ids.unit_typeid import UnitTypeId
from sc2.position import Point2
from sc2.units import Units

from bots.protoss_macro import ATTACK_SUPPLY, ProtossMacroBot

ENEMY = Point2((150, 150))
_LIB = BotAI()  # supplies the distance helpers that Units methods call


class FakeUnit:
    def __init__(self, tag, type_id=UnitTypeId.STALKER, pos=(0, 0), idle=True):
        self.tag = tag
        self.type_id = type_id
        self.position = Point2(pos)
        self.position_tuple = tuple(pos)
        self.is_idle = idle
        self.is_gathering = idle
        self.is_attacking = False
        self.orders = []
        self.calls = []

    def __getitem__(self, i):  # lets the library read a fake as a point
        return self.position_tuple[i]

    def distance_to(self, p):
        return self.position.distance_to(getattr(p, "position", p))

    def distance_to_squared(self, p):
        return self.distance_to(p) ** 2

    def attack(self, target):
        self.calls.append(("attack", target))

    def move(self, target):
        self.calls.append(("move", target))

    def build_gas(self, geyser):
        self.calls.append(("gas", geyser))

    def stop(self, queue=False):
        self.calls.append(("stop", queue))


class Group(Units):
    """A Units list that also answers .amount-style reads the bot makes on structures."""

    def __init__(self, units, bot=None):
        super().__init__(units, _LIB)

    @property
    def ready(self):
        return self


class FakeBot(ProtossMacroBot):
    """Skips BotAI.__init__; serves the few game-state reads the bot makes."""

    def __init__(self, workers=(), units=(), pylons=(), geysers=()):
        self._wave_tags = set()
        self._step_builders = set()
        self.f_workers = Group(list(workers))
        self.f_units = Group(list(units))
        self.f_pylons = Group(list(pylons))
        self.f_geysers = Group(list(geysers))
        self.built = []
        self.build_ok = True
        self.f_supply = (20, 200)

    # game-state reads (properties in BotAI, so overridden at class level)
    workers = property(lambda self: self.f_workers)
    units = property(lambda self: self.f_units)
    start_location = property(lambda self: Point2((0, 0)))
    enemy_start_locations = property(lambda self: [ENEMY])
    enemy_structures = property(lambda self: Group([]))
    game_info = property(lambda self: SimpleNamespace(map_center=Point2((100, 100))))
    townhalls = property(
        lambda self: self.f_townhalls
        if hasattr(self, "f_townhalls")
        else Group([FakeUnit(800, UnitTypeId.NEXUS)])
    )
    vespene_geyser = property(lambda self: self.f_geysers)
    supply_left = property(lambda self: self.f_supply[0])
    supply_cap = property(lambda self: self.f_supply[1])
    gas_buildings = property(lambda self: Group([]))

    def structures(self, type_id=None):
        if type_id == UnitTypeId.PYLON:
            return Group(self.f_pylons)
        if type_id == UnitTypeId.GATEWAY:  # one Gateway placed: gas wanted
            return Group([FakeUnit(600, UnitTypeId.GATEWAY)])
        return Group([])

    def can_afford(self, item, check_supply_cost=True):
        return True

    def already_pending(self, item):
        return 0

    def select_build_worker(self, pos, force=False):
        # Like the library: the nearest worker, blind to orders given earlier this step.
        return self.workers.closest_to(pos) if self.workers else None

    async def build(self, building, near, build_worker=None, **kwargs):
        if not self.build_ok:
            return False  # no valid placement: no order issued
        self.built.append(building)
        build_worker.calls.append(("build", building))
        return True


def _construction_bot(workers):
    geyser = FakeUnit(900, UnitTypeId.VESPENEGEYSER, pos=(5, 5))
    pylon = FakeUnit(700, UnitTypeId.PYLON, pos=(10, 10))
    return FakeBot(workers=workers, pylons=[pylon], geysers=[geyser])


async def _gas_then_gateway(bot):
    bot._step_builders = set()
    await bot.build_gas()
    await bot.build_infrastructure()


def test_one_available_worker_gets_one_construction_order_per_step():
    worker = FakeUnit(1)
    bot = _construction_bot([worker])
    asyncio.run(_gas_then_gateway(bot))
    assert [c[0] for c in worker.calls] == ["gas", "stop"]  # Gateway deferred, gas order kept
    assert bot.built == []


def test_second_construction_goes_to_another_free_worker():
    near, other = FakeUnit(1, pos=(5, 5)), FakeUnit(2, pos=(30, 30))
    bot = _construction_bot([near, other])
    asyncio.run(_gas_then_gateway(bot))
    assert [c[0] for c in near.calls] == ["gas", "stop"]
    assert other.calls == [("build", UnitTypeId.GATEWAY)]


def test_failed_pylon_placement_releases_probe_for_gas():
    worker = FakeUnit(1)
    bot = _construction_bot([worker])
    bot.build_ok = False
    bot.f_supply = (0, 15)  # a Pylon is needed

    async def run():
        bot._step_builders = set()
        await bot.build_pylons()
        assert bot._step_builders == set()
        await bot.build_gas()

    asyncio.run(run())
    assert [c[0] for c in worker.calls] == ["gas", "stop"]


def test_pylon_with_no_nexus_left_does_not_crash():
    worker = FakeUnit(1)
    bot = _construction_bot([worker])
    bot.f_townhalls = Group([])
    bot.f_supply = (0, 15)  # a Pylon is needed, and the Nexus is gone

    async def run():
        bot._step_builders = set()
        await bot.build_pylons()

    asyncio.run(run())
    assert not bot.townhalls  # the fake really has no Nexus
    assert bot.built == [UnitTypeId.PYLON]


def _rally():
    return Point2((0, 0)).towards(Point2((100, 100)), 12)


def test_fresh_stalker_outside_home_is_rallied_not_sent_alone():
    stalker = FakeUnit(1, pos=_rally() + Point2((21, 0)))
    bot = FakeBot(units=[stalker])
    asyncio.run(bot.attack())
    assert stalker.calls == [("move", _rally())]
    assert bot._wave_tags == set()


def test_previous_wave_member_at_same_position_is_retargeted():
    stalker = FakeUnit(1, pos=_rally() + Point2((21, 0)))
    bot = FakeBot(units=[stalker])
    bot._wave_tags = {1}
    asyncio.run(bot.attack())
    assert stalker.calls == [("attack", ENEMY)]


def test_wave_release_records_tags_and_prunes_dead():
    n = ATTACK_SUPPLY // 2 + 1
    zealots = [FakeUnit(i, UnitTypeId.ZEALOT, pos=_rally()) for i in range(1, n + 1)]
    bot = FakeBot(units=zealots)
    bot._wave_tags = {999}  # a dead unit
    asyncio.run(bot.attack())
    assert all(z.calls == [("attack", ENEMY)] for z in zealots)
    assert bot._wave_tags == {z.tag for z in zealots}
