# Human Protoss vs Terran timing benchmark, 2026-12-04

This is a descriptive benchmark of strong human players against human opponents. It is not a bot evaluation and it banks nothing in LEARNINGS. The numbers are development targets for v5, not proof that matching them wins at VeryHard.

Source: 200 replays drawn with seed 20261204 (build 4.9.2, both MMR at least 4500, Unplugged split train or none), two strata of 100 that are never pooled: A is Acropolis LE, B is every other map. Each replay was played back from the Protoss player's side. Cells read `median (Q1 to Q3) n of N`: n games with the value, N games in the column that played. A value is missing when the game ended before the milestone, the player never expanded or built the gas, or no enemy army unit was seen; those games are counted in N and not in n. Times are game time (Faster, m:ss) and are sampled every 0.5 s.

This table was regenerated on 2026-12-04 after the review fixes: fixed column order, and the wins and losses split uses a validated result, valid only when the end record is not truncated and the terminal observation and the replay header give the same result (no loop tolerance). In these exports the observation ends 0 loops before the header duration in 127 replays, 22 to 41 in 63, 49 to 72 in 6 and 420 to 7227 in 4 (column end_shortfall_loops of the timings CSV, audit only); no end record is truncated and one game (Undecided against a header Tie) has no valid result.

## Stratum A

100 sampled, 100 played, 0 failed. Protoss results in the sample: 50 wins, 49 losses, 1 other. Observed player not Protoss: 0.

Validated results among the 100 played: 50 wins, 49 losses, 1 without a valid result (1 conflict: observation Undecided, header Tie). The wins and losses columns use only the validated result.

| Metric | All results (n=100) | Protoss wins (n=50) | Protoss losses (n=49) | No valid result (n=1) |
|---|---|---|---|---|
| Workers at 3:00 | 26 (24 to 27) 91 of 100 | 26 (23.75 to 27.25) 44 of 50 | 26 (24 to 27) 47 of 49 | none (0 of 1) |
| Workers at 5:00 | 40 (36 to 44) 89 of 100 | 40 (34.75 to 44) 44 of 50 | 41 (37 to 43) 45 of 49 | none (0 of 1) |
| Workers at 8:00 | 56 (47.25 to 60.75) 62 of 100 | 56.5 (47.75 to 64.25) 28 of 50 | 56 (47.5 to 59) 34 of 49 | none (0 of 1) |
| Peak workers | 56 (39 to 66.25) 100 of 100 | 55.5 (37.25 to 65.75) 50 of 50 | 58 (45 to 67) 49 of 49 | 19 (19 to 19) 1 of 1 |
| Natural townhall start | 1:28 (1:24 to 1:40) 87 of 100 | 1:24 (1:23 to 1:37) 40 of 50 | 1:34 (1:25 to 1:40) 46 of 49 | 1:29 (1:29 to 1:29) 1 of 1 |
| Natural townhall complete | 2:38 (2:34 to 2:50) 84 of 100 | 2:34 (2:34 to 2:45) 38 of 50 | 2:45 (2:36 to 2:50) 46 of 49 | none (0 of 1) |
| Second gas start | 1:47 (1:40 to 1:54) 93 of 100 | 1:42 (1:40 to 1:54) 45 of 50 | 1:50 (1:42 to 1:54) 48 of 49 | none (0 of 1) |
| Army supply at 4:00 | 7 (4.25 to 9) 90 of 100 | 6.5 (4 to 9.25) 44 of 50 | 7 (6 to 9) 46 of 49 | none (0 of 1) |
| Army supply at 5:00 | 14 (10 to 17) 89 of 100 | 16 (10.75 to 18) 44 of 50 | 13 (10 to 17) 45 of 49 | none (0 of 1) |
| Army supply at 6:00 | 22 (18 to 26) 80 of 100 | 22 (18 to 27) 37 of 50 | 21 (17 to 25) 43 of 49 | none (0 of 1) |
| First enemy army unit seen | 2:24 (2:09 to 2:36) 93 of 100 | 2:21 (2:02 to 2:33) 45 of 50 | 2:27 (2:11 to 2:36) 48 of 49 | none (0 of 1) |
| Own army supply then | 2 (2 to 4) 93 of 100 | 2 (0 to 4) 45 of 50 | 4 (2 to 4) 48 of 49 | none (0 of 1) |

## Stratum B

100 sampled, 100 played, 0 failed. Protoss results in the sample: 51 wins, 49 losses, 0 other. Observed player not Protoss: 0.

