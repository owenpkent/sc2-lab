"""Protoss macro bot, version 5.

Development bot for notes/plans/bot_v5_toward_level7_2026-12-03.md. Version 4
(bots/protoss_macro.py) is the frozen A1 bot.

Changes over v4: natural expansion (2 bases), worker target from townhall count, one opening
Assimilator until the natural is ready, gateway cap 3 then 8, Warpgate research and warp-ins,
Pylons spread over both bases, worker redistribution every 8th step, base defense and wave
retreat, and attack targeting the closest enemy structure to the army centre.

Combat fixes, each behind its own class attribute (all default True; all False reproduces the
previous behaviour):
- DEFENSE_FILTER: a threat counts only if the army can hit it. Flying threats count only with a
  ready Stalker, and then only Stalkers defend. Cloaked threats that cannot be targeted are
  ignored. A deployed wave is recalled only for a major threat (MAJOR_THREAT_SUPPLY).
- GAS_BY_NEED: two Assimilators on two bases, more only while gas is short and minerals are not.
- WAVE_GATE: a wave waits for max(ATTACK_SUPPLY, 1.2 x the largest enemy army seen in the last
  120 seconds), capped at 70 supply.
The new numbers are first guesses for development games, not tuned results.

Combat micro (MICRO, default False; off issues no extra orders): a pass at the end of on_step,
after attack(), that overrides orders only for engaged units (a visible, attackable enemy unit
within weapon range + ENGAGE_MARGIN; workers count only when nothing else is near). Engaged
units focus fire (can-attack first, then lowest health + shield, then tag) without re-issuing an
identical order. A Stalker on weapon cooldown steps 2 cells away from a closer shorter-range
enemy ground unit. A Stalker with no shield and low health retreats to the rally point until
its shield recovers or it is there. All micro numbers are first guesses for development games.

Economy switches (default False; both off reproduces the previous behaviour):
- EARLY_NATURAL: once the first Gateway is placed, minerals are reserved for the natural Nexus
  (Probes and Pylons continue, everything else waits) until it is placed, a major threat is at
  home, or 3:00. The Cybernetics Core then comes before more Gateways.
- THIRD_BASE: a third Nexus once the natural is ready, with 38 Probes and no major threat; the
  Probe cap is 60 while a third townhall exists and 44 otherwise.

Wave switches (default False; off issues no extra orders):
- BALL: a launched wave moves as one group, in ATTACK_PATHS direct and rotate only (pincer and
  raid fail closed with a ValueError). Every BALL_EVERY steps, a wave that is not engaged sends
  units farther than 4 + sqrt(n) cells from its centroid to the centroid and attack-moves the rest
  6 cells toward the goal (the rotate waypoint, then the target). An enemy non-structure unit
  within 12 cells of the centroid, or any wave unit attacking, engages the wave: everyone
  attack-moves to the closest enemy. MICRO still overrides individual targets afterwards.
- CAUTION: a live wave retreats like the loss retreat when a sieged tank (seen now or in the last
  30 game seconds) is within 16 cells of its centroid and the visible enemy army supply there is
  at least 0.8 times the wave's supply. Never for a wave within DEFENSE_RADIUS of a townhall.
- TECH: once the Cybernetics Core is ready and 2 townhalls exist, one Forge (Ground Weapons 1,
  then Ground Armor 1), one Twilight Council (Charge) and one Robotics Facility (one Observer
  alive, then Immortals, ahead of Gateway units). The Observer follows the wave, else the rally.
  Immortals are wave members (ARMY_TYPES) and count 4 supply.
All BALL, CAUTION and TECH numbers are first guesses for development games, not tuned results.
"""
from __future__ import annotations

import math

from sc2.bot_ai import BotAI
from sc2.ids.ability_id import AbilityId
from sc2.ids.unit_typeid import UnitTypeId
from sc2.ids.upgrade_id import UpgradeId
from sc2.position import Point2

from bots import helpers

