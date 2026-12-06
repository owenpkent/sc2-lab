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


def army_supply(zealots: int, stalkers: int, immortals: int = 0) -> int:
    """Supply used by the army (zealot 2, stalker 2, immortal 4)."""
    return 2 * zealots + 2 * stalkers + 4 * immortals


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


# Bot version 5 combat fixes. Every number here is a first guess for development games, not a
# tuned result.
MAJOR_THREAT_SUPPLY = 8  # visible hittable enemy supply near a base that recalls a deployed wave
GAS_SHORT_BELOW = 100  # banked gas under this counts as short of gas
GAS_SHORT_MINERALS_ABOVE = 400  # banked minerals over this mean the shortage is gas, not minerals
GAS_BASE_TARGET = 2  # Assimilators held on two bases while gas is not short
ENEMY_MEMORY_SECONDS = 120  # how long a sighting of the enemy army raises the wave threshold
WAVE_ENEMY_FACTOR = 1.2  # waiting supply wanted per unit of remembered enemy army supply
WAVE_SUPPLY_CAP = 70  # the wave threshold never rises above this, so the bot cannot wait forever


def is_major_threat(supplies, major: float = MAJOR_THREAT_SUPPLY) -> bool:
    """True when the visible hittable threats near a base total at least `major` supply."""
    return sum(supplies) >= major


def gas_by_need_target(
    townhalls: int, gas_buildings: int, gas: int, minerals: int, base: int = GAS_BASE_TARGET
) -> int:
    """Assimilators to hold. One base: gas_target. Two or more: `base`, plus one at a time
    (up to gas_target) while gas is short and minerals are not."""
    full = gas_target(townhalls)
    if townhalls < 2:
        return full
    if gas < GAS_SHORT_BELOW and minerals > GAS_SHORT_MINERALS_ABOVE:
        return max(base, min(full, gas_buildings + 1))
    return min(base, full)


def remembered_enemy_supply(sightings, now: float, window: float = ENEMY_MEMORY_SECONDS) -> float:
    """Largest enemy army supply seen at one moment within the last `window` seconds.

    `sightings` is an iterable of (game_seconds, supply); older ones have aged out."""
    return max((supply for seen, supply in sightings if now - seen <= window), default=0)


def wave_threshold(
    base: float,
    remembered: float,
    factor: float = WAVE_ENEMY_FACTOR,
    cap: float = WAVE_SUPPLY_CAP,
) -> float:
    """Waiting supply that launches a wave: max(base, factor * remembered enemy), at most cap."""
    return min(cap, max(base, factor * remembered))


# Bot version 5 economy switches (EARLY_NATURAL, THIRD_BASE). First guesses, not tuned results.
EARLY_NATURAL_DEADLINE = 180  # game seconds after which the early Nexus reservation ends
THIRD_BASE_PROBES = 38  # Probes wanted before a third Nexus is started
THIRD_BASE_WORKER_CAP = 60  # Probe cap once a third Nexus exists
V5_MAX_BASES_THIRD = 3


def natural_reserved(
    game_seconds: float,
    gateway_placed: bool,
    townhalls: int,
    major_threat: bool,
    deadline: float = EARLY_NATURAL_DEADLINE,
) -> bool:
    """Hold minerals for the natural: first Gateway placed, no second townhall (started or
    ordered) yet, before the deadline, and no major threat at home."""
    return gateway_placed and townhalls < 2 and game_seconds < deadline and not major_threat


def should_take_third(
    ready_townhalls: int,
    townhalls: int,
    probes: int,
    major_threat: bool,
    min_probes: int = THIRD_BASE_PROBES,
) -> bool:
    """Start a third Nexus once the natural is complete, with enough Probes and no major threat.

    `townhalls` counts ones under construction and pending orders; only one third base is taken."""
    return (
        ready_townhalls >= 2
        and townhalls < V5_MAX_BASES_THIRD
        and probes >= min_probes
        and not major_threat
    )


def worker_cap(townhalls: int, third_base: bool) -> int:
    """Probe cap: 60 with a third townhall (started or complete) when THIRD_BASE is on, else 44."""
    if third_base and townhalls >= V5_MAX_BASES_THIRD:
        return THIRD_BASE_WORKER_CAP
    return V5_WORKER_CAP


