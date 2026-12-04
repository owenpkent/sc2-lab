# Plan: bot version 5, toward level 7 (2026-12-03)

V5 development is active. The proposed A3 evaluation is pending registration. The goal is
staircase step 2 in [TODO.md](../../TODO.md), winning at level 7 (VeryHard) on both A1 maps.
The benchmark is A1 at L* = 4 from [LEARNINGS #1](../../experiments/LEARNINGS.md).

## Where the bot stands

From A1 (350 evaluation games, Terran built-in AI, Linux build 4.9.2): level 4 passes at 35/50
[0.562, 0.809], level 5 fails at 27/50 [0.404, 0.670], levels 6 and 7 are won 6/50 and 5/50. Level
4 is map-dependent (AcropolisLE 23/25, Simple64 12/25).

The economy changes are merged. The development follow-up adds base defense, recalls deployed waves
after losing at least 25% of their peak unit count, and opens with one Assimilator until the natural
is ready. The 44-supply launch threshold and Forge +1 trials are recorded in the
[development log](bot_v5_devgames.md). The current launch threshold is 30 completed supply.

## Why v4 loses: what the replays show

From the [replay viewer at `0afc3fa`](https://github.com/owenpkent/sc2-lab/tree/0afc3fa60000f39d5304760da8070b76f250c856/scripts/replay_view)
on the practice games of
2026-12-03 (Hard win, Harder loss, VeryHard loss) and the ten A1 audit wins. These are a handful of
games read by eye and from the extracted numbers, not a measured rate.

1. **Economy stops early.** Workers reach 24 around 2:30. The Harder and VeryHard practice losses
   end with 15 and 2 workers, respectively. The bot has no code to build a second Nexus. Its
   worker target is 22 per base (`WORKERS_PER_BASE` in `bots/helpers.py`) and it overshoots to 24.
   `MAX_GATEWAYS = 3` caps production. Across the 13 reviewed replays, peak supply used ranges
   from 64 to 94, with six games above 80.
2. **Attacks are thrown away.** A wave leaves when 30 army supply waits at the rally point
   (`ATTACK_SUPPLY = 30`). In the Harder loss the army climbs to about 40 supply and drops to about
   12 four times: each wave dies and the next is rebuilt from scratch. There is no retreat and no
   defence rule for the units at home.
3. **The army is thin.** Zealots and Stalkers only, no upgrades, no tech. Gas is banked unused
   (up to about 1,200 in the Harder loss), so the bot gathers gas it cannot spend.
4. **No fight control.** Units attack whatever is nearest; no focus fire, no pulling back damaged
   units.

## Changes, in order of expected effect

Expected effect is a judgement from the replays and general play knowledge, not measured.

| # | Change | Addresses | Rough effort |
|---|---|---|---|
| 1 | Expand to the natural at about 3:00; workers to about 44 (two bases); 6 to 8 gateways; warpgate research | Economy (1) | 1 to 2 h |
| 2 | Attack when the army is clearly ahead or near max supply; retreat when a fight is lost; defend the base when attacked | Attacks (2) | 1 to 2 h |
| 3 | Forge with +1 weapons and armour; Robotics Facility with Immortals, later Colossi, against Marines and Marauders | Army (3), gas use | 1 to 2 h |
| 4 | Focus fire; pull back damaged Stalkers | Fights (4) | later |

The A2 candidate (sweep the attack threshold at level 5) tunes only the trigger in change 2 and
would be measured on a bot whose economy is the bigger limit. Proposal: fold A2 into this plan and
revisit a threshold sweep only after changes 1 to 3.

## How to measure without fooling ourselves

- **During development:** after each change, practice games on development seeds (0 to 999,
  excluding 1 and 999 already used) against Hard, Harder and VeryHard, about 10 per level (about 5
  minutes of CPU). Recorded in the next registration's amendments as exploratory games, counted as
  tries, never banked. The frameless-window guard allows these ([OPERATIONS.md](../../OPERATIONS.md)).
- **When version 5 looks better:** a new pre-registered experiment, candidate id A3: version 5
  against version 4 on fresh evaluation seeds at levels 5, 6 and 7 on both A1 maps, games paired by
  seed, map and level. The primary result is the paired difference in win rate per level with an
  interval. Comparing against the previous best tests gate 8. The trial can reuse the A1 harness.
  Allow about 2 hours of CPU for a batch the size of A1's top three levels times two bots. Defer a
  new L* to a ladder evaluation that includes levels 1 to 4 for the same frozen version 5 bot and
  measures consecutive passes from level 1.
- **Overfitting check:** development games and the evaluation use disjoint seeds; any map-specific
  rule is reported, and the A1 map split (Simple64 weaker) is watched.

## Options considered at the start of v5

- **A. Version 5 with changes 1 to 3** (recommended), then A3.
- **B. A2 threshold sweep first**, as registered, bot otherwise unchanged.
- **C. Start from an existing open-source framework** (for example ares-sc2). Needs the licence
  decision in TODO first: ares-sc2 is MIT but requires GPL-3.0 cython-extensions-sc2.
- **D. Change 1 only** (economy), measure, then decide.
