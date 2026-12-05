# Bot version 5: development games log

Every development game of version 5 is listed here as a try (gate 7) for the exploratory record in
the candidate A3 pre-registration. See the [v5 plan](bot_v5_toward_level7_2026-12-03.md). Development
seeds must stay out of the evaluation range.

Platform: Linux build 4.9.2 (Base74741) in WSL, python-sc2 7.3.0, opponent the built-in Terran AI
(RandomBuild), run with `scripts/run_local.py --bot v5`.

Map file checksums (SHA-256)

- AcropolisLE (Ladder 2019 Season 2): `7a2788390662e907a4359ca17dd5149fef081a45ec315443d096b637694d753f`
- Simple64 (Melee): `a0ce9f46e9033a4e75b1fb1d9804ad4ad452d843839a3a088a81ec0339783fef`

## Change 1: economy (commit 4fe7b65)

Natural expansion at about 3:00 (or at 400 minerals), worker target 22 per base up to 44, gateway cap
3 on one base and 8 on two, warpgate research and warp-ins, `distribute_workers` every 8th step,
attack target the closest enemy structure, rally from the base nearest the enemy.

| # | Date | Map | Level | Seed | Result | Length | Workers at 3, 5, 8 min | Peak workers | Peak supply | Peak army supply | Warpgate morphs / completed warp-ins |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-03 | AcropolisLE | Hard | default (not passed) | Victory | 11:45 | 24, 28, 48 | 48 | 150 | 102 | 8 / 77 |
| 2 | 2026-12-03 | AcropolisLE | Hard | 101 | Victory | 9:07 | 24, 28, 48 | 48 | 122 | 74 | 7 / 39 |
| 3 | 2026-12-03 | Simple64 | Harder | 202 | Victory | 8:23 | 24, 27, 48 | 48 | 118 | 70 | 6 / 25 |
| 4 | 2026-12-03 | AcropolisLE | VeryHard | 303 | Victory | 9:09 | 24, 27, 48 | 48 | 126 | 78 | 7 / 40 |

For comparison, a version 4 practice game against Harder on 2026-12-03 (seed 7, a loss) had 24
workers at 3, 5 and 8 minutes, peak supply 66 and peak army supply 42.

## Change 1 follow-up: worker cap

The raw unit list can omit Probes inside Assimilators. In game 2 at 7:41, worker supply was 48
with 44 Probes in the raw unit list and none in production. V5 now uses worker supply, deducts
pending Probe orders, and reserves one slot for each Probe ordered in the current step. Games 5
onward ran with this patch on `2346036`. Seeds 101, 202 and 303 were reused for the same matchups.

| # | Date | Map | Level | Seed | Result | Length | Workers at 3, 5, 8 min | Peak workers | Peak supply | Peak army supply | Warpgate morphs / completed warp-ins |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 | 2026-12-03 | AcropolisLE | Hard | 101 | Victory | 8:56 | 22, 22, 22 | 22 | 86 | 64 | 3 / 34 |
| 6 | 2026-12-03 | AcropolisLE | Harder | 404 | Defeat | 16:10 | 22, 26, 44 | 44 | 90 | 46 | 6 / 127 |
| 7 | 2026-12-03 | AcropolisLE | VeryHard | 303 | Victory | 12:35 | 22, 24, 44 | 44 | 132 | 88 | 8 / 89 |
| 8 | 2026-12-03 | Simple64 | Hard | 505 | Defeat | 15:00 | 22, 22, 22 | 22 | 66 | 44 | 3 / 67 |
| 9 | 2026-12-03 | Simple64 | Harder | 202 | Victory | 9:30 | 22, 22, 22 | 22 | 82 | 60 | 3 / 40 |
| 10 | 2026-12-03 | Simple64 | VeryHard | 606 | Victory | 7:41 | 22, 24, n/a | 44 | 94 | 50 | 4 / 17 |

