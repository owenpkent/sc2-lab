"""Minimal Protoss macro bot: workers, pylons, gateways, zealots and stalkers, timed attack."""
from __future__ import annotations

from sc2.bot_ai import BotAI
from sc2.ids.unit_typeid import UnitTypeId

from bots import helpers

ATTACK_SUPPLY = 30  # army supply at which we send everything
MAX_GATEWAYS = 3


class ProtossMacroBot(BotAI):
    async def on_step(self, iteration: int) -> None:
        await self.distribute_workers()
        await self.train_workers()
        await self.build_pylons()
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
        army = self.units.of_type({UnitTypeId.ZEALOT, UnitTypeId.STALKER})
        supply = helpers.army_supply(
            self.units(UnitTypeId.ZEALOT).amount, self.units(UnitTypeId.STALKER).amount
        )
        if not helpers.should_attack(supply, ATTACK_SUPPLY):
            return
        target = self.enemy_structures.random_or(self.enemy_start_locations[0]).position
        for unit in army.idle:
            unit.attack(target)
