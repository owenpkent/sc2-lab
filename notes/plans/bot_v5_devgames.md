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

## Economy switches (2026-12-04)

Thirteen CPU-only WSL games tested two new switchable economy changes on branch
`bot-v5-expand-timing` at commit `a53aff7462ba93a5389db060a9edfd7e4e6327cb` (worktree clean before the
first game; the bot code was not changed during the batch). Every game was VeryHard Terran with AI
build RandomBuild, one at a time. The runner seeded the engine, Python and NumPy with the named seed:

```
python scripts/run_local.py --bot v5 --race terran --difficulty veryhard --build randombuild --map <map> --seed <seed> --v5-flags <flags>
```

The changes, both off by default: `natural` (class attribute `EARLY_NATURAL`) holds minerals for the
natural Nexus once the first Gateway is placed, keeping only Probes and Pylons going, until the Nexus
is placed, a major threat (8 supply) is at home, or 3:00; the Cybernetics Core then comes before more
Gateways. `third` (`THIRD_BASE`) starts a third Nexus once the natural is ready with 38 Probes and no
major threat at home, and raises the Probe cap from 44 to 60 while a third Nexus exists. The games ran
with three known defects of the combat switches that were found in a later review and are not yet
fixed: home air defense can reset the wave's recorded peak (a wave can stay out past its 25% retreat
threshold), one harasser at the main can block a recall while a major attack hits the natural, and
fog-of-war snapshots refresh the enemy-army sighting timer (the wave gate stays high too long). I
did not check for these in the replays: the replay holds no orders, so a missing retreat cannot be
told apart from a deliberate stay.

Game 61 is the control: the three combat flags on and both new switches off, Simple64 seed 643. It
reproduces game 60 in every column below (length 10:50, natural and main fell 10:23 and 10:39, ready
supply 30/26 and 30/36, pinned 195 (99) seconds, banks, waves, army value lost 8300/475, Zealots +
Stalkers 31+13), so the new code did not change behaviour with both switches off. Games 62 to 73 are
the four flag sets on the same three maps and seeds as games 37 to 60, numbered continuing from them.

These are exploratory single games on development seeds, each one a counted try (13 tries here, 73 in
the log), and they bank nothing. Result: 1 Victory, 12 Defeats, 0 crashes (no game aborted and every
game has a replay and an extract). The human benchmark (the 200-replay Protoss vs Terran timing
benchmark, summary of 2026-12-04) has natural Nexus starts at medians of 1:28 to 1:36, Probes at 5:00
at 40 and at 8:00 at 55 to 56; the Probe counts here are from the replay's worker supply.

The columns of the first table are those of games 37 to 60 (games 61 to 73 use the same definitions).
The second table adds:

- Natural start / complete: the first time the second Nexus appears (under construction) and the
  first time its health fraction reaches 0.99, from `compute_timings` helpers in
  `scripts/replay_view/timings.py` on branch `replay-view-two-player`.
- Third start: the first time a third Nexus appears at a new position, or "none".
- Probes at 3:00, 5:00, 8:00 / peak: worker supply of the sample nearest that time, and the maximum;
  "n/a" where the game ended first.
- Core / first army unit: first Cybernetics Core, and first Zealot or Stalker, seen in our side.
- First enemy at a Nexus: the first time a bot-visible Terran army unit (armed or not, excluding
  Medivacs, Ravens and workers) was within 18 units of one of our Nexuses.

| # | Flags | Map, seed | Result / length | Natural / main fell | Ready supply 6:00, 8:00 (ours / theirs) | Pinned s (air-only) | Gas / minerals banked 6:00, 8:00, 10:00 | Assim. 8:00 | First wave / waves | Army value lost (ours / theirs) | Zealots + Stalkers by 8:00 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 61 | defense + gas + waves | Simple64 643 | Defeat / 10:50 | 10:23 / 10:39 | 30/26, 30/36 | 195 (99) | 648/70, 776/205, 1132/0 | 2 | 5:13@30 / 3 | 8300/475 | 31+13 |
| 62 | defense + gas + waves + natural | Acropolis 321 | Defeat / 13:32 | 12:20 / 13:26 | 54/20, 70/45 | 96 (0) | 166/90, 314/100, 800/20 | 2 | 5:09@30 / 2 | 14550/3400 | 40+24 |
| 63 | defense + gas + waves + natural | Simple64 642 | Defeat / 7:32 | 4:19 / 6:47 | 0/24, n/a | 191 (0) | 538/55, n/a, n/a | n/a | none / 0 | 2850/750 | n/a |
| 64 | defense + gas + waves + natural | Simple64 643 | Victory / 10:20 | - / - | 42/22, 64/15 | 44 (44) | 652/50, 1042/65, 1544/205 | 2 | 5:13@30 / 2 | 4650/4075 | 48+12 |
| 65 | defense + gas + waves + third | Acropolis 321 | Defeat / 17:26 | 15:32 / 16:50 | 40/33, 56/56 | 110 (2) | 608/15, 812/50, 76/455 | 2 | 5:02@30 / 5 | 23400/7650 | 34+11 |
| 66 | defense + gas + waves + third | Simple64 642 | Defeat / 11:24 | 10:17 / 10:53 | 30/30, 44/30 | 104 (0) | 352/275, 34/40, 162/100 | 2 | 5:03@30 / 3 | 10575/3100 | 22+27 |
| 67 | defense + gas + waves + third | Simple64 643 | Defeat / 11:19 | 10:49 / 11:06 | 30/26, 30/34 | 148 (78) | 648/70, 872/405, 658/35 | 2 | 5:13@30 / 4 | 9100/525 | 29+11 |
| 68 | defense + gas + waves + natural + third | Acropolis 321 | Defeat / 18:31 | 16:38 / 18:25 | 44/23, 80/54 | 122 (0) | 550/80, 56/1030, 136/755 | 4 | 5:14@30 / 1 | 25075/14075 | 27+25 |
| 69 | defense + gas + waves + natural + third | Simple64 642 | Defeat / 7:32 | 4:19 / 6:47 | 0/24, n/a | 191 (0) | 538/55, n/a, n/a | n/a | none / 0 | 2850/750 | n/a |
| 70 | defense + gas + waves + natural + third | Simple64 643 | Defeat / 11:10 | 6:40 / 10:58 | 10/19, 32/51 | 241 (107) | 682/20, 914/130, 838/230 | 2 | 8:17@32 / 1 | 10600/650 | 40+14 |
| 71 | natural + third | Acropolis 321 | Defeat / 20:43 | 19:41 / 20:37 | 38/23, 60/54 | 58 (0) | 908/80, 1300/240, 1556/70 | 6 | 5:20@30 / 1 | 25925/6675 | 26+21 |
| 72 | natural + third | Simple64 642 | Defeat / 7:24 | 4:18 / 5:58 | 0/26, n/a | 135 (0) | 542/45, n/a, n/a | n/a | none / 0 | 2600/350 | n/a |
| 73 | natural + third | Simple64 643 | Defeat / 10:01 | 5:25 / 9:26 | 30/27, 6/51 | 254 (211) | 1098/50, 1854/40, 2312/35 | 4 | none / 0 | 3525/0 | 26+2 |