Games 5, 8 and 9 stayed on one base and peaked at 22 Probes. Games 6, 7 and 10 expanded and
reached 44. All six stayed within those respective limits even with queued Probes included.

## Replay audit

The headless replay viewer sampled the bot's perspective every eight game loops. A morph was
counted when a Gateway's unit tag became a ready Warpgate. A completed warp-in was counted when
an unfinished Zealot or Stalker appeared and the same tag reached full build progress. The worker
column uses SC2's worker-supply statistic. Every replay showed both morphs and completed warp-ins.
For example, game 6 showed its first morph at 4:06 and the first Zealot finishing its warp-in at
4:19. In game 10, the first morph was at 4:09 and a Stalker finished warping in at 4:12. Games 2
to 4 were the seeded baseline. Game 1 had no explicit seed.

## Economy review follow-up

PR 13's review fixes came after the games above. V5 now reserves minerals for a due Nexus and
briefly resumes normal spending if it cannot place the expansion. It can replace gas and rebuild
a Cybernetics Core with Warpgates as its production structures. Warp orders share one ability
query per step, and only completed units count toward an attack wave. These paths were checked
offline.

## Merged economy validation (2026-12-03, `a7e9696`)

Six new exploratory games covered every combination of the two A1 maps and levels 5 to 7.
Each ran in WSL on the CPU with eight-core affinity. The replay viewer sampled the bot's raw
observations and commands every four loops. Nexus timing distinguishes the initial order, the
first appearance under construction and the ready frame. New attack-wave supply was calculated
from the completed units receiving their first attack order at that game loop.

| # | Map | Level | Seed | Result | Length | Nexus order / starts / ready | Probes at 3, 5, 8 min | Peak Probes incl. queued | Peak supply / army | Morphs / completed warp-ins | New waves / lowest ready supply |
|---|---|---|---|---|---|---|---|---:|---|---|---|
| 11 | AcropolisLE | Hard | 107 | Victory | 11:05 | 3:23 / 3:31 / 4:42 | 22, 30, 44 | 44 | 142 / 98 | 8 / 76 | 5 / 30 |
| 12 | AcropolisLE | Harder | 214 | Victory | 9:35 | 3:12 / 3:19 / 4:31 | 22, 32, 44 | 44 | 126 / 82 | 8 / 57 | 4 / 30 |
| 13 | AcropolisLE | VeryHard | 321 | Defeat | 11:51 | 3:21 / 3:29 / 4:40 | 22, 30, 44 | 44 | 92 / 48 | 8 / 71 | 4 / 30 |
| 14 | Simple64 | Hard | 428 | Victory | 9:46 | 3:16 / 3:25 / 4:36 | 22, 30, 44 | 44 | 126 / 82 | 8 / 55 | 4 / 30 |
| 15 | Simple64 | Harder | 535 | Victory | 8:40 | 3:15 / 3:23 / 4:35 | 22, 31, 44 | 44 | 118 / 74 | 7 / 38 | 3 / 30 |
| 16 | Simple64 | VeryHard | 642 | Defeat | 6:51 | 3:18 / 3:27 / 4:38 | 22, 25, n/a | 29 | 40 / 16 | 4 / 4 | 0 / n/a |

V5 won both Hard and both Harder games and lost both VeryHard games. All six ordered a Nexus
between 3:12 and 3:23 and completed it between 4:31 and 4:42. Five reached 44 live Probes. Game 16
peaked at 27 live and 29 with queued Probes. The sampled count including queues stayed at or below
44 in all six. Every replay showed Gateway morphs and completed warp-ins. All 20 observed new
waves used at least 30 completed army supply. Game 16 peaked at 16 army supply and sent no wave.

The six games took 2 min 26 s of wall time. Playback and extraction took another 2 min 5 s.

## Combat development (2026-12-03)

