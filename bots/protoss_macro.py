"""Minimal Protoss macro bot: workers, pylons, gas, gateways, zealots, stalkers, wave attacks."""
from __future__ import annotations

from sc2.bot_ai import BotAI
from sc2.ids.unit_typeid import UnitTypeId

from bots import helpers

ATTACK_SUPPLY = 30  # army supply waiting at the rally point at which a wave is sent
MAX_GATEWAYS = 3
RALLY_DISTANCE = 12  # rally point: this far from the start location towards the map centre
HOME_RADIUS = 20  # army units within this distance of the rally point count as at home
RALLY_SLACK = 5  # a waiting unit farther than this from the rally point is moved to it
ARMY_TYPES = {UnitTypeId.ZEALOT, UnitTypeId.STALKER}


class ProtossMacroBot(BotAI):
    # Probes given a construction order this step (reset every step): one order per Probe per step,
    # because a later order in the same step would replace the earlier one while the Probe travels.
    _step_builders: set[int] = frozenset()  # type: ignore[assignment]
    # Tags of army units released in a wave (pruned of dead tags every step).
    _wave_tags: set[int] = frozenset()  # type: ignore[assignment]

    def _pick_builder(self, pos):
        """A Probe for a construction order at `pos` that has no construction order yet this step.

        Uses the library selector, then falls back to the nearest other gathering or idle Probe.
        Returns None (the caller defers to a later step) when none is free. Reserves the Probe;
        release it with `_release_builder` if no order is issued.
        """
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
        """Give back a reservation when no construction order was issued."""
        self._step_builders = set(self._step_builders) - {worker.tag}

    async def _build_reserved(self, building, near, worker) -> None:
        """`build()` with a reserved Probe; frees the Probe if no order was queued."""
        if not await self.build(building, near=near, build_worker=worker):
            self._release_builder(worker)

    async def on_step(self, iteration: int) -> None:
        self._step_builders = set()
        await self.distribute_workers()
        await self.train_workers()
        await self.build_pylons()
        await self.build_gas()
        await self.build_infrastructure()
        await self.train_army()
        await self.attack()

    async def train_workers(self) -> None:
        want = helpers.target_worker_count(self.townhalls.amount)
        if self.workers.amount + self.already_pending(UnitTypeId.PROBE) >= want:
            return
        for nexus in self.townhalls.idle:
            if self.can_afford(UnitTypeId.PROBE):
                nexus.train(UnitTypeId.PROBE)

    async def build_pylons(self) -> None:
        pending = int(self.already_pending(UnitTypeId.PYLON))
        if helpers.needs_pylon(self.supply_left, pending, self.supply_cap) and self.can_afford(
            UnitTypeId.PYLON
        ):
            # With no Nexus left (it was destroyed), anchor on the start location so the bot
            # plays on instead of crashing on an empty Units object (bot version 4).
            anchor = self.townhalls.first.position if self.townhalls else self.start_location
            spot = anchor.towards(self.game_info.map_center, 8)
            worker = self._pick_builder(spot)
            if worker is not None:
                await self._build_reserved(UnitTypeId.PYLON, spot, worker)

    async def build_gas(self) -> None:
        """One assimilator at a time, on a free geyser next to a finished nexus."""
        gateways = self.structures(UnitTypeId.GATEWAY).amount
        want = helpers.target_gas_buildings(self.townhalls.ready.amount, gateways)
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

    async def build_infrastructure(self) -> None:
        pylons = self.structures(UnitTypeId.PYLON).ready
        if not pylons:
            return
        pylon = pylons.random
        gateways = self.structures(UnitTypeId.GATEWAY).amount + self.already_pending(
            UnitTypeId.GATEWAY
        )
        if gateways < MAX_GATEWAYS and self.can_afford(UnitTypeId.GATEWAY):
            await self._build_with_free_worker(UnitTypeId.GATEWAY, pylon)
        elif self.structures(UnitTypeId.GATEWAY).ready and not self.structures(
            UnitTypeId.CYBERNETICSCORE
        ):
            if self.can_afford(UnitTypeId.CYBERNETICSCORE):
                await self._build_with_free_worker(UnitTypeId.CYBERNETICSCORE, pylon)

    async def _build_with_free_worker(self, building, pylon) -> None:
        worker = self._pick_builder(pylon.position)
        if worker is not None:
            await self._build_reserved(building, pylon, worker)

    async def train_army(self) -> None:
        have_core = bool(self.structures(UnitTypeId.CYBERNETICSCORE).ready)
        for gateway in self.structures(UnitTypeId.GATEWAY).ready.idle:
            if have_core and self.can_afford(UnitTypeId.STALKER):
                gateway.train(UnitTypeId.STALKER)
            elif self.can_afford(UnitTypeId.ZEALOT):
                gateway.train(UnitTypeId.ZEALOT)

    async def attack(self) -> None:
        """Gather new units at the rally point and send them as one wave, never one at a time."""
        army = self.units.of_type(ARMY_TYPES)
        if not army:
            return
        rally = self.start_location.towards(self.game_info.map_center, RALLY_DISTANCE)
        target = self.enemy_structures.random_or(self.enemy_start_locations[0]).position
        self._wave_tags = {unit.tag for unit in army if unit.tag in self._wave_tags}
        in_wave = army.filter(lambda unit: unit.tag in self._wave_tags)
        fresh = army.filter(lambda unit: unit.tag not in self._wave_tags)
        home = fresh.closer_than(HOME_RADIUS, rally)
        waiting = home.filter(lambda unit: not unit.is_attacking)
        supply = helpers.army_supply(
            waiting(UnitTypeId.ZEALOT).amount, waiting(UnitTypeId.STALKER).amount
        )
        if helpers.should_attack(supply, ATTACK_SUPPLY):
            for unit in waiting:
                unit.attack(target)
            self._wave_tags = set(self._wave_tags) | {unit.tag for unit in waiting}
            return
        # Units never released in a wave gather at the rally point from wherever they are.
        for unit in fresh.idle.further_than(RALLY_SLACK, rally):
            unit.move(rally)
        # Only a unit released in a wave that has run out of orders goes on to the next target.
        for unit in in_wave.idle:
            unit.attack(target)