Fixed-time values (ready supply, banks, Assimilators and Zealots + Stalkers by 8:00) taken at a time after the game ended are `n/a`.

| # | Natural start / complete | Third start | Probes 3:00, 5:00, 8:00 / peak | Core / first army unit | First enemy at a Nexus |
|---|---|---|---|---|---|
| 61 | 3:21 / 4:31 | none | 22, 30, 44 / 44 | 1:36 / 1:54 | 4:53 |
| 62 | 1:30 / 2:40 | none | 27, 44, 44 / 44 | 1:51 / 2:03 | 11:39 |
| 63 | 1:31 / 2:41 | none | 27, 21, n/a / 39 | 1:51 / 2:04 | 3:33 |
| 64 | 1:32 / 2:42 | none | 27, 44, 44 / 44 | 1:53 / 2:05 | 4:51 |
| 65 | 3:17 / 4:27 | 5:50 | 22, 32, 60 / 60 | 1:30 / 1:58 | 9:44 |
| 66 | 3:23 / 4:33 | none | 22, 32, 44 / 44 | 1:30 / 2:00 | 3:46 |
| 67 | 3:21 / 4:31 | none | 22, 30, 40 / 44 | 1:36 / 1:54 | 4:53 |
| 68 | 1:30 / 2:40 | 4:26 | 27, 44, 60 / 60 | 1:51 / 2:03 | 15:47 |
| 69 | 1:31 / 2:41 | none | 27, 21, n/a / 39 | 1:51 / 2:04 | 3:33 |
| 70 | 1:32 / 2:42 | 4:41 | 27, 43, 44 / 55 | 1:53 / 2:05 | 4:55 |
| 71 | 1:30 / 2:40 | 4:26 | 27, 44, 60 / 60 | 1:51 / 2:03 | 19:17 |
| 72 | 1:31 / 2:41 | none | 27, 20, n/a / 37 | 1:51 / 2:04 | 3:33 |
| 73 | 1:32 / 2:42 | 4:46 | 27, 41, 23 / 42 | 1:53 / 2:05 | 4:54 |

What each switch did. `natural` started the natural at 1:30 to 1:32 in all nine games that used it
(2:00 target met, 9 of 9) and completed it at 2:40 to 2:42, against 3:17 to 3:23 and 4:27 to 4:33
without it. Probes at 3:00 were 27 against 22, and at 5:00 were 44 in games 62, 64, 68 and 71. The
Core came at 1:51 to 1:53 (1:30 to 1:36 without) and the first Zealot or Stalker at 2:03 to 2:05
(1:54 to 2:00 without). On Simple64 seed 642 the early natural was lost at 4:19, 4:19 and 4:18 (games
63, 69, 72), main at 6:47, 6:47 and 5:58, and the games ended at 7:32, 7:32 and 7:24: the first enemy
army unit reached a Nexus at 3:33, and these were the three shortest games of the batch. Games 63 and
69 are identical in every column: no third Nexus was started in game 69 (Probes peaked at 39 at
4:08.9 with the natural complete, then fell to 21 by 5:00 while the natural was attacked and lost at
4:19; see below). `third` placed a third Nexus in 5 of the 9 games that used it (games 65, 68, 70, 71
and 73), at 5:50 without `natural` and at 4:26 to 4:46 with it. Four of them completed it (5:36 to
7:00), and Probes passed 44 in games 65, 68, 70 and 71 (peaks 60, 60, 55 and 60). In game 73 the
third was started at 4:46 and never completed, and Probes peaked at 42. In games 66 and 67 Probes
reached 38 at 5:36 and 6:05 with both Nexuses complete (natural complete at 4:33 and 4:31) and no
third Nexus was placed. The extracts do not explain it. In game 66 no bot-visible armed enemy unit
was within 18 units of a Nexus from then until 7:28, and 17 samples between 5:47 and 9:37 had 400
or more minerals with 38 or more Probes. In game 67 the only visible enemy near a Nexus before
7:28 was a Banshee (3 supply) during 6:05 to 6:26 and 7:01 to 7:28, which a minor-threat block in
the bot code (one harasser stopping the third; fixed after the review) would explain only for
those spans: 400 minerals were banked at 6:22 with the Banshee in range (and no Stalker, so the
old defense rule would not have blocked on that observation), but 16 further samples at 8:00 to
9:22 had 400 or more minerals with nothing in range. The overlap with affordability is observable
and its duration is not: the extracts do not show how long any expansion was delayed, and the
cause stays undetermined (the replay holds no orders). In game 69 Probes reached 38 at 4:07 and
peaked at 39 at 4:08.9 with the natural built (complete at
2:41) but the natural was being attacked by 12 supply of Marines and Marauders (27 at most, in
range from 4:07 to 6:47), minerals were 5 (never above 190 afterwards), and the natural fell at
4:19, so no third was possible under either rule. Game 72 peaked at 37 Probes. On Acropolis seed 321 the games lasted 13:32, 17:26, 18:31 and 20:43 against
11:55 in game 58, and all were Defeats.

The one Victory is game 64 (`natural`, Simple64 seed 643, the map and seed of the control that lost
in 10:50). It ended at 10:20 when our army, 90 supply at 10:00 and 98 at the end, destroyed the last
of the Terran structures: the opponent's second Command Center fell at 9:43, its structure count went
from 20 at 9:00 to 1 at 10:00 and to 0 at 10:20, and its army was 22 supply at 6:00, 15 at 8:00 and
2 at 10:00. Both our Nexuses survived. Army value lost was 4650 ours and 4075 theirs; 2 waves left
home. The opponent's army at 6:00 was 22 against 26 in the control, which is one game and is not
evidence that `natural` made the difference.

Not measured: why games 66 and 67 placed no third Nexus (undetermined, see above), whether the three known defects occurred in
any game, and whether the Nexus-first order caused the early losses on Simple64 seed 642 (the replays
show the timing, not the cause).

Amendment 2026-12-04, after review: fixed-time values taken after a game ended are now `n/a`. Games
63 and 69 (ended 7:32) and game 72 (ended 7:24) had shown ready supply at 8:00, banks at 8:00 and
10:00, Assimilators at 8:00 and Zealots + Stalkers by 8:00 that were really the last sample before
the end; those cells are `n/a` in the first table. Games 37 to 60 all lasted 10:28 or longer and
were unchanged. The game 69 Probe peak (39) contradicted the earlier sentence that it never
reached 38 Probes; the third-base paragraph now states what the extracts show for games 66, 67 and
69, and leaves the cause of the missing third Nexus in games 66 and 67 undetermined. A later review removed the estimate that the harasser defect explains about 20 seconds of game 67 (the delay is not measured) and corrected the game 69 times: 38 Probes at 4:07.1, peak 39 at 4:08.9. Three review
findings on the bot code changed it after these games were played (a minor harasser could block a
due third Nexus, a second Gateway could be built while the first was finishing, and the Probe cap
counted a Nexus order before the Nexus existed); the games above were not rerun.