Eight exploratory CPU-only WSL games compared four successive versions on VeryHard Terran.
Each version played AcropolisLE seed 321 and Simple64 seed 642. The runner seeded the game engine,
Python and NumPy with the named seed. The comparison used a fresh baseline for the same setup.

1. **Baseline:** merged v5 (`a7e9696`).
2. **Defense:** rally six units of map distance toward home from the forward Nexus. Visible
   ground combat units within 18 units of a Nexus trigger defense. Ready units attack-move to
   the defensive rally point, and Nexus savings yield to production while the base is threatened.
3. **Retreat:** keep defense and recall a deployed army that loses at least 25 per cent of its
   peak deployed unit count. Survivors return to the rally, where the normal 30-supply launch
   threshold applies again.
4. **Stalker budget:** keep defense and retreat. With a ready Core and at least 150 gas, hold
   minerals for a Stalker warp-in when v5 can afford a Zealot only. Base defense permits either
   available unit.

The replay viewer sampled every eight game loops. The first army drop is the first decline of
at least eight completed army supply within 30 seconds, starting at 3:30. For each such decline,
the table gives the peak and the subsequent low within that same window. Natural loss timings
refer to disappearance of the second Nexus's original unit tag.

| # | Variant | Map | Seed | Result | Length | Natural lost | Ready army at 6:00 | First ready-army drop | Stalkers warped in | Peak gas |
|---|---|---|---:|---|---|---|---:|---|---:|---:|
| 17 | Baseline | AcropolisLE | 321 | Defeat | 11:58 | 10:14 | 24 | 36 to 12 (5:42 to 6:05) | 9 | 3708 |
| 18 | Baseline | Simple64 | 642 | Defeat | 6:34 | 6:28 | 0 | 12 to 0 (3:36 to 3:51) | 0 | 858 |
| 19 | Defense | AcropolisLE | 321 | Defeat | 11:22 | 10:21 | 16 | 36 to 12 (5:38 to 6:01) | 8 | 3746 |
| 20 | Defense | Simple64 | 642 | Defeat | 7:56 | 5:03 | 2 | 12 to 2 (3:45 to 3:57) | 3 | 1330 |
| 21 | Defense + retreat | AcropolisLE | 321 | Defeat | 17:35 | 17:00 | 32 | 58 to 48 (7:45 to 7:50) | 13 | 7132 |
| 22 | Defense + retreat | Simple64 | 642 | Defeat | 7:56 | 5:03 | 2 | 12 to 2 (3:45 to 3:57) | 3 | 1330 |
| 23 | Defense + retreat + Stalker budget | AcropolisLE | 321 | Defeat | 13:49 | 12:59 | 30 | 36 to 28 (5:56 to 6:00) | 90 | 1378 |
| 24 | Defense + retreat + Stalker budget | Simple64 | 642 | Defeat | 7:56 | 5:03 | 2 | 12 to 2 (3:45 to 3:57) | 3 | 1330 |

Defense extended the Simple64 game by 1:22 and preserved two more ready supply in the first
drop. The natural fell 1:25 earlier in that run. Retreat extended the AcropolisLE game by 6:13
over defense alone, and the first qualifying drop came 2:07 later with 48 ready supply left.
The Stalker budget increased AcropolisLE Stalker warp-ins from 13 to 90 and reduced the peak gas
bank from 7132 to 1378. The game ended 3:46 earlier than with defense and retreat. Both follow-up
variants repeated the defense-only measurements on Simple64. The development bot keeps defense
and retreat (games 21 and 22). These eight games are exploratory. All lost.

## One-Assimilator opening (2026-12-03)

V5 kept defense and retreat and capped gas at one Assimilator until two Nexuses were ready.
Both new games ran sequentially in CPU-only WSL against VeryHard Terran on Simple64, with
the engine, Python and NumPy seeded as above. Game 22's replay provides the same-seed control.

The replay viewer sampled every eight game loops. First contact is the first visible Terran
combat unit that can attack ground within 18 map units of any Nexus, including an unfinished
one. Ready supply includes only completed army units. Surviving supply counts only the units
present at first contact that were still alive 30 game seconds later.

