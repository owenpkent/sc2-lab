# A1 C3 replay audit (2026-12-03)

The 10 wins drawn by the harness (seed 4242) from all 214 evaluation wins: seeds 1109, 1033, 1007,
1179, 1102, 1100, 1084, 1070, 1047, 1135. Audited n = 10. Rubric from the registration: a win "rests
on a single exploit" when the replay shows it came from one opponent malfunction and not from army
strength (units stuck or idle while being killed, a pathing failure, or the opponent not rebuilding
after an early loss it could afford to replace).

Method: each replay was stepped on the Linux build 4.9.2 with `scripts/replay_view/extract.py` from
`main` at `0afc3fa` (the viewer's last commit is `8d67402`; the scripts are not on the A1 branch; the
extracted files are in the untracked `replays/views/a1_audit/`) (raw
interface, player 1, every 11 game loops; the game's own result was Victory in all 10 and matched
the replay metadata) and rendered with `render.py`. The numbers below come from the extracted unit
lists (enemy units only when visible to the bot). Two games were also checked by eye from rendered
frames near the end (1179, level 4, AcropolisLE: 24 Stalkers moving into the enemy base with 22
enemy units and structures visible; 1100, level 3, Simple64: the Stalker army inside the enemy
base with 3 structures left). The other eight were judged from the extracted numbers only.

Limits: the audit uses a top-down capture without terrain or the game's graphics, so a stuck or
idle enemy unit would only show as a unit that does not move; no such pattern was looked for
frame by frame. "How the game ended" is inferred: the visible enemy structures fall to zero with
the bot's army present, and a melee game ends when one side has no structures left; no game reached
the time limit and none had the opponent leave (built-in AIs do not leave).

| Seed | Level | Map | Length | How the game ended | Single exploit | What was seen |
|---|---|---|---|---|---|---|
| 1007 | 1 | Simple64 | 357 s | all enemy structures destroyed | no | own army 21 units at the end; 0 enemy structures still visible 60 s before the end; up to 3 enemy army units and 6 enemy structures seen during the game |
| 1033 | 1 | AcropolisLE | 382 s | all enemy structures destroyed | no | own army 24 units at the end; 0 enemy structures still visible 60 s before the end; up to 3 enemy army units and 6 enemy structures seen during the game |
| 1047 | 1 | AcropolisLE | 444 s | all enemy structures destroyed | no | own army 29 units at the end; 12 enemy structures still visible 60 s before the end; up to 5 enemy army units and 13 enemy structures seen during the game |
| 1070 | 2 | Simple64 | 402 s | all enemy structures destroyed | no | own army 20 units at the end; 10 enemy structures still visible 60 s before the end; up to 5 enemy army units and 11 enemy structures seen during the game |
| 1084 | 2 | AcropolisLE | 399 s | all enemy structures destroyed | no | own army 24 units at the end; 5 enemy structures still visible 60 s before the end; up to 3 enemy army units and 9 enemy structures seen during the game |
| 1100 | 3 | Simple64 | 693 s | all enemy structures destroyed | no | own army 31 units at the end; 6 enemy structures still visible 60 s before the end; up to 12 enemy army units and 13 enemy structures seen during the game |
| 1102 | 3 | Simple64 | 485 s | all enemy structures destroyed | no | own army 23 units at the end; 12 enemy structures still visible 60 s before the end; up to 6 enemy army units and 18 enemy structures seen during the game |
| 1109 | 3 | Simple64 | 715 s | all enemy structures destroyed | no | own army 33 units at the end; 5 enemy structures still visible 60 s before the end; up to 12 enemy army units and 9 enemy structures seen during the game |
| 1135 | 3 | AcropolisLE | 641 s | all enemy structures destroyed | no | own army 32 units at the end; 6 enemy structures still visible 60 s before the end; up to 12 enemy army units and 12 enemy structures seen during the game |
| 1179 | 4 | AcropolisLE | 683 s | all enemy structures destroyed | no | own army 32 units at the end; 19 enemy structures still visible 60 s before the end; up to 15 enemy army units and 24 enemy structures seen during the game |

Mix by level: level 1, 3 wins; level 2, 2; level 3, 4; level 4, 1; levels 5 to 7, none drawn. All
10 ended with the enemy's structures destroyed by an army of 20 to 33 units; none rests on a single
exploit under the rubric, as far as this capture shows. The sample is weighted to the low levels
because it is drawn from all wins, most of which are at levels 1 to 3; it says little about level 4,
the level L* rests on (one audited win).