## Attack paths (commit 56df5da)

Eight CPU-only WSL games tested the four `ATTACK_PATHS` modes of branch `bot-v5-attack-paths` at commit
`56df5da`, one game per mode and seed, class-default flags (`--v5-attack <mode>` only), AcropolisLE,
VeryHard Terran with AI build RandomBuild, one at a time, seeds 321 and 750:

```
python scripts/run_local.py --bot v5 --race terran --difficulty veryhard --build randombuild --map AcropolisLE --seed <seed> --v5-attack <mode>
```

The modes: `direct` (the default and the previous behaviour) sends each wave straight at the attack
target. `rotate` sends every third wave direct and the others via a flank waypoint, alternating sides.
`pincer` sends the third of the wave nearest one side via a flank waypoint and holds the rest until a
delay computed from the path lengths has passed, then sends them direct. `raid` sends 4 Stalkers to the
enemy townhall farthest from the target (at least 15 units away) while the rest attack the target, and
falls back to a direct wave when fewer than 4 Stalkers wait or no such townhall has been seen.

Columns follow the earlier tables (replay viewer extract of both sides at every 11 loops, with units for
ours and stats only for the opponent). Waves use the inferred measure defined under games 37 to 60 (at
least 8 Zealots and Stalkers more than 20 units from every Nexus, an episode ends 10 s after fewer than
4 remain), with the supply of the first wave. First / last Nexus fell: the natural at (144.5, 58.5) and
the main at (142.5, 33.5). Opponent army supply is the opponent's own `food_army`.

| # | Mode | Seed | Result / length | Waves (first) | Peak army supply / Probes | Army value lost (ours / theirs) | Nexus fell (first / last) | Army supply 6:00, 8:00 (ours / theirs) |
|---|---|---|---|---|---|---|---|---|
| 74 | direct | 321 | Defeat / 11:55 | 4 (5:02@16) | 88 / 44 | 11050 / 1700 | 10:53 / 11:36 | 42/37, 64/58 |
| 75 | rotate | 321 | Defeat / 13:11 | 6 (5:02@16) | 106 / 44 | 12875 / 1580 | 12:25 / 13:06 | 42/37, 76/65 |
| 76 | pincer | 321 | Defeat / 11:15 | 4 (5:12@18) | 88 / 44 | 10700 / 1050 | 10:17 / 11:09 | 38/36, 74/64 |
| 77 | raid | 321 | Defeat / 12:25 | 4 (5:02@16) | 88 / 44 | 11475 / 2250 | 11:16 / 12:19 | 42/37, 64/58 |
| 78 | direct | 750 | Defeat / 13:10 | 7 (5:02@20) | 88 / 44 | 13825 / 2000 | 12:20 / 13:02 | 44/34, 64/60 |
| 79 | rotate | 750 | Defeat / 11:40 | 3 (5:02@20) | 80 / 44 | 10500 / 1500 | 10:07 / 11:00 | 44/34, 74/66 |
| 80 | pincer | 750 | Defeat / 11:56 | 3 (5:11@16) | 88 / 44 | 10775 / 2050 | 10:31 / 11:24 | 40/34, 74/64 |
| 81 | raid | 750 | Defeat / 13:10 | 7 (5:02@20) | 88 / 44 | 13825 / 2000 | 12:20 / 13:02 | 44/34, 64/60 |

Result: 0 Victories, 8 Defeats, 0 crashes (every game has a replay and an extract). These are exploratory
single games on development seeds, each a counted try (8 tries here, 81 in the log); with two games per
mode they do not rank the modes.

Routes, from positions in the extracts (the replay holds no orders, so this infers the route from where
our units were). The measure is the largest distance of the centroid of the Zealots and Stalkers outside
20 units from our Nexuses from the line between its first and its farthest sample: it was 1 to 4 units
in every one of the 11 `direct` waves, which is the straight route (the same holds for the game 81
waves). In `rotate` games, waves 2, 3 and 5 of game 75 deviated 15, 27 and 27 units and wave 2 of game
79 deviated 57 units (the centroid passed (63, 62)), so flank routes occurred in both rotate games.
In `pincer` games, waves deviated 7 to 30 units in game 76 (30, 10 and 15 for waves 2 to 4) and 9 to 22
in game 80, and wave 2 of game 76 started from (136, 102), north of the usual rally; the delayed
release of the main group was not checked. Raid: game 81 is identical to game 78 in every column above and in
the wave list, and no separate small group appears in it, so no raid group left (no raid started). In
game 77 the first three waves are identical to game 74's; between 9:43 and 9:54 a group of 3 to 4
Stalkers was seen north of the main group (at (110, 108), (109, 122) and (89, 105)) while the main group
was at about (100 to 117, 76 to 84). That fits one raid group but the replay shows no orders, and the
group was not seen reaching the enemy townhall at (58.5, 111.5). The extracts do not show how many
Stalkers were in it or when it was launched.

Not measured: why game 81 had no raid (no condition was logged; the replay holds no orders), whether any
flank or raid route was the cause of a length or army-value difference, which wave in the extracts was
launched in which mode (waves here are inferred episodes, not launches), the opponent's build in each
game, and any win rate (no game was won).

## Attack paths against Harder, and combat micro (commits c2ef558 and cae5c56)

Same setup as games 74 to 81 (AcropolisLE, Terran RandomBuild, class-default flags). Games 82 to 89
ran the four attack modes against Harder at commit `c2ef558` (the batch log printed no commit,
because git does not resolve the Windows worktree from WSL; the worktree was checked out at
`c2ef558` from Windows before the batch). Games 90 to 93 ran `direct` with the new `MICRO` switch on
(`--v5-flags defense,gas,waves,micro`) at `cae5c56`, on the seeds of games 74, 78 and 82 to 89.
Results only; the replays are not yet extracted.