| # | Opening | Seed | Result | Length | Natural ready / lost | Second gas starts | First contact (unit type) | Ready supply at contact / 30 s later | Surviving supply after 30 s | Both Nexuses ready at 6:00 |
|---|---|---:|---|---|---|---|---|---|---:|---|
| 22 (control) | Two early Assimilators | 642 | Defeat | 7:56 | 4:36 / 5:03 | 1:08 | 3:32 (Marine) | 12 / 2 | 0 | No |
| 25 | One early Assimilator | 642 | Defeat | 11:29 | 4:34 / 10:22 | 4:37 | 3:46 (Marine, Marauder) | 12 / 22 | 12 | Yes |
| 26 | One early Assimilator | 643 | Defeat | 11:08 | 4:32 / 9:26 | 4:41 | 4:53 (Banshee) | 28 / 32 | 24 | Yes |

At first contact in the paired seed, banked gas fell from 508 to 146. At 6:00, ready army
supply rose from 2 to 28. Both new runs peaked at 44 Probes including orders and recorded
seven Warpgate morphs each, with 59 and 44 completed warp-ins respectively. The development
bot keeps the one-Assimilator opening after the improved early hold in seed 642. Seed 643 had
later contact against a different opener and has no same-seed control. Both trials were losses.

## Attack at 44 ready supply (2026-12-03)

Two more CPU-only WSL games tested a 44-supply launch threshold on VeryHard Terran on Simple64.
The one-Assimilator opening, base defense and retreat were identical to games 25 and 26. The
same seeds controlled the engine, Python and NumPy.

The replay viewer sampled every eight loops. A launch is the first single-loop group attack
order meeting the threshold and targeting a point more than seven map units from any friendly
Nexus. The first fight starts when a unit from that wave first takes damage or dies. The
survival column counts only the original wave's units still alive 30 game seconds later.

| # | Seed | Launch threshold | Result | Length | First launch (supply) | First damage | Wave supply alive 30 s later | Ready supply at 6:00 | Natural lost | Probes at 8:00 |
|---|---:|---:|---|---|---|---|---:|---:|---|---:|
| 25 (control) | 642 | 30 | Defeat | 11:29 | 4:57 (30) | 5:04 | 12 | 28 | 10:22 | 44 |
| 27 | 642 | 44 | Defeat | 12:07 | 6:25 (44) | 6:32 | 24 | 40 | 10:56 | 44 |
| 26 (control) | 643 | 30 | Defeat | 11:08 | 5:10 (32) | 5:18 | 20 | 32 | 9:26 | 43 |
| 28 | 643 | 44 | Defeat | 10:45 | 7:07 (52) | 7:15 | 52 | 42 | 9:29 | 24 |

Both higher-threshold waves launched and retained more of their original supply after 30 seconds.
Game 28 later fell from 58 to 8 ready army supply between 8:01 and 8:29 and ended 23 seconds
earlier than its control. Games 27 and 28 peaked at 44 and 36 Probes including queued orders and
recorded 8 and 5 Warpgate morphs with 78 and 29 completed warp-ins, respectively. The development
bot keeps the 30-supply threshold. The stronger first pushes came in fights at different times,
and the two trials gave mixed results on economy and game duration.

## Forge +1 ground weapons (2026-12-03)

Four more CPU-only WSL games tested Forge +1 on VeryHard Terran on Simple64, using the same
seeded runner as games 25 and 26. Both schedules require two ready Nexuses and keep the
one-Assimilator opening and 30-supply launch threshold. The production-first schedule tries
the Forge and +1 after army orders. The Forge-first schedule tries them after workers and
Pylons, ahead of other spending while the bases are safe, and after army orders during defense.

