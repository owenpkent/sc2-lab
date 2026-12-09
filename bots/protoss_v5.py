"""Protoss macro bot, version 5, change 1 (economy).

Version 5, change 1 of notes/plans/bot_v5_toward_level7_2026-12-03.md. Development only, not
evaluated. Version 4 (bots/protoss_macro.py) is the frozen A1 bot and is left untouched.

Changes over v4: natural expansion (2 bases), worker target from townhall count, 2 assimilators
per base, gateway cap 3 then 8, warp gate research and warp-ins, pylons spread over both bases,
distribute_workers every 8th step, rally measured from the townhall nearest the enemy, and a
stable attack target (closest enemy structure to the army centre).
"""
from __future__ import annotations

import math

from sc2.bot_ai import BotAI
from sc2.ids.ability_id import AbilityId
from sc2.ids.buff_id import BuffId
from sc2.ids.unit_typeid import UnitTypeId
from sc2.ids.upgrade_id import UpgradeId
from sc2.position import Point2

from bots import helpers

ATTACK_SUPPLY = 30  # army supply waiting at the rally point at which a wave is sent
RALLY_DISTANCE = 12  # rally point: this far from the townhall nearest the enemy
HOME_RADIUS = 20  # army units within this distance of the rally point count as at home
RALLY_SLACK = 5  # a waiting unit farther than this from the rally point is moved to it
DISTRIBUTE_EVERY = 8  # iterations between distribute_workers calls
EXPAND_RETRY_SECONDS = 5
LATE_NATURAL_SECONDS = 420  # LATE_NATURAL stops waiting for the first wave at this game time
SAVE_NATURAL_SECONDS = 90  # SAVE_FOR_NATURAL gives up this long after it starts saving
DEAD_WAVE_SUPPLY = 10  # a wave with less supply than this alive counts as dead
STALKER_GAS = 100  # STALKERS_FIRST waits for a Stalker's minerals from this much gas
ENOUGH_GAS = 300  # GAS_WHEN_NEEDED adds no third Assimilator with this much gas banked
UPGRADE_GATEWAYS = 3  # UPGRADES starts once this many Gateways and Warpgates exist
UPGRADE_ORDER = (  # UPGRADES: buildings and upgrades, in order; None where nothing is needed first
    (UnitTypeId.FORGE, None),
    (UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1, UnitTypeId.FORGE),
    (UnitTypeId.TWILIGHTCOUNCIL, UnitTypeId.CYBERNETICSCORE),
    (UpgradeId.CHARGE, UnitTypeId.TWILIGHTCOUNCIL),
    (UpgradeId.PROTOSSGROUNDARMORSLEVEL1, UnitTypeId.FORGE),
    (UpgradeId.PROTOSSGROUNDWEAPONSLEVEL2, UnitTypeId.FORGE),
    (UpgradeId.PROTOSSGROUNDARMORSLEVEL2, UnitTypeId.FORGE),
)
LEVEL_TWO = {  # a level 2 upgrade and the level 1 it follows
    UpgradeId.PROTOSSGROUNDWEAPONSLEVEL2: UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1,
    UpgradeId.PROTOSSGROUNDARMORSLEVEL2: UpgradeId.PROTOSSGROUNDARMORSLEVEL1,
}
GAS_HIGH = 300  # GAS_BALANCE: gas Probes move to minerals at this much banked gas
GAS_LOW = 150  # and may go back at this much
CROWDED = 1.5  # but not onto minerals that already have this many times their ideal Probes
CHRONO_ENERGY = 50
CHRONO_PROBES = 20  # CHRONO_BOOST: the Nexus comes first below this many Probes
CHRONO_GAP = 1.0  # game seconds between casts, so the last cast's buff is visible before the next
RESEARCHERS = {UnitTypeId.CYBERNETICSCORE, UnitTypeId.FORGE, UnitTypeId.TWILIGHTCOUNCIL}
GATHER_DISTANCE = 55  # GATHER_FIRST_WAVE: gather this far from the enemy start
GATHER_RADIUS = 8  # a wave unit this close to the gather point has arrived
GATHER_SHARE = 0.9  # attack once this share of the wave has arrived
GATHER_SECONDS = 60  # or this long after the wave left home
VOID_RAY_SUPPLY = 4
ARMY_TYPES = {UnitTypeId.ZEALOT, UnitTypeId.STALKER, UnitTypeId.VOIDRAY}