def side_coordinate(start, target, point) -> float:
    """Signed distance of `point` from the line start->target; positive is the left side.

    Left means counter-clockwise from the start->target direction, with y pointing up."""
    dx, dy = target[0] - start[0], target[1] - start[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return 0.0
    return (dx * (point[1] - start[1]) - dy * (point[0] - start[0])) / length


def flank_waypoint(
    start,
    target,
    side: int,
    is_pathable,
    map_bounds,
    offset_fraction: float = 0.35,
    min_offset: float = 12.0,
    search_radius: int = 8,
):
    """A point off the straight line start->target, for a flanking route; None if there is none.

    The midpoint of start->target is moved perpendicular to the line by
    max(min_offset, offset_fraction * distance). `side` is +1 for left and -1 for right, relative
    to the start->target direction (left is counter-clockwise, y up). The point is clamped into
    `map_bounds` (x0, y0, x1, y1). If `is_pathable(point)` is false, the nearest pathable point
    in rings of up to `search_radius` cells around it is used. Returns an (x, y) tuple, or None
    when start == target or nothing pathable is found."""
    dx, dy = target[0] - start[0], target[1] - start[1]
    distance = math.hypot(dx, dy)
    if distance == 0:
        return None
    offset = max(min_offset, offset_fraction * distance)
    sign = 1 if side >= 0 else -1
    x0, y0, x1, y1 = map_bounds
    x = min(max((start[0] + target[0]) / 2 - sign * dy / distance * offset, x0), x1)
    y = min(max((start[1] + target[1]) / 2 + sign * dx / distance * offset, y0), y1)
    if is_pathable((x, y)):
        return (x, y)
    for radius in range(1, search_radius + 1):
        ring = [
            (i, j)
            for i in range(-radius, radius + 1)
            for j in range(-radius, radius + 1)
            if max(abs(i), abs(j)) == radius
        ]
        for i, j in sorted(ring, key=lambda cell: (cell[0] ** 2 + cell[1] ** 2, cell)):
            point = (x + i, y + j)
            if x0 <= point[0] <= x1 and y0 <= point[1] <= y1 and is_pathable(point):
                return point
    return None


def pincer_delay(start, waypoint, target, speed: float) -> float:
    """Seconds the direct group waits so it meets the flank group: path difference over speed."""
    flank = math.dist(start, waypoint) + math.dist(waypoint, target)
    return max(0.0, (flank - math.dist(start, target)) / speed)


# Bot version 5 BALL, CAUTION and TECH switches. Every number is a first guess for development
# games, not a tuned result.
BALL_EVERY = 4  # BALL runs every this many attack steps
BALL_BASE_RADIUS = 4  # a wave of n units is a ball within BALL_BASE_RADIUS + sqrt(n) cells
BALL_STEP = 6  # cells the ball advances per order toward its goal
BALL_ENGAGE = 12  # an enemy this close to the wave centroid makes the wave fight as one
BALL_GOAL_REACHED = 5  # the centroid is at a goal (waypoint or target) within this distance
CAUTION_RADIUS = 16  # a sieged tank and the enemy army are counted this close to the wave centroid
CAUTION_RATIO = 0.8  # retreat when visible enemy supply is at least this times the wave supply
CAUTION_MEMORY = 30  # game seconds a last-seen sieged tank position is remembered
TECH_MIN_TOWNHALLS = 2  # townhalls (placed or ready) before any tech building is started
IMMORTAL_SUPPLY = 4


def ball_radius(count: int) -> float:
    """Distance from the centroid within which a wave of `count` units counts as grouped."""
    return BALL_BASE_RADIUS + math.sqrt(max(0, count))


def is_straggler(distance: float, count: int) -> bool:
    """True when a unit is farther from the wave centroid than the ball radius."""
    return distance > ball_radius(count)


def ball_step_point(centroid, goal, step: float = BALL_STEP):
    """The point `step` cells from `centroid` toward `goal`, or `goal` itself when it is closer."""
    dx, dy = goal[0] - centroid[0], goal[1] - centroid[1]
    distance = math.hypot(dx, dy)
    if distance <= step:
        return (goal[0], goal[1])
    return (centroid[0] + dx / distance * step, centroid[1] + dy / distance * step)


def caution_retreat(
    tank_distances,
    enemy_supply: float,
    wave_supply: float,
    at_home: bool,
    radius: float = CAUTION_RADIUS,
    ratio: float = CAUTION_RATIO,
) -> bool:
    """Retreat a wave when a (remembered) sieged tank is within `radius` of its centroid and the
    enemy army supply near it is at least `ratio` times the wave's own. Never while defending
    at home. `tank_distances` are the tanks' distances from the wave centroid."""
    if at_home or wave_supply <= 0:
        return False
    if not any(distance <= radius for distance in tank_distances):
        return False
    return enemy_supply >= ratio * wave_supply


def tech_unlocked(core_ready: bool, townhalls: int, minimum: int = TECH_MIN_TOWNHALLS) -> bool:
    """Tech buildings start once the Cybernetics Core is ready and `minimum` townhalls exist."""
    return core_ready and townhalls >= minimum