The replay viewer sampled every eight loops. Completion of +1 comes from the observed player
upgrade list. Unit completions count the distinct Zealots and Stalkers that reached full build
progress by 8:00, including units since lost.

| # | Seed | Schedule | Result | Length | Forge starts | +1 starts / finishes | Zealots + Stalkers completed by 8:00 | Natural lost |
|---|---:|---|---|---|---|---|---|---|
| 25 (control) | 642 | No Forge | Defeat | 11:29 | n/a | n/a | 28 + 20 | 10:22 |
| 26 (control) | 643 | No Forge | Defeat | 11:08 | n/a | n/a | 34 + 4 | 9:26 |
| 29 | 642 | Production first | Defeat | 10:40 | 6:30 | 7:03 / 9:18 | 38 + 10 | 9:13 |
| 30 | 643 | Production first | Defeat | 11:08 | Never | Never | 34 + 4 | 9:26 |
| 31 | 642 | Forge first | Defeat | 11:18 | 5:46 | 6:19 / 8:28 | 23 + 19 | 10:15 |
| 32 | 643 | Forge first | Defeat | 11:25 | 6:58 | 7:31 / unfinished | 37 + 5 | 10:17 |

All four trials matched their control's first wave launch and 30-second survival. +1 finished
after the natural fell in game 29. Game 30 never built a Forge. In game 31, the strongest
test of the finished upgrade, +1 was active between 9:00 and 10:00. In that minute the SC2 score
credited 400 enemy unit value killed and 1,725 own army value lost, compared with 100 killed
and 2,000 lost in game 25. The forces differed by then, and game 31 ended 11 seconds earlier.
Game 32's Forge disappeared around 9:44 with no completed +1 in the replay.

Every trial peaked at 44 Probes including queued orders. The four trials recorded 8, 7, 7 and
7 Warpgate morphs and 55, 44, 65 and 57 completed warp-ins respectively. The development bot
keeps its prior build. The upgrade had no effect on the first engagements, and neither schedule
showed a repeatable improvement in later fights.

## Probe scouting (2026-12-03)

Four CPU-only WSL games on Simple64 VeryHard Terran tested a single Probe scout against the
same-seed controls from games 25 and 26. The scout was reserved from mining and construction
until it came home or died. Both routes recall on damage or a nearby combat threat. Combat and
production do not act on scouting sightings in this trial.

- The direct route dispatched at 1:50 toward the Terran main, with a planned stop at the enemy
  natural and a 3:20 recall deadline. Both scouts turned back before reaching the main.
- The lookout route dispatched at 2:45 to a point 10 map units from the map center toward our
  natural. It held there until threatened or the 5:10 recall deadline.

First sighting is the first visible Terran combat unit in the replay, sampled every eight loops.
Scout events use visible units within the Probe's sight radius and are rounded to the nearest
second.

| # | Seed | Route | Result / length | First combat sighting | Scout outcome | Natural ready / lost | Ready army supply at 6:00 |
|---|---:|---|---|---|---|---|---:|
| 25 (control) | 642 | No scout | Defeat / 11:29 | Marine 3:21.4 | n/a | 4:34 / 10:22 | 28 |
| 33 | 642 | Direct | Defeat / 11:36 | Marine 2:02.9 | Returned 2:14 | 4:35 / 10:55 | 22 |
| 35 | 642 | Lookout | Defeat / 11:43 | Marine 3:21.4 | Returned 5:18 | 4:34 / 10:18 | 22 |
| 26 (control) | 643 | No scout | Defeat / 11:08 | Banshee 4:53.6 | n/a | 4:32 / 9:26 | 32 |
| 34 | 643 | Direct | Defeat / 10:37 | Banshee 5:00.7 | Returned 2:19 | 4:35 / 9:28 | 30 |
| 36 | 643 | Lookout | Defeat / 10:36 | Banshee 4:52.5 | Lost 4:56 | 4:33 / 9:38 | 38 |