| # | Date | Level | Seed | Mode | Micro | Result | Wall-clock (s) |
|---|---|---|---|---|---|---|---|
| 82 | 2026-12-05 | Harder | 214 | direct | off | Defeat | 76 |
| 83 | 2026-12-05 | Harder | 214 | rotate | off | Defeat | 55 |
| 84 | 2026-12-05 | Harder | 214 | pincer | off | Defeat | 56 |
| 85 | 2026-12-05 | Harder | 214 | raid | off | Defeat | 47 |
| 86 | 2026-12-05 | Harder | 751 | direct | off | Defeat | 52 |
| 87 | 2026-12-05 | Harder | 751 | rotate | off | Defeat | 46 |
| 88 | 2026-12-05 | Harder | 751 | pincer | off | Defeat | 40 |
| 89 | 2026-12-05 | Harder | 751 | raid | off | Defeat | 59 |
| 90 | 2026-12-05 | VeryHard | 321 | direct | on | Defeat | 51 |
| 91 | 2026-12-05 | VeryHard | 750 | direct | on | Defeat | 50 |
| 92 | 2026-12-05 | Harder | 214 | direct | on | Defeat | 68 |
| 93 | 2026-12-05 | Harder | 751 | direct | on | Defeat | 72 |

Seen, not explained: game 12 (change 1, AcropolisLE Harder seed 214) was a Victory and game 82 on
the same map, level and seed is a Defeat, so a change since then may have weakened the bot against
Harder. Correction (2026-12-05, after games 102 to 129): an earlier version of this note read games 78
and 81 (identical in every column) as showing that a seed replays the same game. That is wrong: the
same code and seed won and lost in repeats (games 124 to 129), so one game per configuration says
nothing about a regression.

## BALL, CAUTION and TECH (commit 9039152)

Same map and opponent as games 74 to 93, `direct` attack mode, on the seeds of games 74, 78, 82 and
86. Games 94 to 97 ran `--v5-flags defense,gas,waves,ball,caution,tech`; games 98 to 101 ran
`--v5-flags defense,gas,waves,tech`. Results only; the replays are not yet extracted, so whether
the Forge, Twilight Council, Robotics Facility, Immortals and the ball movement actually appeared
is not yet checked.

| # | Date | Level | Seed | Flags added to the defaults | Result | Wall-clock (s) |
|---|---|---|---|---|---|---|
| 94 | 2026-12-05 | VeryHard | 321 | ball, caution, tech | Defeat | 52 |
| 95 | 2026-12-05 | VeryHard | 750 | ball, caution, tech | Defeat | 59 |
| 96 | 2026-12-05 | Harder | 214 | ball, caution, tech | Defeat | 76 |
| 97 | 2026-12-05 | Harder | 751 | ball, caution, tech | Defeat | 45 |
| 98 | 2026-12-05 | VeryHard | 321 | tech | Defeat | 50 |
| 99 | 2026-12-05 | VeryHard | 750 | tech | Defeat | 47 |
| 100 | 2026-12-05 | Harder | 214 | tech | Defeat | 60 |
| 101 | 2026-12-05 | Harder | 751 | tech | Defeat | 55 |

## Regression search, and a determinism check (2026-12-05)

Development games on AcropolisLE against Terran RandomBuild, run from a detached worktree at each
commit, class-default flags of that commit, `direct` attack. "Patched" means the mineral
reservation for a Nexus was removed for the test (`not await self.expand()` replaced by
`not (await self.expand() and False)`, so production runs every step), not committed.

| # | Commit | Patched | Level | Seed | Result |
|---|---|---|---|---|---|
| 102 | 4fe7b65 | no | Harder | 214 | Defeat |
| 103 | 4fe7b65 | no | VeryHard | 303 | Victory |
| 104 | 0385fb8 | no | Harder | 214 | Victory |
| 105 | 0385fb8 | no | VeryHard | 303 | Victory |
| 106 | ef123fa | no | Harder | 214 | Defeat |
| 107 | ef123fa | no | VeryHard | 303 | Defeat |
| 108 | d86b6af | no | Harder | 214 | Defeat |
| 109 | ef123fa | yes | Harder | 214 | Victory |
| 110 | ef123fa | yes | VeryHard | 303 | Victory |
| 111 | 5bd9e66 | yes | Harder | 214 | Defeat |
| 112 | 5bd9e66 | yes | VeryHard | 303 | Defeat |
| 113 | 5bd9e66 | yes | Harder | 751 | Defeat |
| 114 | 5bd9e66 | yes | VeryHard | 321 | Defeat |
| 115 | 5bd9e66 | yes | VeryHard | 750 | Defeat |
| 116 | d86b6af | yes | Harder | 214 | Defeat |
| 117 | d86b6af | yes | VeryHard | 303 | Defeat |
| 124 | ef123fa | yes | Harder | 214 | Defeat |
| 125 | ef123fa | yes | Harder | 214 | Defeat |
| 126 | ef123fa | yes | Harder | 214 | Victory |
| 127 | ef123fa | yes | VeryHard | 303 | Defeat |
| 128 | ef123fa | yes | VeryHard | 303 | Victory |
| 129 | ef123fa | yes | VeryHard | 303 | Victory |

(Numbers 118 to 123 are unused.) Games 116 and 117 run code that behaves exactly like games 109
and 110 (`d86b6af` changes only the value `expand()` returns, which the patch ignores), yet lost
both; games 124 to 129 repeat one configuration and split 3 wins to 3 losses. So a game is not
reproducible from its seed here, and this search cannot locate a regression one game at a time.
Every count above is one or two games per cell and is no evidence that any commit is weaker. What
the day's games do show: at the code of the day (with or without the patch), 0 of 33 Harder and
VeryHard games on AcropolisLE were won (games 74 to 101, 111 to 115), against 4 of 5 at `4fe7b65`
and `0385fb8` (games 4 and 102 to 105). That gap is large but the arms differ in seeds and levels;
a comparison with enough games per arm on the same seeds and levels is the next step.

## Win counts per commit and per part of ef123fa (2026-12-05)

Because a game does not replay from its seed (games 124 to 129), each configuration below got 10
development games against Terran Harder (RandomBuild) on AcropolisLE, seeds 801 to 810, class
defaults, `direct` attack, one game at a time from a detached worktree. 210 games in all; win
counts only, no replay extraction. "No reservation" removes the Nexus mineral reservation as in
games 109 to 129. The P parts are `ef123fa` split into six patches, each applied alone to
`0385fb8`.

| Configuration | Wins / games |
|---|---|
| `0385fb8` (seeds 801 to 810) | 4 / 10 |
| `0385fb8` (seeds 811 to 820) | 4 / 10 |
| `ef123fa` | 0 / 10 |
| `d86b6af` | 1 / 10 |
| `96bdf94` | 0 / 10 |
| `f0028bd` | 0 / 10 |
| `914ea63` | 0 / 10 |
| `5be84e9` (main) | 0 / 10 |
| `7de6df9` (this branch, seeds 801 to 810) | 0 / 10 |
| `7de6df9` (seeds 811 to 820) | 0 / 10 |
| `ef123fa`, no reservation | 1 / 10 |
| `7de6df9`, no reservation | 0 / 10 |
| `0385fb8` + P1 new `expand()` without reservation | 4 / 10 |
| `0385fb8` + P2 new `expand()` with reservation | 1 / 10 |
| `0385fb8` + P3 gas counts Warpgates | 4 / 10 |
| `0385fb8` + P4 Cybernetics Core condition | 4 / 10 |
| `0385fb8` + P5 `warp_in_army` rewrite | 2 / 10 |
| `0385fb8` + P6 `.ready` army in `attack()` | 4 / 10 |

