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
    async def on_step(self, iteration: int) -> None:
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
            spot = self.townhalls.first.position.towards(self.game_info.map_center, 8)
            await self.build(UnitTypeId.PYLON, near=spot)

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
                worker = self.select_build_worker(geyser.position)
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
            await self.build(UnitTypeId.GATEWAY, near=pylon)
        elif self.structures(UnitTypeId.GATEWAY).ready and not self.structures(
            UnitTypeId.CYBERNETICSCORE
        ):
            if self.can_afford(UnitTypeId.CYBERNETICSCORE):
                await self.build(UnitTypeId.CYBERNETICSCORE, near=pylon)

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
        home = army.closer_than(HOME_RADIUS, rally)
        waiting = home.filter(lambda unit: not unit.is_attacking)
        supply = helpers.army_supply(
            waiting(UnitTypeId.ZEALOT).amount, waiting(UnitTypeId.STALKER).amount
        )
        if helpers.should_attack(supply, ATTACK_SUPPLY):
            for unit in waiting:
                unit.attack(target)
            return
        for unit in waiting.idle.further_than(RALLY_SLACK, rally):
            unit.move(rally)
        # A unit already out on a wave that has run out of orders goes on to the next target.
        for unit in army.further_than(HOME_RADIUS, rally).idle:
            unit.attack(target)