Validated results among the 100 played: 51 wins, 49 losses, 0 without a valid result. The wins and losses columns use only the validated result.

| Metric | All results (n=100) | Protoss wins (n=51) | Protoss losses (n=49) | No valid result (n=0) |
|---|---|---|---|---|
| Workers at 3:00 | 25 (24 to 27) 94 of 100 | 25 (24 to 27) 48 of 51 | 25 (24 to 26.75) 46 of 49 | none (0 of 0) |
| Workers at 5:00 | 40 (35 to 43) 89 of 100 | 40 (37 to 43) 45 of 51 | 39 (33.75 to 42.25) 44 of 49 | none (0 of 0) |
| Workers at 8:00 | 55 (47 to 60) 73 of 100 | 57.5 (49.25 to 60) 38 of 51 | 49 (39.5 to 58.5) 35 of 49 | none (0 of 0) |
| Peak workers | 57.5 (40 to 66.5) 100 of 100 | 60 (41 to 69.5) 51 of 51 | 49 (40 to 63) 49 of 49 | none (0 of 0) |
| Natural townhall start | 1:35 (1:24 to 1:57) 90 of 100 | 1:36 (1:25 to 2:02) 46 of 51 | 1:35 (1:23 to 1:51) 44 of 49 | none (0 of 0) |
| Natural townhall complete | 2:45 (2:34 to 3:07) 90 of 100 | 2:46 (2:35 to 3:12) 46 of 51 | 2:45 (2:34 to 3:01) 44 of 49 | none (0 of 0) |
| Second gas start | 1:46 (1:39 to 1:56) 94 of 100 | 1:46 (1:38 to 1:54) 47 of 51 | 1:47 (1:41 to 1:56) 47 of 49 | none (0 of 0) |
| Army supply at 4:00 | 7 (5.5 to 9.5) 91 of 100 | 6 (5.25 to 9) 46 of 51 | 7 (6 to 10) 45 of 49 | none (0 of 0) |
| Army supply at 5:00 | 14 (12 to 18) 89 of 100 | 15 (13 to 18) 45 of 51 | 13 (10.75 to 17.25) 44 of 49 | none (0 of 0) |
| Army supply at 6:00 | 22 (18 to 26) 82 of 100 | 21.5 (18.25 to 25.75) 42 of 51 | 23 (17.75 to 26) 40 of 49 | none (0 of 0) |
| First enemy army unit seen | 2:27 (2:09 to 2:38) 96 of 100 | 2:31 (2:16 to 2:41) 48 of 51 | 2:26 (2:07 to 2:32) 48 of 49 | none (0 of 0) |
| Own army supply then | 2 (2 to 4) 96 of 100 | 4 (2 to 4) 48 of 51 | 2 (2 to 2.5) 48 of 49 | none (0 of 0) |

## v5 for comparison

From the v5 development log (branch bot-v5-validation), games 11 to 16 against the built-in AI. Nexus start and ready are the bot's own record; the human natural columns above come from the health-fraction rule in timings.py, which matched the 71 s Nexus build time in the pilot.

| Game | Opponent | Result | Nexus ordered | Nexus start | Nexus ready | Probes 3, 5, 8 min |
|---|---|---|---|---|---|---|
| 11 | AcropolisLE Hard | Victory | 3:23 | 3:31 | 4:42 | 22, 30, 44 |
| 12 | AcropolisLE Harder | Victory | 3:12 | 3:19 | 4:31 | 22, 32, 44 |
| 13 | AcropolisLE VeryHard | Defeat | 3:21 | 3:29 | 4:40 | 22, 30, 44 |
| 14 | Simple64 Hard | Victory | 3:16 | 3:25 | 4:36 | 22, 30, 44 |
| 15 | Simple64 Harder | Victory | 3:15 | 3:23 | 4:35 | 22, 31, 44 |
| 16 | Simple64 VeryHard | Defeat | 3:18 | 3:27 | 4:38 | 22, 25, n/a |

Medians over the six games: Nexus start 3:26, ready 4:37; Probes at 3:00 22, at 5:00 30, at 8:00 44 (5 games).

The VeryHard win of 2026-12-03 on AcropolisLE (timings.py on its export): workers 22, 24, 44 at 3, 5, 8 min, natural start 4:26, natural complete 5:36, second gas 1:07, army supply 24, 30, 20 at 4, 5, 6 min. (Carried over unchanged from the first version of this page; that export is not part of this regeneration.)

Played in all: 200 of 200.