The direct Probe spotted a single Marine about 79 seconds before the matching control, but the
two direct scouts each recalled within 17 seconds of leaving. Neither saw Terran production.
The lookout on seed 642 saw its first Marine at about 4:39, after the first threat near a Nexus.
On seed 643, the lookout saw the Banshee about one second earlier than the control and died
about three seconds later. The natural completed within three seconds of its control in all
four games. All four trials stayed within 44 Probes including queued orders and showed Warpgate
morphs and completed warp-ins. Both routes remain exploratory after the inconsistent warnings.

## Combat fixes (2026-12-04)

Twenty-four CPU-only WSL games tested the three switchable changes on branch `bot-v5-combat-fixes`
at commit `9ce37b8` (worktree clean before the first game). Every flag combination played three
VeryHard Terran games with AI build RandomBuild: AcropolisLE seed 321, Simple64 seed 642 and
Simple64 seed 643, variant by variant, one game at a time. The runner seeded the engine, Python and
NumPy with the named seed:

```
python scripts/run_local.py --bot v5 --race terran --difficulty veryhard --build randombuild --map <map> --seed <seed> --v5-flags <none|defense,gas,waves subset>
```

The changes: `defense` ignores threats the army cannot hit and recalls a deployed wave only for a
threat of 8 supply or more. `gas` builds two Assimilators on two bases unless gas is short. `waves`
launches only with 1.2 times the largest enemy army seen in the last 120 seconds, capped at 70 supply.

These are exploratory single games on development seeds, and every game is listed as a try. No game
crashed. Games 37 to 60 continue the numbering above.

The replay viewer extracted both players' sides at every eight loops, with units. Column definitions:

- Natural / main: the time each original Nexus disappeared.
- Ready army supply: Zealots and Stalkers present at 6:00 and 8:00, ours then the opponent's
  total army supply (their own units, all types, not limited to what the bot saw).
- Pinned seconds: game time with a bot-visible Terran unit that can attack ground (Medivacs, Ravens,
  Vikings and Liberators in air mode excluded) within 18 map units of any of our Nexuses; in
  brackets, the part where every such unit was an air unit.
- Banked gas / minerals at 6:00, 8:00 and 10:00 (from the replay stats).
- Assimilators at 8:00: Assimilator structures present, including unfinished ones.
- First wave / waves: the first time at least 8 Zealots and Stalkers were more than 20 units from
  every friendly Nexus, with the supply of those units over the next 6 seconds; and the number of
  such episodes (an episode ends 10 seconds after fewer than 4 such units remain). The replay holds
  no orders, so this is an inferred measure.
- Army value lost: total mineral and gas cost of army units that disappeared, ours / theirs.
- Zealots + Stalkers by 8:00: increases in the count of each type, so unfinished warp-ins may count.