On seeds 801 to 820, `0385fb8` won 8 of 20 (Wilson 95 per cent interval 0.22 to 0.61) and
`7de6df9` won 0 of 20 (0.00 to 0.16); two-sided Fisher exact p = 0.003. That is a development
comparison, not a registered evaluation, but it is enough to treat the drop as real: it appears at
`ef123fa` and no later commit recovers it. Within `ef123fa`, the reservation (P2, 1 of 10) is the
clearest suspect; the warp-in rewrite (P5, 2 of 10) is weaker evidence, and with 10 games per cell
neither is separated from the others beyond noise. `ef123fa` without the reservation still won 1 of
10, so the reservation is unlikely to be the whole cause.

## Rebuild check (2026-12-08)

Local branch `bot-v5-rebuild`, commit `4555153`: `0385fb8` plus P1, P3, P4 and P6. Same setup as the
table above (Terran Harder, RandomBuild, AcropolisLE, class defaults, one game at a time), seeds 801
to 820, 20 games fixed in advance. Won 5 of 20 (Wilson 95 per cent interval 0.11 to 0.47): seeds
801, 803, 813, 815 and 819. No crashes or timeouts. Two-sided Fisher exact against `0385fb8` (8 of
20) p = 0.50, against `7de6df9` (0 of 20) p = 0.047, neither corrected for the many comparisons in
this log. The target of about 4 in 10 is neither confirmed nor ruled out. Seen, not checked in
replays: four of the five wins took 20 s of wall-clock, the shortest games of the batch.

### Planned before play: rebuild against `0385fb8`, 40 games each (2026-12-08)

Owen's choice. `4555153` (rebuild) and `0385fb8` each play seeds 821 to 860, same opponent, map and
flags as above, one game at a time, alternating, with the first arm swapped every seed. 80 games, no
early stop; a crash or a 15-minute timeout counts as a loss. Rule fixed in advance: if the rebuild
wins at least 6 games fewer than `0385fb8` on these 80 games, drop the four patches and build from
plain `0385fb8`; otherwise keep the rebuild as the base. The 20-game batches above do not count
towards the rule. This is a development choice, not a claim that the two are equal.

Result (2026-12-08): the rebuild won 14 of 40 (Wilson 95 per cent interval 0.22 to 0.50), `0385fb8`
17 of 40 (0.29 to 0.58). No crashes or timeouts. The rebuild is 3 wins behind, inside the limit of 6,
so by the rule the rebuild (`4555153`) is the base. Seen, not checked in replays: wins are the short
games (20 to 41 s of wall-clock, most under 30 s) and every game over 41 s was lost, in both arms.

### Why games are won and lost (2026-12-08, replays of the 80 games above)

Both players' views of all 80 replays, sampled every 45 loops (2 s), both arms pooled (31 wins, 49
losses). Exploratory and post hoc: several splits were tried, p values are two-sided Fisher and
uncorrected, and none shows cause. A wave is 8 or more bot army units past 45 per cent of the way to
the enemy start. Supply is each side's whole army.

| | Wins | Losses |
|---|---|---|
| First wave (median) | 5:03 | 5:05 |
| Our army / AI army supply at first wave (median) | 34 / 21 | 32 / 26 |
| Army value lost in first wave, ours / AI (median) | 1375 / 2400 | 1825 / 1075 |
| Waves sent (median) | 1 | 6 |
| Army value lost over the game, ours / AI (median) | 1425 / 3083 | 12775 / 2300 |

- The first wave's trade goes with the result: 25 of 26 won when the AI lost more army value than we
  did, 6 of 54 otherwise. With a lead of 10 or more supply at launch 24 of 37 were won, else 7 of 43.
- Win mix (gate 9): 21 of the 31 wins came from a single wave.
- A natural Nexus before the first wave (median 4:25): 14 of 51 won; no Nexus: 17 of 29 (p = 0.009).
  The split is in `0385fb8` (7 of 27 against 10 of 13) and not clear in the rebuild (7 of 24 against
  7 of 16, p = 0.50). It fits the Nexus reservation (P2) costing wins: 400 minerals less army.
- After a failed first wave the bot keeps sending waves at the 30-supply threshold into a growing
  army. In 42 of the 49 losses no group of 6 or more AI army units came near our bases before 11:30.

Candidate fixes, untested: no Nexus until the first wave is launched; a higher threshold after it.

### Planned before play: LATE_NATURAL against the rebuild, 40 games each (2026-12-08)

Owen's choice. Branch `bot-v5-late-natural`: the rebuild plus one change, no natural Nexus until the
first wave is sent or 7:00 of game time, against the rebuild `4555153`. Seeds 861 to 900, same
opponent, map, order and loss rules as the last 80 games (one at a time, alternating, 80 games, no
early stop). Why it may work: in the 80 replays the Nexus goes down at about 4:25 whenever the bank
happens to reach 400, and those games carry about 32 supply at the first wave against 36 without it.
Rule fixed in advance: keep the change if it wins at least 4 more games than the rebuild, drop it if
it wins fewer, and otherwise call it undecided and leave it off.

Result (2026-12-08): LATE_NATURAL (`a57102c`) won 30 of 40 (Wilson 95 per cent interval 0.60 to 0.86),
the rebuild `4555153` 15 of 40 (0.24 to 0.53); two-sided Fisher exact p = 0.0014. No crashes or
timeouts. By the rule the change is kept and `a57102c` is the new base. Limits: one map, Terran Harder
only, a development comparison. All 30 wins are still short (at most 40 s of wall-clock), so the gain is
in early wins; whether the long game changed is unknown. Replays not yet checked.

### Planned before play: BIG_SECOND_WAVE against LATE_NATURAL, 40 games each (2026-12-08)

Owen's choice. Branch `bot-v5-second-wave`: `a57102c` plus one change, against `a57102c`. Once a wave has
been sent and fewer than 10 supply of it are alive, the next wave waits for 80 supply instead of 30
(30 again at 190 total supply); the first wave and reinforcements to a living wave stay at 30. While it
waits, units may stand up to 10 from the rally point instead of 5. Seeds 901 to 940, same opponent, map,
order and loss rules (one at a time, alternating, 80 games, no early stop). 80 is a first guess, one try.
Only the games not won by the first wave can change, so 40 games per side is a weak test. Rule fixed in
advance: keep the change if it wins at least 4 more games, drop it if it wins fewer, otherwise
undecided and off.