class ProtossV5(BotAI):
    _step_builders: set[int] = frozenset()  # type: ignore[assignment]
    _wave_tags: set[int] = frozenset()  # type: ignore[assignment]
    _next_expansion_attempt = 0.0
    LATE_NATURAL = True  # no natural Nexus until the first wave is sent or LATE_NATURAL_SECONDS
    _first_wave_sent = False
    FOURTH_GATEWAY = False  # four Gateways on one base once the Core is ready, not three
    VOID_RAYS = True  # from the moment the first wave leaves: one Stargate, Void Rays from it
    GAS_BALANCE = True  # Probes leave gas for minerals while gas is piling up
    _gas_full = False
    CHRONO_BOOST = True  # spend Nexus energy on Probes, then research, then Gateways
    _next_chrono = 0.0
    GATHER_FIRST_WAVE = False  # the first wave gathers short of the enemy, then attacks together
    _gather_point = None  # where the first wave is gathering, None when it is not
    _gather_deadline = 0.0
    SAVE_FOR_NATURAL = False  # once the first wave is dead, spend nothing until the natural is down
    _first_wave_dead = False
    _natural_taken = False
    _saving_since: float | None = None
    GAS_WHEN_NEEDED = True  # no third or later Assimilator while ENOUGH_GAS is banked
    STALKERS_FIRST = True  # with gas banked, wait for a Stalker instead of buying a Zealot
    UPGRADES = True  # research UPGRADE_ORDER from the moment the first wave leaves

    def _pick_builder(self, pos):
        """A Probe for a construction order at `pos` with no construction order yet this step."""
        worker = self.select_build_worker(pos)
        if worker is not None and worker.tag in self._step_builders:
            free = self.workers.filter(
                lambda w: w.tag not in self._step_builders and (w.is_gathering or w.is_idle)
            )
            worker = free.closest_to(pos) if free else None
        if worker is not None:
            self._step_builders = set(self._step_builders) | {worker.tag}
        return worker

    def _release_builder(self, worker) -> None:
        self._step_builders = set(self._step_builders) - {worker.tag}

    async def _build_reserved(self, building, near, worker, **kwargs) -> bool:
        if await self.build(building, near=near, build_worker=worker, **kwargs):
            return True
        self._release_builder(worker)
        return False

    def base_count(self) -> int:
        """Townhalls including ones under construction, with pending Nexus orders counted once."""
        return max(
            self.townhalls.amount,
            self.townhalls.ready.amount + int(self.already_pending(UnitTypeId.NEXUS)),
        )

    def _forward_base(self):
        """The townhall closest to the enemy start, or None with no townhall."""
        if not self.townhalls:
            return None
        return self.townhalls.closest_to(self.enemy_start_locations[0])

    def rally_point(self):
        anchor = self._forward_base()
        anchor = anchor.position if anchor is not None else self.start_location
        return anchor.towards(self.game_info.map_center, RALLY_DISTANCE)

    async def on_step(self, iteration: int) -> None:
        self._step_builders = set()
        if iteration % DISTRIBUTE_EVERY == 0:
            if not self.balance_gas():
                await self.distribute_workers()
        self.chrono_boost()
        await self.expand()
        if not self._saving_for_natural():
            await self.train_workers()
            await self.build_pylons()
            await self.build_gas()
            hold = await self.buy_upgrades() or await self.buy_air()
            if not hold:
                await self.build_infrastructure()
            await self.research_warpgate()
            if not hold:
                await self.train_army()
        await self.attack()

    async def expand(self) -> bool:
        """Try to expand and return whether to reserve minerals for the Nexus this step."""
        if self.LATE_NATURAL and not self._first_wave_sent and self.time < LATE_NATURAL_SECONDS:
            return False
        if (
            self.time < self._next_expansion_attempt
            or not self.workers
            or not helpers.should_expand(self.time, self.minerals, self.base_count())
            or self.already_pending(UnitTypeId.NEXUS)
        ):
            return False
        if not self.can_afford(UnitTypeId.NEXUS):
            return bool(self.townhalls.ready)

        location = await self.get_next_expansion()
        worker = self._pick_builder(location) if location is not None else None
        if worker is not None and await self._build_reserved(
            UnitTypeId.NEXUS,
            location,
            worker,
            max_distance=10,
            random_alternative=False,
            placement_step=1,
        ):
            return False
        self._next_expansion_attempt = self.time + EXPAND_RETRY_SECONDS
        return False

    def _saving_for_natural(self) -> bool:
        """Whether to spend on nothing but the first natural Nexus this step (SAVE_FOR_NATURAL).

        True from the first wave's death until the Nexus is placed (an order under way can still
        fail for lack of minerals), for at most SAVE_NATURAL_SECONDS, once per game."""
        if self.townhalls.amount >= 2:
            self._natural_taken = True
        if (
            not self.SAVE_FOR_NATURAL
            or not self._first_wave_dead
            or self._natural_taken
            or not self.townhalls
            or not self.workers
        ):
            return False
        if self._saving_since is None:
            self._saving_since = self.time
        return self.time - self._saving_since < SAVE_NATURAL_SECONDS

    def _note_first_wave(self, wave_supply: int) -> None:
        if self._first_wave_sent and wave_supply < DEAD_WAVE_SUPPLY:
            self._first_wave_dead = True

    async def train_workers(self) -> None:
        want = helpers.worker_target(self.base_count())
        # Probes inside Assimilators can be absent from the raw unit list.
        remaining = want - self.supply_workers - self.already_pending(UnitTypeId.PROBE)
        for nexus in self.townhalls.ready.idle:
            if remaining <= 0 or not self.can_afford(UnitTypeId.PROBE):
                break
            if nexus.train(UnitTypeId.PROBE):
                remaining -= 1

    async def build_pylons(self) -> None:
        pending = int(self.already_pending(UnitTypeId.PYLON))
        if helpers.needs_pylon(self.supply_left, pending, self.supply_cap) and self.can_afford(
            UnitTypeId.PYLON
        ):
            if self.townhalls:
                anchor = self.townhalls.ready.random_or(self.townhalls.first).position
            else:
                anchor = self.start_location
            spot = anchor.towards(self.game_info.map_center, 8)
            worker = self._pick_builder(spot)
            if worker is not None:
                await self._build_reserved(UnitTypeId.PYLON, spot, worker, random_alternative=True)

    async def build_gas(self) -> None:
        """One assimilator at a time, up to two per base, once a gateway exists (v4 timing)."""
        if not self.structures({UnitTypeId.GATEWAY, UnitTypeId.WARPGATE}):
            return
        want = helpers.gas_target(self.townhalls.ready.amount)
        if self.GAS_WHEN_NEEDED and self.vespene >= ENOUGH_GAS:
            want = min(want, 2)
        if self.gas_buildings.amount >= want or self.already_pending(UnitTypeId.ASSIMILATOR):
            return
        if not self.can_afford(UnitTypeId.ASSIMILATOR):
            return
        for nexus in self.townhalls.ready:
            for geyser in self.vespene_geyser.closer_than(15, nexus):
                if self.gas_buildings.closer_than(1, geyser):
                    continue
                worker = self._pick_builder(geyser.position)
                if worker is None:
                    return
                worker.build_gas(geyser)
                worker.stop(queue=True)
                return

    def _gateway_total(self) -> int:
        return (
            self.structures(UnitTypeId.GATEWAY).amount
            + self.structures(UnitTypeId.WARPGATE).amount
            + int(self.already_pending(UnitTypeId.GATEWAY))
        )

    async def build_infrastructure(self) -> None:
        pylons = self.structures(UnitTypeId.PYLON).ready
        if not pylons:
            return
        pylon = pylons.random
        cap = helpers.gateway_cap(self.townhalls.amount)
        if self.FOURTH_GATEWAY and self.structures(UnitTypeId.CYBERNETICSCORE).ready:
            cap = max(cap, 4)
        if self._gateway_total() < cap and self.can_afford(UnitTypeId.GATEWAY):
            await self._build_with_free_worker(UnitTypeId.GATEWAY, pylon)
        elif (
            not self.structures(UnitTypeId.CYBERNETICSCORE)
            and not self.already_pending(UnitTypeId.CYBERNETICSCORE)
            and self.tech_requirement_progress(UnitTypeId.CYBERNETICSCORE) == 1
            and self.can_afford(UnitTypeId.CYBERNETICSCORE)
        ):
            await self._build_with_free_worker(UnitTypeId.CYBERNETICSCORE, pylon)

    async def _build_with_free_worker(self, building, pylon) -> None:
        worker = self._pick_builder(pylon.position)
        if worker is not None:
            await self._build_reserved(building, pylon, worker)

    async def research_warpgate(self) -> None:
        cores = self.structures(UnitTypeId.CYBERNETICSCORE).ready
        if (
            cores
            and self.already_pending_upgrade(UpgradeId.WARPGATERESEARCH) == 0
            and self.can_afford(UpgradeId.WARPGATERESEARCH)
        ):
            cores.first.research(UpgradeId.WARPGATERESEARCH)
        if self.already_pending_upgrade(UpgradeId.WARPGATERESEARCH) == 1:
            for gateway in self.structures(UnitTypeId.GATEWAY).ready.idle:
                gateway(AbilityId.MORPH_WARPGATE)

    def balance_gas(self) -> bool:
        """GAS_BALANCE: move gas Probes to minerals from GAS_HIGH banked gas down to GAS_LOW.

        True while it holds them there; distribute_workers would send them straight back."""
        if not self.GAS_BALANCE:
            return False
        self._gas_full = self.vespene > (GAS_LOW if self._gas_full else GAS_HIGH - 1)
        bases = self.townhalls.ready
        ideal = sum(base.ideal_harvesters for base in bases)
        if not self._gas_full or self.supply_workers > CROWDED * ideal:
            return False
        fields = [f for f in self.mineral_field if any(f.distance_to(b) < 10 for b in bases)]
        if not fields:
            return False
        gas = self.gas_buildings.tags
        for probe in self.workers:
            field = min(fields, key=probe.distance_to)
            if probe.is_carrying_vespene and (probe.is_returning or probe.is_gathering):
                probe.return_resource()
                probe.gather(field, queue=True)
            elif probe.order_target in gas or probe.is_idle:
                probe.gather(field)
        return True

    def _chrono_target(self, energy: float):
        """The structure to boost, or None: Probes early, then research, then unit production.

        After the first wave minerals are the limit, not Gateways, so energy is kept for research
        (Gateways get it only when a second boost is already banked)."""
        ready = self.structures.ready.filter(
            lambda s: not s.has_buff(BuffId.CHRONOBOOSTENERGYCOST)
        )
        busy = ready.filter(lambda s: not s.is_idle)
        nexus = busy(UnitTypeId.NEXUS)
        if nexus and self.supply_workers < CHRONO_PROBES:
            return nexus.first
        research = busy.of_type(RESEARCHERS)
        if research:
            return research.first
        stargate = busy(UnitTypeId.STARGATE)
        if stargate:
            return stargate.first
        if self._first_wave_sent and energy < 2 * CHRONO_ENERGY:
            return None
        for group in (busy(UnitTypeId.GATEWAY), ready(UnitTypeId.WARPGATE), nexus):
            if group:
                return group.first
        return None

    def chrono_boost(self) -> None:
        """CHRONO_BOOST: one cast at most per CHRONO_GAP."""
        if not self.CHRONO_BOOST or self.time < self._next_chrono:
            return
        casters = self.townhalls.ready.filter(lambda n: n.energy >= CHRONO_ENERGY)
        if not casters:
            return
        caster = casters.first
        target = self._chrono_target(caster.energy)
        if target is None:
            return
        caster(AbilityId.EFFECT_CHRONOBOOSTENERGYCOST, target)
        self._next_chrono = self.time + CHRONO_GAP
        self.note(f"chrono {target.type_id.name}")

    def _next_upgrade(self):
        """The first item of UPGRADE_ORDER that could be ordered now if affordable, else None.

        A building whose order is under way still counts: the minerals must be there on arrival."""
        for item, needs in UPGRADE_ORDER:
            if isinstance(item, UnitTypeId):
                if self.structures(item) or (needs and not self.structures(needs).ready):
                    continue
                return item
            if self.already_pending_upgrade(item) > 0:
                continue
            if item in LEVEL_TWO and (
                self.already_pending_upgrade(LEVEL_TWO[item]) < 1
                or not self.structures(UnitTypeId.TWILIGHTCOUNCIL).ready
            ):
                continue
            if self.structures(needs).ready.idle:
                return item
        return None

    async def buy_upgrades(self) -> bool:
        """UPGRADES: order the next item. True holds minerals for it (its gas is already there)."""
        if (
            not self.UPGRADES
            or not self._first_wave_sent
            or not self.townhalls.ready
            or self._gateway_total() < UPGRADE_GATEWAYS
        ):
            return False
        item = self._next_upgrade()
        if item is None:
            return False
        if isinstance(item, UnitTypeId) and self.already_pending(item):
            return not self.can_afford(item)
        cost = self.calculate_cost(item)
        if self.vespene < cost.vespene:
            return False
        if self.minerals < cost.minerals:
            return True
        if isinstance(item, UnitTypeId):
            pylons = self.structures(UnitTypeId.PYLON).ready
            if pylons:
                await self._build_with_free_worker(item, pylons.random)
        else:
            self.research(item)
        return False

    async def buy_air(self) -> bool:
        """VOID_RAYS: a Stargate, then Void Rays. True holds minerals for the next one, whose gas
        (and supply) is already there."""
        if not self.VOID_RAYS or not self._first_wave_sent:
            return False
        stargates = self.structures(UnitTypeId.STARGATE)
        if not stargates:
            if not self.structures(UnitTypeId.CYBERNETICSCORE).ready:
                return False
            item = UnitTypeId.STARGATE
            if self.already_pending(item):
                return not self.can_afford(item)
        else:
            if not stargates.ready.idle or self.supply_left < VOID_RAY_SUPPLY:
                return False
            item = UnitTypeId.VOIDRAY
        cost = self.calculate_cost(item)
        if self.vespene < cost.vespene:
            return False
        if self.minerals < cost.minerals:
            return True
        if item == UnitTypeId.VOIDRAY:
            stargates.ready.idle.first.train(item)
        else:
            pylons = self.structures(UnitTypeId.PYLON).ready
            if pylons:
                await self._build_with_free_worker(item, pylons.random)
        return False

    def _wait_for_stalker(self) -> bool:
        """STALKERS_FIRST: gas is piling up, so a Gateway waits for 125 minerals, not 100."""
        return (
            self.STALKERS_FIRST
            and self.vespene >= STALKER_GAS
            and bool(self.structures(UnitTypeId.CYBERNETICSCORE).ready)
        )

    async def train_army(self) -> None:
        have_core = bool(self.structures(UnitTypeId.CYBERNETICSCORE).ready)
        for gateway in self.structures(UnitTypeId.GATEWAY).ready.idle:
            if have_core and self.can_afford(UnitTypeId.STALKER):
                gateway.train(UnitTypeId.STALKER)
            elif self.can_afford(UnitTypeId.ZEALOT) and not self._wait_for_stalker():
                gateway.train(UnitTypeId.ZEALOT)
        await self.warp_in_army()

    async def warp_in_army(self) -> None:
        warpgates = self.structures(UnitTypeId.WARPGATE).ready
        pylons = self.structures(UnitTypeId.PYLON).ready
        if not warpgates or not pylons:
            return
        pylon = pylons.closest_to(self.rally_point())
        for warpgate in warpgates:
            unit = UnitTypeId.STALKER if self.can_afford(UnitTypeId.STALKER) else UnitTypeId.ZEALOT
            if not self.can_afford(unit):
                return
            if unit == UnitTypeId.ZEALOT and self._wait_for_stalker():
                return
            abilities = await self.get_available_abilities([warpgate])
            ability = (
                AbilityId.WARPGATETRAIN_STALKER
                if unit == UnitTypeId.STALKER
                else AbilityId.WARPGATETRAIN_ZEALOT
            )
            if ability not in abilities[0]:
                continue
            pos = pylon.position.to2.random_on_distance(4)
            placement = await self.find_placement(ability, pos, placement_step=1)
            if placement is None:
                return
            warpgate.warp_in(unit, placement)

    def attack_target(self, army):
        """Closest enemy structure to the army centre, else the enemy start location."""
        if self.enemy_structures:
            return self.enemy_structures.closest_to(army.center).position
        return self.enemy_start_locations[0]

    def note(self, text: str) -> None:
        """Keep a line for the game summary (scripts/game_log.py)."""
        self.events = [*getattr(self, "events", []), {"t": round(self.time, 1), "text": text}]

    def _ring(self, centre, radius: float) -> list:
        """Pathable points at `radius` from `centre`, every 10 degrees."""
        area = self.game_info.playable_area
        points = [
            Point2((centre.x + radius * math.cos(a), centre.y + radius * math.sin(a)))
            for a in (math.radians(d) for d in range(0, 360, 10))
        ]
        return [
            p
            for p in points
            if area.x <= p.x < area.right - 1
            and area.y <= p.y < area.top - 1
            and self.in_pathing_grid(p)
        ]

    async def find_gather_point(self, start):
        """The point GATHER_DISTANCE from the enemy start that adds least to the walk there.

        None, and no gathering, when the game finds no path through any candidate."""
        enemy = self.enemy_start_locations[0]
        ring = self._ring(enemy, GATHER_DISTANCE)
        goals = self._ring(enemy, 10)
        if not ring or not goals:
            self.note(f"no gather point: {len(ring)} candidates, {len(goals)} goals")
            return None
        home = start.position.to2
        to_goal = await self.client.query_pathings([[home, g] for g in goals])
        reachable = [(d, g) for d, g in zip(to_goal, goals) if d > 0]
        if not reachable:
            self.note(f"no gather point: none of {len(goals)} goals reachable from {home}")
            return None
        goal = min(reachable, key=lambda r: r[0])[1]
        there = await self.client.query_pathings([[home, p] for p in ring])
        onward = await self.client.query_pathings([[p, goal] for p in ring])
        walks = [(a + b, p) for a, b, p in zip(there, onward, ring) if a > 0 and b > 0]
        if not walks:
            self.note(f"no gather point: there {max(there):.0f}, onward {max(onward):.0f}")
            return None
        walk, point = min(walks, key=lambda w: w[0])
        self.note(f"gather point {point}: walk {walk:.0f}, direct {min(reachable)[0]:.0f}")
        return point

    def _gathering(self, wave) -> bool:
        """Whether the first wave is still gathering; ends it on arrival or at the deadline."""
        if self._gather_point is None:
            return False
        arrived = wave.closer_than(GATHER_RADIUS, self._gather_point).amount
        if wave and arrived < GATHER_SHARE * wave.amount and self.time < self._gather_deadline:
            return True
        self.note(f"first wave attacks with {arrived} of {wave.amount} gathered")
        self._gather_point = None
        return False

    @staticmethod
    def _army_supply(units) -> int:
        ground = helpers.army_supply(
            units(UnitTypeId.ZEALOT).amount, units(UnitTypeId.STALKER).amount
        )
        return ground + VOID_RAY_SUPPLY * units(UnitTypeId.VOIDRAY).amount

    async def attack(self) -> None:
        """Gather new units at the rally point and send them as one wave (v4 logic)."""
        army = self.units.of_type(ARMY_TYPES).ready
        if not army:
            self._note_first_wave(0)
            return
        rally = self.rally_point()
        target = self.attack_target(army)
        self._wave_tags = {unit.tag for unit in army if unit.tag in self._wave_tags}
        in_wave = army.filter(lambda unit: unit.tag in self._wave_tags)
        self._note_first_wave(
            self._army_supply(in_wave)
        )
        fresh = army.filter(lambda unit: unit.tag not in self._wave_tags)
        home = fresh.closer_than(HOME_RADIUS, rally)
        waiting = home.filter(lambda unit: not unit.is_attacking)
        supply = self._army_supply(waiting)
        if helpers.should_attack(supply, ATTACK_SUPPLY):
            if self.GATHER_FIRST_WAVE and not self._first_wave_sent:
                self._gather_point = await self.find_gather_point(waiting.first)
                self._gather_deadline = self.time + GATHER_SECONDS
                self.note(f"first wave of {waiting.amount} gathers at {self._gather_point}")
            for unit in waiting:
                unit.attack(self._gather_point or target)
            self._wave_tags = set(self._wave_tags) | {unit.tag for unit in waiting}
            self.note(f"wave sent: {supply} supply")
            self._first_wave_sent = True
            return
        for unit in fresh.idle.further_than(RALLY_SLACK, rally):
            unit.move(rally)
        was_gathering = self._gather_point is not None
        if self._gathering(in_wave):
            return
        for unit in in_wave if was_gathering else in_wave.idle:
            unit.attack(target)