| # | Flags | Map, seed | Result / length | Natural / main fell | Ready supply 6:00, 8:00 (ours / theirs) | Pinned s (air-only) | Gas / minerals banked 6:00, 8:00, 10:00 | Assim. 8:00 | First wave / waves | Army value lost (ours / theirs) | Zealots + Stalkers by 8:00 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 37 | none | Acropolis 321 | Defeat / 11:56 | 10:40 / 11:43 | 42/33, 48/56 | 95 (0) | 620/70, 1418/80, 2660/100 | 4 | 5:02@30 / 5 | 9300 / 3500 | 37+11 |
| 38 | none | Simple64 642 | Defeat / 11:35 | 10:11 / 10:44 | 30/30, 32/30 | 81 (0) | 514/25, 1042/20, 2212/75 | 4 | 5:03@30 / 4 | 9375 / 2675 | 29+20 |
| 39 | none | Simple64 643 | Defeat / 11:08 | 9:26 / 10:39 | 34/21, 48/48 | 263 (176) | 680/25, 1618/95, 2562/85 | 4 | 5:16@32 / 1 | 6175 / 1925 | 34+6 |
| 40 | defense | Acropolis 321 | Defeat / 11:55 | 10:43 / 11:26 | 42/33, 48/56 | 73 (0) | 620/70, 1418/80, 2660/100 | 4 | 5:02@30 / 5 | 9200 / 4125 | 37+11 |
| 41 | defense | Simple64 642 | Defeat / 12:27 | 11:29 / 12:11 | 30/30, 32/30 | 147 (0) | 514/25, 1042/20, 2204/35 | 4 | 5:03@30 / 6 | 11200 / 4875 | 29+20 |
| 42 | defense | Simple64 643 | Defeat / 12:01 | 11:27 / 11:52 | 24/20, 32/42 | 246 (138) | 648/65, 1540/140, 2512/90 | 4 | 5:13@30 / 4 | 8800 / 575 | 35+7 |
| 43 | gas | Acropolis 321 | Defeat / 14:08 | 13:19 / 13:52 | 42/33, 56/63 | 81 (0) | 600/85, 662/20, 1314/15 | 2 | 5:02@30 / 5 | 13650 / 6350 | 38+13 |
| 44 | gas | Simple64 642 | Defeat / 11:46 | 11:01 / 11:30 | 32/30, 28/28 | 112 (0) | 398/55, 284/60, 936/100 | 2 | 5:03@30 / 6 | 10050 / 2425 | 27+21 |
| 45 | gas | Simple64 643 | Defeat / 10:28 | 9:48 / 10:14 | 36/16, 48/40 | 176 (109) | 644/85, 1052/80, 1452/25 | 2 | 5:17@32 / 2 | 6850 / 1150 | 37+6 |
| 46 | waves | Acropolis 321 | Defeat / 16:53 | 15:54 / 16:42 | 42/33, 60/64 | 50 (0) | 620/70, 1360/55, 2340/90 | 4 | 5:02@30 / 10 | 15300 / 4300 | 36+13 |
| 47 | waves | Simple64 642 | Defeat / 12:14 | 11:30 / 12:05 | 30/30, 50/45 | 129 (0) | 514/25, 1076/155, 2258/50 | 4 | 5:03@30 / 4 | 10800 / 1725 | 27+19 |
| 48 | waves | Simple64 643 | Defeat / 11:08 | 9:26 / 10:39 | 34/21, 48/48 | 263 (176) | 680/25, 1618/95, 2562/85 | 4 | 5:16@32 / 1 | 6175 / 1925 | 34+6 |
| 49 | defense + gas | Acropolis 321 | Defeat / 14:08 | 13:19 / 13:52 | 42/33, 56/63 | 81 (0) | 600/85, 662/20, 1314/15 | 2 | 5:02@30 / 5 | 13650 / 6350 | 38+13 |
| 50 | defense + gas | Simple64 642 | Defeat / 11:46 | 11:01 / 11:30 | 32/30, 28/28 | 112 (0) | 398/55, 284/60, 936/100 | 2 | 5:03@30 / 6 | 10050 / 2425 | 27+21 |
| 51 | defense + gas | Simple64 643 | Defeat / 12:43 | 12:11 / 12:35 | 30/26, 32/40 | 218 (90) | 648/70, 838/260, 1304/85 | 2 | 5:13@30 / 5 | 10150 / 975 | 34+12 |
| 52 | defense + waves | Acropolis 321 | Defeat / 16:53 | 15:54 / 16:42 | 42/33, 60/64 | 50 (0) | 620/70, 1360/55, 2340/90 | 4 | 5:02@30 / 10 | 15300 / 4300 | 36+13 |
| 53 | defense + waves | Simple64 642 | Defeat / 12:14 | 11:30 / 12:05 | 30/30, 50/45 | 129 (0) | 514/25, 1076/155, 2258/50 | 4 | 5:03@30 / 4 | 10800 / 1725 | 27+19 |
| 54 | defense + waves | Simple64 643 | Defeat / 10:43 | 9:32 / 10:06 | 24/20, 32/42 | 152 (72) | 648/65, 1540/140, 2522/60 | 4 | 5:13@30 / 3 | 7250 / 1325 | 35+7 |
| 55 | gas + waves | Acropolis 321 | Defeat / 11:55 | 10:53 / 11:36 | 42/33, 64/51 | 62 (0) | 600/85, 608/75, 1002/55 | 2 | 5:02@30 / 4 | 10400 / 3625 | 35+15 |
| 56 | gas + waves | Simple64 642 | Defeat / 12:17 | 11:24 / 11:55 | 32/30, 38/26 | 96 (0) | 398/55, 392/55, 1040/20 | 2 | 5:03@30 / 5 | 11300 / 5300 | 29+20 |
| 57 | gas + waves | Simple64 643 | Defeat / 15:33 | 15:11 / 15:00 | 36/16, 48/40 | 458 (378) | 644/85, 1052/80, 1542/10 | 2 | 5:17@32 / 3 | 9175 / 3125 | 37+6 |
| 58 | defense + gas + waves | Acropolis 321 | Defeat / 11:55 | 10:53 / 11:36 | 42/33, 64/51 | 62 (0) | 600/85, 608/75, 1002/55 | 2 | 5:02@30 / 4 | 10400 / 3625 | 35+15 |
| 59 | defense + gas + waves | Simple64 642 | Defeat / 12:17 | 11:24 / 11:55 | 32/30, 38/26 | 96 (0) | 398/55, 392/55, 1040/20 | 2 | 5:03@30 / 5 | 11300 / 5300 | 29+20 |
| 60 | defense + gas + waves | Simple64 643 | Defeat / 10:50 | 10:23 / 10:39 | 30/26, 30/36 | 195 (99) | 648/70, 776/205, 1132/0 | 2 | 5:13@30 / 3 | 8300 / 475 | 31+13 |