Result (2026-12-08): 27 of 40 each (Wilson 95 per cent interval 0.52 to 0.80 for both). No crashes or
timeouts. By the rule: undecided, off; the base stays `a57102c`. Both arms' wins are the short games
(at most 33 s of wall-clock) and the 13 losses of each arm are of similar length (30 to 50 s against 33 to
44 s), so nothing suggests the change wins long games. Replays not checked, so whether the bot ever
gathered 80 supply is unknown. The base has now won 57 of 80 games on seeds 861 to 940 (0.61 to 0.80).

### Why long games are lost (2026-12-08, replays of the 26 losses above)

Both sides of all 26 losses, sampled every 45 loops (2 s). Exploratory; the wins were not extracted.

- The bot stays on one base: none of the base's 13 losses and 4 of BIG_SECOND_WAVE's 13 ever had a second
  Nexus. `expand()` waits for 400 banked minerals, and production spends them first: in those 13 base
  losses the sampled bank never passed 305 after 4:45. So LATE_NATURAL in practice means "no natural" once
  the first wave fails.
- Medians for the base's losses: 22 Probes and 3 Gateways throughout, against 43 SCVs at 10:00 and 67 at
  13:30. Mineral income falls from 895 at 5:00 to 615 at 10:00 and 139 by 14:30 as the main mines out. Unused
  gas reaches 1434 at 10:00, and by then the army is almost all Zealots (mean 9.6, with 0.8 Stalkers).
- BIG_SECOND_WAVE did gather: 9 of its 13 losses reached 80 army supply. Where about 80 supply crossed the
  map as one wave (seeds 901, 923, 930; AI army 60 to 82) it lost 4575 to 5050 of army value for 650 to 1075.
  Size alone did not win: no upgrades, no tech units.

Candidate fix, untested: once the first wave is dead, reserve minerals for the Nexus.

### Planned before play: SAVE_FOR_NATURAL against LATE_NATURAL, 40 games each (2026-12-08)

Owen's choice. Branch `bot-v5-save-natural` (`0a3e402`): `a57102c` plus one change, against `a57102c`. Once
the first wave is dead (under 10 supply alive), the bot spends only on the natural Nexus until it is
placed, for at most 90 s, once per game. Three smoke games first (seeds 981 to 983: two wins, one loss)
checked the mechanism: in the loss the Nexus was down by 6:02 and Probes reached 44 by 9:02. Seeds 941
to 980, same opponent, map, order and loss rules (one at a time, alternating, 80 games, no early stop).
Rule fixed in advance: keep the change if it wins at least 4 more games, drop it if it wins fewer,
otherwise undecided and off.

### Unspent gas: cause and fix (2026-12-08, not yet tested in games)

Cause, from the code: `train_army` and `warp_in_army` buy a Stalker when they can afford one and a
Zealot otherwise. A Zealot costs 100 minerals and no gas, a Stalker 125 and 50, so when minerals are the
bottleneck each 100 minerals goes to a Zealot before 125 is ever reached, and the gas piles up.
Fix on branch `bot-v5-spend` (`a992f5f`, on top of `0a3e402`), active only once the first wave is dead:
STALKERS_FIRST waits for a Stalker while 100 or more gas is banked; UPGRADES, with two ready Nexuses and
four Gateways, buys Forge, Ground Weapons 1, Twilight Council, Charge, Ground Armor 1, Weapons 2 and
Armor 2 in that order, holding minerals for an item whose gas is there. Both numbers are first guesses.

Tracking: on that branch every game writes `<replay>.summary.json` (resources and army every 30 s,
totals, upgrade times), and `scripts/batch_summary.py` makes the table per arm and result. The replay
viewer's stats now also give unspent resources, collected and spent totals, and upgrades, for both sides.

### Result: SAVE_FOR_NATURAL (2026-12-08)

SAVE_FOR_NATURAL (`0a3e402`) won 24 of 40 (Wilson 95 per cent interval 0.45 to 0.74), the base `a57102c`
26 of 40 (0.50 to 0.78). No crashes or timeouts. By the rule it is dropped; the base stays `a57102c`, now 83
of 120 on seeds 861 to 980 (0.60 to 0.77). The gap is well within noise, so this is no evidence of harm. Its
losses lasted longer (41 to 77 s of wall-clock against 34 to 57 s).

### Trial games for the gas fix (2026-12-08, seeds 984 to 991, SAVE_FOR_NATURAL on)

Mechanism checks, not a comparison. `a992f5f` (STALKERS_FIRST, UPGRADES): seeds 984 and 985, both losses; gas
stopped climbing but held at 650 to 950 from 8:00 to 14:00, so `5c261c1` adds GAS_WHEN_NEEDED: no third
Assimilator while 300 gas is banked. `5c261c1`: seeds 986 to 991, four wins and two losses (987, 991). In those
two losses unspent gas was 186 and 214 at 10:00 and at most 214 up to 14:00 (the base's losses: median
1434 at 10:00 and 2562 at 13:30), the army was all Stalkers, and Charge, Weapons 1, Armor 1 and Weapons
2 finished at about 11:00, 11:20, 13:30 and 16:00. Both games still sent 30-supply waves every
two minutes or so and lost 18375 and 19250 of army value for 5800 each.

UPGRADES needs a second base, which the base never builds in a long game, so the gas fix depends on the
dropped SAVE_FOR_NATURAL. Candidate next test, as one long-game package: SAVE_FOR_NATURAL, the gas fix and
BIG_SECOND_WAVE together against `a57102c`.

### Planned before play: GATHER_FIRST_WAVE against the base, 40 games each (2026-12-08)

Owen's choice: make the first attack stronger. In the replays already extracted the first wave arrives strung
out: at first contact, in games without a second Nexus, a median 9 of 15 units were within 10 of the front
unit in wins and 7 in losses (4.5 to 8 in the middle half), with the same unit mix, the same time and the same
enemy army supply (24). Zealots walk slower than Stalkers, over a path of about 158. Exploratory.

Branch `bot-v5-gather` (`16af18e`): the first wave attack-moves to a point 55 from the enemy start on the shortest
path, and attacks once 90 per cent of it is within 8 of that point, or 60 s after leaving. Both arms run from
that commit, with the switch on and off; SAVE_FOR_NATURAL and the gas switches are off in both, so the "off" arm
plays like `a57102c`, plus the resource summary. Trial games, seeds 992 to 997: the first four found no path
(fixed), the last two gathered 14 of 15 units in about 31 s. Seeds 2001 to 2040 (A1's evaluation seeds start at
1000), same opponent, map, order and loss rules (one at a time, alternating, 80 games, no early stop). Rule
fixed in advance: keep the change if it wins at least 4 more games, drop it if it wins fewer, otherwise undecided
and off.

Result (2026-12-08): GATHER_FIRST_WAVE won 30 of 40 (Wilson 95 per cent interval 0.60 to 0.86), the base 27 of 40
(0.52 to 0.80). No crashes or timeouts. Three more wins is short of the four the rule asks for: undecided, off.
The base has now won 110 of 160 on seeds 861 to 980 and 2001 to 2040 (0.61 to 0.75).