ATTACK_SUPPLY = 30  # army supply waiting at the rally point at which a wave is sent
RALLY_DISTANCE = 12  # rally point: this far from the townhall nearest the enemy
HOME_RADIUS = 20  # army units within this distance of the rally point count as at home
BALL_SLACK = 2  # the Observer re-orders only when this far from its goal
RALLY_SLACK = 5  # a waiting unit farther than this from the rally point is moved to it
DEFENSE_RADIUS = 18
DEFENSE_DEPTH = 6  # Rally on the home side of the natural.
RETREAT_LOSS_FRACTION = 0.25
DISTRIBUTE_EVERY = 8  # iterations between distribute_workers calls
EXPAND_RETRY_SECONDS = 5
PINCER_SPEED = 2.8  # ground speed (cells per second) for the pincer delay; a first guess
RAID_SIZE = 4  # Stalkers in a raid group
RAID_MIN_DISTANCE = 15  # a raid townhall must be at least this far from the main target
ATTACK_MODES = ("direct", "rotate", "pincer", "raid")
BALL_MODES = ("direct", "rotate")
# Micro numbers are first guesses for development games, not tuned results.
ENGAGE_MARGIN = 3  # a unit is engaged with an enemy within its weapon range plus this
KITE_COOLDOWN = 5  # weapon_cooldown (game loops) above which a Stalker may step back
KITE_BUFFER = 1  # kite when the enemy is within its own range plus this
KITE_STEP = 2  # cells a kiting Stalker moves directly away from the enemy
HURT_FRACTION = 0.35  # a Stalker without shield below this health fraction pulls back
HURT_RELEASE_SHIELD = 0.5  # a hurt Stalker rejoins at this shield fraction
TOWNHALL_TYPES = {
    UnitTypeId.COMMANDCENTER, UnitTypeId.COMMANDCENTERFLYING, UnitTypeId.ORBITALCOMMAND,
    UnitTypeId.ORBITALCOMMANDFLYING, UnitTypeId.PLANETARYFORTRESS, UnitTypeId.NEXUS,
    UnitTypeId.HATCHERY, UnitTypeId.LAIR, UnitTypeId.HIVE,
}
ARMY_TYPES = {UnitTypeId.ZEALOT, UnitTypeId.STALKER, UnitTypeId.IMMORTAL}
WORKER_TYPES = {
    UnitTypeId.PROBE, UnitTypeId.SCV, UnitTypeId.MULE, UnitTypeId.DRONE, UnitTypeId.DRONEBURROWED,
}