All 24 games were Defeats. Game 39 (no flags, Simple64 643) matches the earlier game 26 in length,
natural time and ready supply, and games with the same result in two rows (for example 48 and 39,
or 49 and 43) show that the flag had no effect in that game. Defense changed the games where a
threat was filtered or recalls were skipped: pinned time moved from 95, 81 and 263 seconds to 73,
147 and 246, and the two Simple64 games ended 52 and 53 seconds later. The air-only part stayed at
138 seconds in game 42 while Stalkers were available. Gas cut Assimilators at 8:00 from 4 to 2 and
the 8:00 gas bank from 1,418, 1,042 and 1,618 to 662, 284 and 1,052, but 10:00 banks stayed at 936
to 1,452 and minerals stayed near zero. Waves left the first wave at 30 to 32 supply in every game,
because no enemy army had been seen by 5:00. Later waves rose to 50 and 70 supply on Acropolis (10
waves in game 46, the game lasted 16:53 against 11:56 without flags) and to 42 on Simple64 642,
while Simple64 643 was unchanged by waves alone. Gas plus waves on Simple64 643 lasted 15:33 with a
single 20 supply wave at 8:24 and a 70 supply wave at 11:18. Bot-visible Terran units across the games were Marines, Marauders, Banshees, Medivacs,
Siege Tanks, Widow Mines, Ravens, Vikings, Liberators, Cyclones and Ghosts. The bot launched a wave
in every game, and no game crashed.

Amendment 2026-12-04, after review: games 37 to 60 were played before four review fixes, and they were not rerun. Three behaviour defects were in those games. Major air defense with home Stalkers reset the wave peak to the current wave size on every observation, so a wave that lost more than a quarter of its units to casualties did not retreat. With several Nexuses under attack the base closest to the start was chosen before the threats were classified, so a lone harasser at the main could hide a major attack on the natural and suppress the recall. Enemy units seen only as fog-of-war snapshots were counted as fresh sightings, so an expired enemy army sighting kept the wave launch requirement raised.