Resources and upgrades (medians, from the new game summaries):

| | Base wins (27) | Base losses (13) | Gather wins (30) | Gather losses (10) |
|---|---|---|---|---|
| Army supply at 5:00 | 36 | 38 | 38 | 38 |
| Unspent minerals / gas at 5:00 | 110 / 352 | 90 / 394 | 110 / 356 | 105 / 324 |
| Game length (s) | 479 | 870 | 492 | 871 |
| Gas collected / unspent at the end | 2008 / 948 | 4080 / 2698 | 2118 / 1066 | 4006 / 2757 |
| Army value lost / killed | 1250 / 2650 | 9525 / 2050 | 1312 / 2738 | 9612 / 2400 |

Every game researched Warp Gate (about 3:50) and nothing else.

### Planned before play: FOURTH_GATEWAY against the base, 40 games each (2026-12-08)

Owen's choice. Branch `bot-v5-fourgate` (`ee70fa6`): four Gateways instead of three on one base, the fourth once
the Cybernetics Core is ready. Why: about 240 minerals sit idle at 4:00. Both arms run from that commit with the
switch on and off; GATHER_FIRST_WAVE and the long-game switches are off in both. Trial games (seeds 2081 on and
off, 2082 on: a loss, a win, a win): the switch spent the idle minerals, but the first wave left at 4:24 and 4:22
against 4:25 without it, and more of the later units were Zealots, so little gain is expected. Seeds 2041
to 2080, same opponent, map, order and loss rules (one at a time, alternating, 80 games, no early stop). Rule fixed
in advance: keep the change if it wins at least 4 more games, drop it if it wins fewer, otherwise undecided and off.

Result (2026-12-08): FOURTH_GATEWAY won 22 of 40 (Wilson 95 per cent interval 0.40 to 0.69), the base 24 of 40 (0.45
to 0.74). No crashes or timeouts. By the rule it is dropped; the gap is within noise. The base has now won 134
of 200 on seeds 861 to 980 and 2001 to 2080 (0.60 to 0.73).

Resources and upgrades (medians, wins and losses separately):

| | Base wins (24) | Base losses (16) | Four wins (22) | Four losses (18) |
|---|---|---|---|---|
| Unspent minerals / gas at 4:00 | 240 / 340 | 240 / 344 | 130 / 444 | 120 / 474 |
| Army supply at 4:00 / 5:00 | 24 / 38 | 24 / 34 | 24 / 37 | 24 / 33 |
| Zealots / Stalkers at 5:00 | 6 / 13 | 6 / 11 | 12 / 6 | 13 / 4.5 |
| Unspent gas at 5:00 / at the end | 350 / 946 | 372 / 3095 | 644 / 1625 | 654 / 3921 |
| Army value lost / killed | 1038 / 2538 | 9775 / 2350 | 1625 / 2738 | 8912 / 2812 |

The first wave left 3 s earlier (4:24 against 4:27) with the same supply. The fourth Gateway turned Stalkers into
Zealots: with minerals spread over four Gateways the bank rarely reaches a Stalker's 125. Every game researched Warp
Gate (about 3:55) and nothing else.

### Planned before play: UPGRADES against the base, 40 games each (2026-12-08)

Owen asked for upgrades. Branch `bot-v5-upgrades` (`c560acc`): from the moment the first wave leaves, on one base too, the
bot buys Forge, Ground Weapons 1, Twilight Council, Charge, Ground Armor 1, Weapons 2 and Armor 2 in that order
of priority, holding minerals for an item whose gas is there. The first wave itself is untouched. Both arms run from
that commit with the switch on and off; every other switch tested today except LATE_NATURAL is off in both. Trial
games, seeds 2083 to 2088: five wins and a loss; Charge finished at about 7:00 and Weapons 1 at about 7:15, and the
loss also reached Armor 1 (9:22) and Weapons 2 (12:02). Wins end at about 7:40, so upgrades can mostly change only
longer games. Seeds 2101 to 2140, same opponent, map, order and loss rules (one at a time, alternating, 80 games,
no early stop). Rule fixed in advance: keep the change if it wins at least 4 more games, drop it if it wins fewer,
otherwise undecided and off.

Result (2026-12-08): UPGRADES won 25 of 40 (Wilson 95 per cent interval 0.47 to 0.76), the base 22 of 40 (0.40 to
0.69). No crashes or timeouts. Three more wins is short of the four the rule asks for: undecided. The base has
now won 156 of 240 on seeds 861 to 980, 2001 to 2080 and 2101 to 2140 (0.59 to 0.71).

Resources and upgrades (medians):

| | Base wins (22) | Base losses (18) | Upgrades wins (25) | Upgrades losses (15) |
|---|---|---|---|---|
| Army supply at 5:00 / 8:00 | 36 / 48 | 34 / 25 | 34 / 44 | 32 / 20 |
| Unspent gas at 5:00 / 8:00 | 356 / 870 | 354 / 863 | 394 / 1012 | 394 / 1016 |
| Gas unspent at the end | 1010 | 2803 | 1112 | 2900 |
| Army value lost / killed | 1250 / 2600 | 9862 / 2075 | 2250 / 2575 | 8275 / 3350 |
| Charge / Weapons 1 (games, time) | none | none | 25, 25 (6:59, 7:15) | 15, 15 (7:00, 7:14) |
| Armor 1 / Weapons 2 / Armor 2 (games) | none | none | 5 / 0 / 0 | 15 / 14 / 7 |

The upgrades do not reduce the unspent gas: their cost in gas is small beside the surplus.

### Planned before play: CHRONO_BOOST, 40 games each (2026-12-08)

Owen's choice. Branch `bot-v5-chrono` (`26956f1`): Nexus energy goes to Probes up to 20, then research, then Gateways
(after the first wave, Gateways only with 100 energy banked). Both arms run from that commit with the switch on and
off. UPGRADES is on in both, at Owen's request, although its own test was undecided. Trial games, seeds 2089 to 2091:
three wins; energy never passed about 50, Warp Gate finished at about 3:41 (3:56 in the test above), and the first wave
left at 4:18 to 4:25. Seeds 2141 to 2180, same opponent, map, order and loss rules (one at a time, alternating, 80
games, no early stop). Rule fixed in advance: keep the change if it wins at least 4 more games, drop it if it wins
fewer, otherwise undecided and off.

Result (2026-12-08): CHRONO_BOOST won 35 of 40 (Wilson 95 per cent interval 0.74 to 0.95), off 28 of 40 (0.55 to
0.82). No crashes or timeouts. Seven more wins: kept by the rule. The two-sided Fisher p is 0.10, so the size of the
gain is uncertain.

Resources and upgrades (medians):

