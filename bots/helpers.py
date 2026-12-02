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
