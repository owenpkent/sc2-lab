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
