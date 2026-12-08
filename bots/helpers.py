"""Pure decision helpers for the macro bot. No SC2 imports, so tests run without the game."""
from __future__ import annotations

import math

WORKERS_PER_BASE = 22  # 16 minerals + 6 gas, the standard saturation target


def target_worker_count(bases: int, cap: int = 66) -> int:
    """Workers to build for this many bases, capped (66 is a common macro cap)."""
    return max(0, min(WORKERS_PER_BASE * bases, cap))


def target_gas_buildings(bases: int, gateways: int, per_base: int = 2) -> int:
    """Gas buildings to hold: none before the first gateway, then two per finished base."""
    if gateways <= 0:
        return 0
    return max(0, per_base * bases)


def needs_pylon(supply_left: int, pylons_pending: int, supply_cap: int, threshold: int = 6) -> bool:
    """Build a pylon when supply is tight, nothing is already coming, and we are under 200."""
    return supply_left < threshold and pylons_pending == 0 and supply_cap < 200


def should_attack(army_supply: int, threshold: int) -> bool:
    """Send a wave once the army supply waiting at home reaches the threshold."""
    return army_supply >= threshold


def army_supply(zealots: int, stalkers: int) -> int:
    """Supply used by the army (zealot 2, stalker 2)."""
    return 2 * zealots + 2 * stalkers


def next_wave_supply(
    first: int, later: int, first_wave_sent: bool, wave_alive: int, supply_used: int
) -> int:
    """Waiting army supply needed to send a wave: `first` for the first wave and for
    reinforcements while a wave is still fighting (10 or more supply alive), `later` once the
    wave is dead, and `first` again near the supply cap so the bot cannot wait forever."""
    if not first_wave_sent or wave_alive >= 10 or supply_used >= 190:
        return first
    return later


def wilson_interval(wins: int, games: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a win rate. Used by the experiment pre-registration template."""
    if games <= 0:
        raise ValueError("games must be positive")
    if not 0 <= wins <= games:
        raise ValueError("wins must be in [0, games]")
    p = wins / games
    denom = 1 + z * z / games
    centre = (p + z * z / (2 * games)) / denom
    half = z * math.sqrt(p * (1 - p) / games + z * z / (4 * games * games)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


# Bot version 5 (change 1, economy) decision helpers.
V5_MAX_BASES = 2
V5_WORKER_CAP = 44
V5_EXPAND_SECONDS = 180
V5_EXPAND_MINERALS = 400


def worker_target(townhalls: int, cap: int = V5_WORKER_CAP) -> int:
    """Probes to hold: 22 per townhall (ready plus pending), capped at 44."""
    return max(0, min(WORKERS_PER_BASE * townhalls, cap))


def gateway_cap(townhalls: int) -> int:
    """Gateway limit: 3 on one base, 8 once a second townhall exists."""
    return 8 if townhalls >= 2 else 3


def should_expand(game_seconds: float, minerals: int, townhalls: int, pending: int = 0) -> bool:
    """Take the natural at about 3:00 or with 400 minerals banked, never beyond two bases."""
    if townhalls + pending >= V5_MAX_BASES:
        return False
    return game_seconds >= V5_EXPAND_SECONDS or minerals >= V5_EXPAND_MINERALS


def gas_target(townhalls: int, per_base: int = 2) -> int:
    """Assimilators to hold: two per base."""
    return max(0, per_base * townhalls)