class ProtossV5(BotAI):
    _step_builders: set[int] = frozenset()  # type: ignore[assignment]
    _wave_tags: set[int] = frozenset()  # type: ignore[assignment]
    _wave_peak = 0
    _retreat_tags: set[int] = frozenset()  # type: ignore[assignment]
    _raid_tags: set[int] = frozenset()  # type: ignore[assignment]
    _raid_peak = 0  # raid group size at launch
    _raid_count = 0
    _wave_count = 0  # waves launched, in every mode
    _hold_until: dict = {}  # pincer main group: unit tag -> game seconds it is released
    _next_expansion_attempt = 0.0
    _defense_base = None
    _major_threat_any = False
    _defense_threats: tuple = ()  # hittable threats near the defense base this step
    _enemy_sightings: list = []  # (game seconds, enemy army supply) for the wave gate
    DEFENSE_FILTER = True
    GAS_BY_NEED = True
    WAVE_GATE = True
    EARLY_NATURAL = False
    THIRD_BASE = False
    MICRO = False
    _hurt_tags: set[int] = frozenset()  # type: ignore[assignment]
    ATTACK_PATHS = "direct"
    BALL = False
    CAUTION = False
    TECH = False
    _ball_tick = 0
    _wave_waypoint = None  # rotate flank waypoint of the live wave, until the centroid reaches it
    _wave_target = None  # attack target of the live wave at launch
    _sieged_tanks: dict = {}  # tag -> (game seconds seen, position) of sieged tanks

    def _check_attack_mode(self) -> None:
        if self.ATTACK_PATHS not in ATTACK_MODES:
            raise ValueError(
                f"unknown ATTACK_PATHS {self.ATTACK_PATHS!r}; choose from {ATTACK_MODES}"
            )
        if self.BALL and self.ATTACK_PATHS not in BALL_MODES:
            raise ValueError(
                f"BALL supports ATTACK_PATHS {BALL_MODES} only, not {self.ATTACK_PATHS!r}"
            )

    async def on_start(self) -> None:
        self._check_attack_mode()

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

    def _unit_supply(self, unit) -> float:
        """Supply cost of an enemy unit from the game data."""
        data = self.game_data.units.get(unit.type_id.value)
        return data._proto.food_required if data is not None else 0

    def _find_defense_base(self):
        self._defense_threats = ()
        self._major_threat_any = False
        if not self.townhalls or not self.enemy_units:
            return None
        can_hit_air = None
        if self.DEFENSE_FILTER and any(unit.is_flying for unit in self.enemy_units):
            can_hit_air = bool(self.units(UnitTypeId.STALKER).ready)
        threats = self.enemy_units.filter(
            lambda unit: unit.type_id not in WORKER_TYPES
            and unit.can_attack_ground
            and (
                not self.DEFENSE_FILTER
                or (
                    not (unit.is_cloaked and not unit.can_be_attacked)
                    and (can_hit_air or not unit.is_flying)
                )
            )
        )
        threatened = self.townhalls.filter(lambda nexus: threats.closer_than(DEFENSE_RADIUS, nexus))
        if not threatened:
            return None
        self._major_threat_any = any(
            helpers.is_major_threat(
                self._unit_supply(unit) for unit in threats.closer_than(DEFENSE_RADIUS, nexus)
            )
            for nexus in threatened
        )
        if self.DEFENSE_FILTER:
            # A base facing a major threat comes first; the distance to the start breaks ties.
            major = threatened.filter(
                lambda nexus: helpers.is_major_threat(
                    self._unit_supply(unit) for unit in threats.closer_than(DEFENSE_RADIUS, nexus)
                )
            )
            threatened = major or threatened
        base = threatened.closest_to(self.start_location)
        self._defense_threats = tuple(threats.closer_than(DEFENSE_RADIUS, base))
        return base

    def _observe_enemy_army(self) -> None:
        """Remember the enemy army supply visible now, and forget sightings past the window."""
        now = self.time
        seen = sum(
            self._unit_supply(unit)
            for unit in self.enemy_units
            if unit.type_id not in WORKER_TYPES and unit.is_visible  # not fog snapshots
        )
        kept = [s for s in self._enemy_sightings if now - s[0] <= helpers.ENEMY_MEMORY_SECONDS]
        if seen > 0:
            kept.append((now, seen))
        self._enemy_sightings = kept

    def rally_point(self):
        return self._rally_for(self._defense_base)

    def _rally_for(self, defense_base):
        """Rally point with the given base under defense, or the normal one for None."""
        base = defense_base or self._forward_base()
        if base is not None and base.position != self.start_location:
            return base.position.towards(self.start_location, DEFENSE_DEPTH, limit=True)
        distance = DEFENSE_DEPTH if defense_base is not None else RALLY_DISTANCE
        return self.start_location.towards(self.game_info.map_center, distance)

    async def on_step(self, iteration: int) -> None:
        self._step_builders = set()
        if iteration % DISTRIBUTE_EVERY == 0:
            await self.distribute_workers()
        self._observe_enemy_army()
        self._defense_base = self._find_defense_base()
        if self._early_natural_reserved():
            await self.expand()
            if self._early_natural_reserved():
                await self.train_workers()
                await self.build_pylons()
            else:
                # The Nexus was just ordered: spend normally, once, in the same step.
                await self._spend()
        elif (
            self._defense_base is not None and not self._third_base_due()
        ) or not await self.expand():
            # A defense base skips expansion (the legacy rule), except for a due third base,
            # which only a major threat at any threatened base holds back.
            await self._spend()
        await self.attack()
        if self.MICRO:
            self._micro()
        if self.TECH:
            self._move_observer()

    @staticmethod
    def _in_reach(unit, enemy, bonus: float = 0) -> bool:
        """Whether `unit` can hit `enemy` at its weapon range plus `bonus` (radii included)."""
        if enemy.is_flying:
            if not unit.can_attack_air:
                return False
            reach = unit.air_range
        else:
            if not unit.can_attack_ground:
                return False
            reach = unit.ground_range
        gap = unit.position.distance_to(enemy.position)
        return gap <= reach + unit.radius + enemy.radius + bonus

    def _kite_spot(self, unit, enemies):
        """A pathable point KITE_STEP cells directly away from the closest enemy ground unit with
        a shorter range that is within its range + KITE_BUFFER, or None when not to kite."""
        close = []
        for enemy in enemies:
            if enemy.is_flying or not enemy.can_attack_ground:
                continue
            if enemy.ground_range >= unit.ground_range:
                continue
            gap = unit.position.distance_to(enemy.position)
            if gap <= enemy.ground_range + enemy.radius + unit.radius + KITE_BUFFER:
                close.append((gap, enemy.tag, enemy))
        if not close:
            return None
        gap, _, enemy = min(close, key=lambda item: item[:2])
        if gap <= 0:
            return None
        dx = (unit.position.x - enemy.position.x) / gap
        dy = (unit.position.y - enemy.position.y) / gap
        for step in (KITE_STEP, KITE_STEP / 2):
            spot = Point2((unit.position.x + dx * step, unit.position.y + dy * step))
            if self.in_pathing_grid(spot):
                return spot
        return None

    def _micro(self) -> None:
        """Focus fire, Stalker kiting and hurt Stalker pull-back for engaged units (MICRO)."""
        army = self.units.of_type(ARMY_TYPES).ready
        live = {unit.tag for unit in army}
        self._hurt_tags = {tag for tag in self._hurt_tags if tag in live}
        if not army:
            return
        rally = self.rally_point()
        enemies = [
            enemy
            for enemy in self.enemy_units
            if enemy.is_visible and not (enemy.is_cloaked and not enemy.can_be_attacked)
        ]
        for unit in army:
            if unit.tag in self._hurt_tags:
                if (
                    unit.shield_percentage >= HURT_RELEASE_SHIELD
                    or unit.position.distance_to(rally) <= RALLY_SLACK
                ):
                    self._hurt_tags = set(self._hurt_tags) - {unit.tag}
                else:
                    unit.move(rally)
                    continue
            if unit.tag in self._retreat_tags:
                continue
            near = [enemy for enemy in enemies if self._in_reach(unit, enemy, ENGAGE_MARGIN)]
            near = [enemy for enemy in near if enemy.type_id not in WORKER_TYPES] or near
            if not near:
                continue
            stalker = unit.type_id == UnitTypeId.STALKER
            if (
                stalker
                and unit.shield == 0
                and unit.health_percentage < HURT_FRACTION
                and unit.position.distance_to(rally) > RALLY_SLACK
            ):
                self._hurt_tags = set(self._hurt_tags) | {unit.tag}
                unit.move(rally)
                continue
            if stalker and unit.weapon_cooldown > KITE_COOLDOWN:
                spot = self._kite_spot(unit, near)
                if spot is not None:
                    unit.move(spot)
                    continue
            in_range = [enemy for enemy in near if self._in_reach(unit, enemy)]
            if not in_range:
                continue
            best = min(
                in_range,
                key=lambda enemy: (
                    not (enemy.can_attack if stalker else enemy.can_attack_ground),
                    enemy.health + enemy.shield,
                    enemy.tag,
                ),
            )
            if unit.order_target != best.tag:
                unit.attack(best)

    async def _spend(self) -> None:
        await self.train_workers()
        await self.build_pylons()
        await self.build_gas()
        await self.build_infrastructure()
        await self.research_warpgate()
        if self.TECH:
            await self.build_tech()
            self.research_tech()
            self.train_robotics()
            if self._tech_reserve():
                return  # minerals are held for a due TECH item this step
        await self.train_army()

    def _major_threat_home(self) -> bool:
        return self._defense_base is not None and helpers.is_major_threat(
            self._unit_supply(unit) for unit in self._defense_threats
        )

    def _early_natural_reserved(self) -> bool:
        """EARLY_NATURAL: minerals are held for the natural Nexus this step."""
        if not self.EARLY_NATURAL:
            return False
        gateway = bool(self.structures({UnitTypeId.GATEWAY, UnitTypeId.WARPGATE})) or bool(
            self.already_pending(UnitTypeId.GATEWAY)
        )
        return helpers.natural_reserved(
            self.time, gateway, self.base_count(), self._major_threat_home()
        )

    def _third_base_due(self) -> bool:
        return self.THIRD_BASE and helpers.should_take_third(
            self.townhalls.ready.amount,
            self.base_count(),
            self.supply_workers,
            self._major_threat_any or self._major_threat_home(),
        )

    async def expand(self) -> bool:
        """Try to expand and return whether to reserve minerals for the Nexus this step."""
        if (
            self.time < self._next_expansion_attempt
            or not self.workers
            or not (
                self._early_natural_reserved()
                or helpers.should_expand(self.time, self.minerals, self.base_count())
                or self._third_base_due()
            )
            or self.already_pending(UnitTypeId.NEXUS)
        ):
            return False
        if not self.can_afford(UnitTypeId.NEXUS):
            # A base with no mineral harvesters needs to recover before it can save.
            return any(nexus.assigned_harvesters > 0 for nexus in self.townhalls.ready)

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

    async def train_workers(self) -> None:
        base_count = self.base_count()
        # The cap counts townhalls that exist, not a Probe still travelling to build one.
        cap = helpers.worker_cap(self.townhalls.amount, self.THIRD_BASE)
        want = helpers.worker_target(base_count, cap)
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
        """Open with one Assimilator, then allow two per base once two Nexuses are ready."""
        if not self.structures({UnitTypeId.GATEWAY, UnitTypeId.WARPGATE}):
            return
        bases = self.townhalls.ready
        if bases.amount == 1:
            want = 1
        elif self.GAS_BY_NEED:
            want = helpers.gas_by_need_target(
                bases.amount, self.gas_buildings.amount, self.vespene, self.minerals
            )
        else:
            want = helpers.gas_target(bases.amount)
        if self.gas_buildings.amount >= want or self.already_pending(UnitTypeId.ASSIMILATOR):
            return
        if not self.can_afford(UnitTypeId.ASSIMILATOR):
            return
        for nexus in bases:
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
        if self.EARLY_NATURAL and (
            not self.structures(UnitTypeId.CYBERNETICSCORE)
            and not self.already_pending(UnitTypeId.CYBERNETICSCORE)
            and self._gateway_total() >= 1
        ):
            # The Core comes before more Gateways, which the Nexus would otherwise unlock (cap 8),
            # also while the first Gateway is still finishing and the Core is not yet available.
            if (
                self.tech_requirement_progress(UnitTypeId.CYBERNETICSCORE) == 1
                and self.can_afford(UnitTypeId.CYBERNETICSCORE)
            ):
                await self._build_with_free_worker(UnitTypeId.CYBERNETICSCORE, pylon)
            return
        cap = helpers.gateway_cap(self.townhalls.amount)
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

    async def train_army(self) -> None:
        have_core = bool(self.structures(UnitTypeId.CYBERNETICSCORE).ready)
        for gateway in self.structures(UnitTypeId.GATEWAY).ready.idle:
            if have_core and self.can_afford(UnitTypeId.STALKER):
                gateway.train(UnitTypeId.STALKER)
            elif self.can_afford(UnitTypeId.ZEALOT):
                gateway.train(UnitTypeId.ZEALOT)
        await self.warp_in_army()

    async def warp_in_army(self) -> None:
        warpgates = self.structures(UnitTypeId.WARPGATE).ready
        pylons = self.structures(UnitTypeId.PYLON).ready
        if not warpgates or not pylons or not self.can_afford(UnitTypeId.ZEALOT):
            return
        pylon = pylons.closest_to(self.rally_point())
        abilities_by_gate = await self.get_available_abilities(warpgates)
        for warpgate, abilities in zip(warpgates, abilities_by_gate):
            if AbilityId.WARPGATETRAIN_STALKER in abilities and self.can_afford(UnitTypeId.STALKER):
                unit, ability = UnitTypeId.STALKER, AbilityId.WARPGATETRAIN_STALKER
            elif AbilityId.WARPGATETRAIN_ZEALOT in abilities and self.can_afford(UnitTypeId.ZEALOT):
                unit, ability = UnitTypeId.ZEALOT, AbilityId.WARPGATETRAIN_ZEALOT
            else:
                continue
            pos = pylon.position.to2.random_on_distance(4)
            placement = await self.find_placement(ability, pos, placement_step=1)
            if placement is None:
                return
            warpgate.warp_in(unit, placement)

    def _tech_unlocked(self) -> bool:
        return helpers.tech_unlocked(
            bool(self.structures(UnitTypeId.CYBERNETICSCORE).ready), self.townhalls.amount
        )

    async def build_tech(self) -> None:
        """TECH: one Forge, one Twilight Council and one Robotics Facility near a ready Pylon."""
        pylons = self.structures(UnitTypeId.PYLON).ready
        if not pylons or not self._tech_unlocked():
            return
        for building in (
            UnitTypeId.FORGE, UnitTypeId.TWILIGHTCOUNCIL, UnitTypeId.ROBOTICSFACILITY
        ):
            if (
                not self.structures(building)
                and not self.already_pending(building)
                and self.can_afford(building)
            ):
                await self._build_with_free_worker(building, pylons.random)

    def research_tech(self) -> None:
        """TECH: Ground Weapons 1 then Ground Armor 1 from the Forge, Charge from the Twilight."""
        for forge in self.structures(UnitTypeId.FORGE).ready.idle:
            for upgrade in (
                UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1,
                UpgradeId.PROTOSSGROUNDARMORSLEVEL1,
            ):
                if self.already_pending_upgrade(upgrade) == 0:
                    if self.can_afford(upgrade):
                        forge.research(upgrade)
                    break
        for twilight in self.structures(UnitTypeId.TWILIGHTCOUNCIL).ready.idle:
            if self.already_pending_upgrade(UpgradeId.CHARGE) == 0 and self.can_afford(
                UpgradeId.CHARGE
            ):
                twilight.research(UpgradeId.CHARGE)

    def train_robotics(self) -> None:
        """TECH: an idle Robotics Facility makes one Observer (one alive), then Immortals."""
        for robo in self.structures(UnitTypeId.ROBOTICSFACILITY).ready.idle:
            observers = self.units(UnitTypeId.OBSERVER).amount + int(
                self.already_pending(UnitTypeId.OBSERVER)
            )
            unit = UnitTypeId.IMMORTAL if observers else UnitTypeId.OBSERVER
            if self.can_afford(unit):
                robo.train(unit)

    def _tech_due(self) -> list:
        """TECH items that would be ordered now if affordable: building, unit or upgrade ids."""
        due: list = []
        if not self._tech_unlocked():
            return due
        if self.structures(UnitTypeId.PYLON).ready:
            for building in (
                UnitTypeId.FORGE, UnitTypeId.TWILIGHTCOUNCIL, UnitTypeId.ROBOTICSFACILITY
            ):
                if not self.structures(building) and not self.already_pending(building):
                    due.append(building)
        if self.structures(UnitTypeId.FORGE).ready.idle:
            for upgrade in (
                UpgradeId.PROTOSSGROUNDWEAPONSLEVEL1, UpgradeId.PROTOSSGROUNDARMORSLEVEL1,
            ):
                if self.already_pending_upgrade(upgrade) == 0:
                    due.append(upgrade)
                    break
        if self.structures(UnitTypeId.TWILIGHTCOUNCIL).ready.idle and (
            self.already_pending_upgrade(UpgradeId.CHARGE) == 0
        ):
            due.append(UpgradeId.CHARGE)
        if self.structures(UnitTypeId.ROBOTICSFACILITY).ready.idle:
            due.append(UnitTypeId.IMMORTAL)
        return due

    def _tech_reserve(self) -> bool:
        """TECH: hold Gateway minerals when a due item has its gas but not its minerals.

        Without this, eight Gateways spend every mineral each step and the Robotics Facility,
        Forge and Twilight Council starve. Items short of gas do not hold the army back."""
        for item in self._tech_due():
            cost = self.calculate_cost(item)
            if self.vespene >= cost.vespene and self.minerals < cost.minerals:
                return True
        return False

    def _move_observer(self) -> None:
        """TECH: the Observer goes to the live wave's centroid, else to the rally point."""
        observers = self.units(UnitTypeId.OBSERVER)
        if not observers:
            return
        wave = self.units.of_type(ARMY_TYPES).ready.filter(lambda unit: unit.tag in self._wave_tags)
        goal = wave.center if wave else self.rally_point()
        for observer in observers:
            if observer.position.distance_to(goal) > BALL_SLACK:
                observer.move(goal)

    def attack_target(self, army):
        """Closest enemy structure to the army centre, else the enemy start location."""
        if self.enemy_structures:
            return self.enemy_structures.closest_to(army.center).position
        return self.enemy_start_locations[0]

    def _defend_filtered(self, army, rally):
        """Send the units that can hit the threat to defend; return (the rest, their rally).

        Ground threats call everyone, air-only threats call Stalkers. A deployed wave is recalled
        only for a major threat; otherwise only units outside the wave defend."""
        ground = any(not unit.is_flying for unit in self._defense_threats)
        major = helpers.is_major_threat(self._unit_supply(unit) for unit in self._defense_threats)
        defenders = army if ground else army(UnitTypeId.STALKER)
        if not major:
            defenders = defenders.filter(
                lambda unit: unit.tag not in self._wave_tags and unit.tag not in self._raid_tags
            )
        for unit in defenders:
            unit.attack(rally)
        rest = army.filter(lambda unit: unit.tag not in defenders.tags)
        # Defending comes first: units sent to defend stop retreating, the others keep going.
        self._retreat_tags = {tag for tag in self._retreat_tags if tag not in defenders.tags}
        if major:
            # Only live wave members that are actually recalled lower the peak.
            recalled = {tag for tag in self._wave_tags if tag in defenders.tags}
            self._wave_tags = {tag for tag in self._wave_tags if tag not in recalled}
            self._wave_peak = max(0, self._wave_peak - len(recalled))
            self._raid_tags = {tag for tag in self._raid_tags if tag not in defenders.tags}
        if ground:
            return rest, rally
        return rest, self._rally_for(None)

    async def attack(self) -> None:
        """Defend threatened bases or gather ready units for an attack wave."""
        self._check_attack_mode()
        if self.CAUTION:
            self._observe_sieged_tanks()
        army = self.units.of_type(ARMY_TYPES).ready
        if not army:
            self._reset_groups()
            return
        rally = self.rally_point()
        if self._defense_base is not None:
            if not self.DEFENSE_FILTER:
                for unit in army:
                    unit.attack(rally)
                self._reset_groups()
                return
            army, rally = self._defend_filtered(army, rally)
            if not army:
                self._reset_groups()
                return
        self._wave_tags = {unit.tag for unit in army if unit.tag in self._wave_tags}
        self._hold_until = {
            tag: when for tag, when in self._hold_until.items() if tag in self._wave_tags
        }
        self._raid_tags = {unit.tag for unit in army if unit.tag in self._raid_tags}
        if self._raid_tags and len(self._raid_tags) <= self._raid_peak / 2:
            for unit in army.filter(lambda unit: unit.tag in self._raid_tags):
                unit.move(rally)
            self._raid_tags = set()
            self._raid_peak = 0
        in_wave = army.filter(lambda unit: unit.tag in self._wave_tags)
        if not in_wave:
            self._wave_peak = 0
        elif in_wave.amount <= self._wave_peak * (1 - RETREAT_LOSS_FRACTION) or (
            self.CAUTION and self._caution_retreat(in_wave)
        ):
            for unit in in_wave:
                unit.move(rally)
            self._retreat_tags = set(in_wave.tags)
            self._wave_tags = set()
            self._wave_peak = 0
            self._hold_until = {}
            return

        # A retreating unit has regrouped once it is at the rally, or idle within the home radius.
        retreating = army.filter(lambda unit: unit.tag in self._retreat_tags)
        regrouped = retreating.closer_than(RALLY_SLACK, rally).tags | retreating.idle.closer_than(
            HOME_RADIUS, rally
        ).tags
        self._retreat_tags = {tag for tag in retreating.tags if tag not in regrouped}
        retreating = retreating.filter(lambda unit: unit.tag in self._retreat_tags)

        target = self.attack_target(army)
        released = {tag for tag, when in self._hold_until.items() if self.time >= when}
        for unit in in_wave.filter(lambda unit: unit.tag in released):
            unit.attack(target)  # the pincer main group goes in
        self._hold_until = {t: w for t, w in self._hold_until.items() if t not in released}
        self._raid_upkeep(army, rally)
        fresh = army.filter(
            lambda unit: unit.tag not in self._wave_tags
            and unit.tag not in self._retreat_tags
            and unit.tag not in self._raid_tags
        )
        home = fresh.closer_than(HOME_RADIUS, rally)
        waiting = home.filter(lambda unit: not unit.is_attacking)
        supply = helpers.army_supply(
            waiting(UnitTypeId.ZEALOT).amount,
            waiting(UnitTypeId.STALKER).amount,
            immortals=waiting(UnitTypeId.IMMORTAL).amount,
        )
        threshold = ATTACK_SUPPLY
        if self.WAVE_GATE:
            remembered = helpers.remembered_enemy_supply(self._enemy_sightings, self.time)
            threshold = helpers.wave_threshold(ATTACK_SUPPLY, remembered)
        if helpers.should_attack(supply, threshold):
            waiting = self._launch_wave(waiting, rally, target)
            self._wave_tags = set(self._wave_tags) | {unit.tag for unit in waiting}
            self._wave_peak = max(self._wave_peak, len(self._wave_tags))
            return
        for unit in (fresh.idle + retreating.idle).further_than(RALLY_SLACK, rally):
            unit.move(rally)
        if self.BALL:
            self._ball_step(in_wave, target)
            return
        for unit in in_wave.idle:
            if unit.tag not in self._hold_until and unit.tag not in released:
                unit.attack(target)

    def _observe_sieged_tanks(self) -> None:
        """CAUTION: remember where sieged tanks were last seen; an unsieged sighting clears one."""
        now = self.time
        tanks = {
            tag: seen
            for tag, seen in self._sieged_tanks.items()
            if now - seen[0] <= helpers.CAUTION_MEMORY
        }
        for enemy in self.enemy_units:
            if not enemy.is_visible:
                continue
            if enemy.type_id == UnitTypeId.SIEGETANKSIEGED:
                tanks[enemy.tag] = (now, enemy.position)
            elif enemy.type_id == UnitTypeId.SIEGETANK:
                tanks.pop(enemy.tag, None)
        self._sieged_tanks = tanks

    def _caution_retreat(self, in_wave) -> bool:
        """Whether the live wave should pull back from sieged tanks it would walk into."""
        if not self._sieged_tanks:
            return False
        centroid = in_wave.center
        tank_distances = [
            centroid.distance_to(position) for _, position in self._sieged_tanks.values()
        ]
        enemy_supply = sum(
            self._unit_supply(enemy)
            for enemy in self.enemy_units
            if enemy.type_id not in WORKER_TYPES
            and enemy.is_visible
            and enemy.position.distance_to(centroid) <= helpers.CAUTION_RADIUS
        )
        wave_supply = helpers.army_supply(
            in_wave(UnitTypeId.ZEALOT).amount,
            in_wave(UnitTypeId.STALKER).amount,
            immortals=in_wave(UnitTypeId.IMMORTAL).amount,
        )
        at_home = any(
            centroid.distance_to(townhall.position) <= DEFENSE_RADIUS for townhall in self.townhalls
        )
        return helpers.caution_retreat(tank_distances, enemy_supply, wave_supply, at_home)

    def _ball_step(self, in_wave, target) -> None:
        """BALL: every BALL_EVERY steps keep the live wave together and move it toward its goal."""
        self._ball_tick += 1
        if not in_wave or self._ball_tick % helpers.BALL_EVERY:
            return
        centroid = in_wave.center
        nearby = [
            enemy
            for enemy in self.enemy_units
            if enemy.is_visible  # enemy_units holds no structures
            and enemy.position.distance_to(centroid) <= helpers.BALL_ENGAGE
        ]
        if nearby:
            closest = min(
                nearby, key=lambda enemy: (enemy.position.distance_to(centroid), enemy.tag)
            )
            for unit in in_wave:
                unit.attack(closest.position)
            return
        if any(unit.is_attacking for unit in in_wave):
            return
        goal = self._wave_target if self._wave_target is not None else target
        waypoint = self._wave_waypoint
        if waypoint is not None and centroid.distance_to(waypoint) <= helpers.BALL_GOAL_REACHED:
            self._wave_waypoint = waypoint = None
        if waypoint is not None:
            goal = waypoint
        elif centroid.distance_to(goal) <= helpers.BALL_GOAL_REACHED:
            for unit in in_wave:
                unit.attack(target)
            return
        step = Point2(helpers.ball_step_point(centroid, goal))
        count = in_wave.amount
        for unit in in_wave:
            if helpers.is_straggler(unit.position.distance_to(centroid), count):
                unit.move(centroid)
            else:
                unit.attack(step)

    def _reset_groups(self) -> None:
        self._wave_tags = set()
        self._wave_peak = 0
        self._retreat_tags = set()
        self._raid_tags = set()
        self._raid_peak = 0
        self._hold_until = {}
        self._wave_waypoint = None
        self._wave_target = None

    def _flank(self, start, target, side: int):
        """A pathable flank waypoint as a Point2, or None (the group then goes direct)."""
        area = self.game_info.playable_area
        bounds = (area.x, area.y, area.x + area.width, area.y + area.height)
        point = helpers.flank_waypoint(
            start, target, side, lambda p: self.in_pathing_grid(Point2(p)), bounds
        )
        return None if point is None else Point2(point)

    @staticmethod
    def _send(units, target, waypoint=None) -> None:
        for unit in units:
            if waypoint is None:
                unit.attack(target)
            else:
                unit.attack(waypoint)
                unit.attack(target, queue=True)

    def _launch_wave(self, waiting, rally, target):
        """Order the waiting units to attack by the ATTACK_PATHS mode; return the wave members."""
        wave_number = self._wave_count
        self._wave_count = wave_number + 1
        mode = self.ATTACK_PATHS
        self._wave_target = target
        self._wave_waypoint = None
        if mode == "rotate" and wave_number % 3:
            waypoint = self._flank(rally, target, 1 if wave_number % 3 == 1 else -1)
            self._wave_waypoint = waypoint
            self._send(waiting, target, waypoint)
        elif mode == "pincer":
            self._launch_pincer(waiting, rally, target, wave_number)
        elif mode == "raid":
            return self._launch_raid(waiting, rally, target)
        else:
            self._send(waiting, target)
        return waiting

    def _launch_pincer(self, waiting, rally, target, wave_number: int) -> None:
        side = 1 if wave_number % 2 == 0 else -1
        waypoint = self._flank(rally, target, side)
        if waypoint is None:
            self._send(waiting, target)
            return
        ranked = sorted(
            waiting,
            key=lambda unit: (
                -side * helpers.side_coordinate(rally, target, unit.position), unit.tag
            ),
        )
        count = math.ceil(len(ranked) / 3)
        self._send(ranked[:count], target, waypoint)
        delay = helpers.pincer_delay(rally, waypoint, target, PINCER_SPEED)
        if delay <= 0:
            self._send(ranked[count:], target)
            return
        release = self.time + delay
        self._hold_until = {**self._hold_until, **{unit.tag: release for unit in ranked[count:]}}

    def _launch_raid(self, waiting, rally, target):
        """Send RAID_SIZE Stalkers to a far townhall; return the rest of the waiting units."""
        stalkers = waiting(UnitTypeId.STALKER)
        townhalls = self.enemy_structures.of_type(TOWNHALL_TYPES).filter(
            lambda unit: unit.position.distance_to(target) >= RAID_MIN_DISTANCE
        )
        if self._raid_tags or stalkers.amount < RAID_SIZE or not townhalls:
            self._send(waiting, target)
            return waiting
        goal = max(
            townhalls, key=lambda unit: (unit.position.distance_to(target), -unit.tag)
        ).position
        side = 1 if self._raid_count % 2 == 0 else -1
        self._raid_count += 1
        group = sorted(stalkers, key=lambda unit: (unit.position.distance_to(goal), unit.tag))
        group = group[:RAID_SIZE]
        self._send(group, goal, self._flank(rally, goal, side))
        self._raid_tags = {unit.tag for unit in group}
        self._raid_peak = len(group)
        rest = waiting.filter(lambda unit: unit.tag not in self._raid_tags)
        self._send(rest, target)
        return rest

    def _raid_upkeep(self, army, rally) -> None:
        """Idle raiders attack the nearest enemy structure, or go home and leave the raid."""
        for unit in army.filter(lambda unit: unit.tag in self._raid_tags and unit.is_idle):
            if self.enemy_structures:
                unit.attack(self.enemy_structures.closest_to(unit).position)
            else:
                unit.move(rally)
                self._raid_tags = self._raid_tags - {unit.tag}