| | Off, wins (28) | Off, losses (12) | Chrono wins (35) | Chrono losses (5) |
|---|---|---|---|---|
| Unspent Nexus energy at 5:00 | 200 | 200 | 36 | 36 |
| Army supply at 4:00 / 5:00 | 24 / 34 | 24 / 34 | 24 / 34 | 24 / 24 |
| Unspent minerals / gas at 5:00 | 40 / 398 | 52 / 392 | 45 / 364 | 25 / 352 |
| Unspent gas at the end | 1027 | 2689 | 970 | 2840 |
| Army value lost / killed | 1112 / 2350 | 8088 / 3025 | 975 / 2350 | 7975 / 4575 |
| Warp Gate / Charge / Weapons 1 | 3:57 / 6:57 / 7:14 | 3:57 / 6:58 / 7:16 | 3:40 / 6:48 / 7:02 | 3:40 / 6:53 / 6:50 |
| Armor 1 / Weapons 2 / Armor 2 (games) | 2 / 0 / 0 | 12 / 12 / 2 | 2 / 0 / 0 | 5 / 4 / 4 |

Workers (22) and median army supply at 4:00 and 5:00 in wins are the same in both arms, so these medians do not show
where the gain comes from. Unspent gas is unchanged.

### Planned before play: the gas fix, 40 games each (2026-12-08)

Owen asked for the unspent gas to be fixed. Branch `bot-v5-gas` (`0a58eab`), three switches tested together:
STALKERS_FIRST (with 100 gas banked, wait for a Stalker instead of buying a Zealot, now from the start of the game),
GAS_BALANCE (Probes leave gas at 300 banked and may return at 150, unless the minerals are already crowded) and
GAS_WHEN_NEEDED (no third Assimilator while 300 is banked). Both arms run from that commit with all three on or all
three off; UPGRADES and CHRONO_BOOST are on in both. Trial games, seeds 2092 to 2094: two wins and a loss. Gas was 90
to 184 at 5:00 (about 360 in the Chrono test) and under 200 through 10:00 except before the first wave; in the loss it
climbed again from about 10:30, to 688 at 15:00, as the only base mined out. The first wave was 12 to 14 Stalkers and
2 to 3 Zealots and left at 4:25 to 4:27. Seeds 2181 to 2220, same opponent, map, order and loss rules (one at a time,
alternating, 80 games, no early stop). Rule fixed in advance: keep the change if it wins at least 4 more games, drop
it if it wins fewer, otherwise undecided and off.

Result (2026-12-08): the gas fix won 29 of 40 (Wilson 95 per cent interval 0.57 to 0.84) and so did the base. One
gas fix game was a tie, counted as a loss. No crashes or timeouts. Undecided and off by the rule. The base with
Chrono and upgrades has now won 64 of 80 on seeds 2141 to 2220.

Resources and upgrades (medians; the tie is with the losses):

| | Base wins (29) | Base losses (11) | Gas fix wins (29) | Gas fix losses (11) |
|---|---|---|---|---|
| Unspent minerals / gas at 5:00 | 55 / 372 | 40 / 364 | 70 / 108 | 50 / 152 |
| Unspent gas at 8:00 / the end | 1006 / 1018 | 978 / 2822 | 135 / 136 | 124 / 638 |
| Zealots / Stalkers at 5:00 | 8 / 8 | 8 / 5 | 4 / 13 | 3 / 13 |
| Army supply at 5:00 / 8:00 | 32 / 46 | 28 / 22 | 34 / 51 | 30 / 14 |
| Army value lost / killed | 1500 / 2325 | 8175 / 3275 | 1050 / 2325 | 9950 / 3150 |
| Charge / Weapons 1 | 6:47 / 6:59 | 6:49 / 6:56 | 7:01 / 7:00 | 6:59 / 7:05 |
| Armor 1 / Weapons 2 / Armor 2 (games) | 5 / 1 / 0 | 11 / 10 / 7 | 2 / 1 / 1 | 11 / 10 / 4 |

The fix does what it was built to do: the surplus becomes Stalkers. It did not change the wins. Minerals are spent
in both arms, so a Stalker replaces a Zealot and the army grows little.

### Planned before play: VOID_RAYS against the base, 40 games each (2026-12-08)

Owen's choice. Branch `bot-v5-air` (`c27b8bd`): from the moment the first wave leaves, after upgrades in priority, the bot
builds one Stargate and trains Void Rays from it, holding minerals for one whose gas and supply are there. Void Rays
join the waves and count 4 supply each. Both arms run from that commit with the switch on and off; UPGRADES and
CHRONO_BOOST are on and the gas fix is off in both. Trial games, seeds 2095 to 2097: three wins. The first Void Ray was
out between 6:00 and 7:00, with one or two by 8:00 and five by 11:00 in the long game, which still had 810 gas banked
at the last sample. The first wave is unchanged and wins usually end by about 8:00, so a difference can come mainly from
longer games; the enemy army is mostly Marines, which shoot up, so little gain is expected. Seeds 2221 to 2260,
same opponent, map, order and loss rules (one at a time, alternating, 80 games, no early stop). Rule fixed in advance:
keep the change if it wins at least 4 more games, drop it if it wins fewer, otherwise undecided and off.

Result (2026-12-08): VOID_RAYS won 35 of 40 (Wilson 95 per cent interval 0.74 to 0.95), the base 36 of 40 (0.77 to
0.96). No crashes or timeouts. One fewer win: dropped by the rule; the gap is within noise. The base with Chrono and
upgrades has now won 100 of 120 on seeds 2141 to 2260 (0.76 to 0.89). The first 35 of those wins are from the test that
selected Chrono; the two tests since then are 65 of 80.

Resources and upgrades (medians):

| | Base wins (36) | Base losses (4) | Void Ray wins (35) | Void Ray losses (5) |
|---|---|---|---|---|
| Unspent minerals / gas at 5:00 | 45 / 381 | 52 / 354 | 45 / 264 | 30 / 260 |
| Unspent gas at 8:00 / the end | 1042 / 958 | 1030 / 3032 | 490 / 562 | 490 / 1700 |
| Most Void Rays at once | none | none | 2 | 3 |
| Army supply at 5:00 / 8:00 | 32 / 47 | 30 / 20 | 28 / 52 | 26 / 18 |
| Army value lost / killed | 1175 / 2212 | 8400 / 4088 | 1450 / 2375 | 9575 / 6950 |
| Charge / Weapons 1 | 6:51 / 6:59 | 6:48 / 7:03 | 6:45 / 7:00 | 6:56 / 7:00 |
| Armor 1 / Weapons 2 / Armor 2 (games) | 4 / 2 / 1 | 4 / 4 / 4 | 5 / 0 / 0 | 5 / 5 / 5 |

The Stargate costs about 4 army supply at 5:00, during the first attack, and the median win was 32 s later. At 36 of
40 the base leaves the 4-win rule almost no room against Harder, so further switches need a stronger opponent.
