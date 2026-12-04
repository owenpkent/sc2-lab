# Bot version 5: development games log

Every development game of version 5 is listed here as a try (gate 7). None is banked; each goes into
the A3 pre-registration as an exploratory game. Plan: `notes/plans/bot_v5_toward_level7_2026-12-03.md`
(on the a1-freeze branch, PR 12, until merged). Seeds must stay out of the A3 evaluation range.

Platform: Linux build 4.9.2 (Base74741) in WSL, python-sc2 7.3.0, opponent the built-in Terran AI
(RandomBuild), run with `scripts/run_local.py --bot v5`.

## Change 1: economy (commit 4fe7b65)

Natural expansion at about 3:00 (or at 400 minerals), worker target 22 per base up to 44, gateway cap
3 on one base and 8 on two, warpgate research and warp-ins, `distribute_workers` every 8th step,
attack target the closest enemy structure, rally from the base nearest the enemy.

| # | Date | Map | Level | Seed | Result | Length | Workers at 3, 5, 8 min | Peak supply | Peak army supply | Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-03 | AcropolisLE | Hard | default (not passed) | Victory | 11:45 | 24, 28, 48 | 150 | 102 | Expanded; overshoots the 44 worker target. Warp-ins not yet checked. |

For comparison, a version 4 practice game against Harder on 2026-12-03 (seed 7, a loss) had 24
workers at 3, 5 and 8 minutes, peak supply 66 and peak army supply 42.

## Next

- Pass `--seed` explicitly from now on, from the development range (0 to 999, excluding 1 and 999).
  Game 1 above ran without one, so it is not reproducible.
- About 9 more games: Hard, Harder and VeryHard, both maps.
- Check in the replays that gateways become warpgates and that warp-ins happen.
- Fix the worker overshoot (count probes in production against the target per nexus).
