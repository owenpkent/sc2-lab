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

The top-down Protoss view shows structure cleanup with a 20 to 33 unit army present. Enemy
observations in that view are visibility-limited. The Terran follow-up below checks the rubric
and confirms all ten terminal Defeats. Each last sampled frame has a single Terran structure
remaining. Structure destruction is the inferred ending for all ten wins during base cleanup.

| Seed | Level | Map | Length | What the Protoss view showed |
|---|---|---|---|---|
| 1007 | 1 | Simple64 | 357 s | own army 21 units at the end; 0 enemy structures still visible 60 s before the end; up to 3 enemy army units and 6 enemy structures seen during the game |
| 1033 | 1 | AcropolisLE | 382 s | own army 24 units at the end; 0 enemy structures still visible 60 s before the end; up to 3 enemy army units and 6 enemy structures seen during the game |
| 1047 | 1 | AcropolisLE | 444 s | own army 29 units at the end; 12 enemy structures still visible 60 s before the end; up to 5 enemy army units and 13 enemy structures seen during the game |
| 1070 | 2 | Simple64 | 402 s | own army 20 units at the end; 10 enemy structures still visible 60 s before the end; up to 5 enemy army units and 11 enemy structures seen during the game |
| 1084 | 2 | AcropolisLE | 399 s | own army 24 units at the end; 5 enemy structures still visible 60 s before the end; up to 3 enemy army units and 9 enemy structures seen during the game |
| 1100 | 3 | Simple64 | 693 s | own army 31 units at the end; 6 enemy structures still visible 60 s before the end; up to 12 enemy army units and 13 enemy structures seen during the game |
| 1102 | 3 | Simple64 | 485 s | own army 23 units at the end; 12 enemy structures still visible 60 s before the end; up to 6 enemy army units and 18 enemy structures seen during the game |
| 1109 | 3 | Simple64 | 715 s | own army 33 units at the end; 5 enemy structures still visible 60 s before the end; up to 12 enemy army units and 9 enemy structures seen during the game |
| 1135 | 3 | AcropolisLE | 641 s | own army 32 units at the end; 6 enemy structures still visible 60 s before the end; up to 12 enemy army units and 12 enemy structures seen during the game |
| 1179 | 4 | AcropolisLE | 683 s | own army 32 units at the end; 19 enemy structures still visible 60 s before the end; up to 15 enemy army units and 24 enemy structures seen during the game |

## Follow-up on the registered exploit rubric (2026-12-03)

The same ten replays were stepped from the Terran perspective (player 2, Linux Base74741,
burnysc2 7.3.0, raw observations every 22 loops, about one game second). The follow-up used
own unit tags, positions, health, first orders, weapon cooldown, production and bank/supply data.
For each replay:

- **Stuck or idle under fire.** Count armed nonworkers other than structures within 12 map units
  of visible Protoss combat units. Check motion of at least 0.65 units between samples and
  positive weapon cooldown as evidence of fighting. Inspect any stationary window of at least
  2.8 seconds under contact with at least 8 health lost and no positive sampled cooldown.
- **Pathing.** Inspect runs of at least 7.5 seconds within one unit of the same position while
  the first order is the same point MOVE, PATROL or attack-move at least three units away.
- **Rebuilding.** For exposed combat losses with at least 60 seconds left, check for new combat
  units in the 60 seconds after the first cluster of losses (two within 12 seconds), or after
  the first loss if there is no cluster. Inspect the first production loss with at least 60 seconds left
  against new capacity, output from surviving producers, resources, supply and nearby attacks.

| Seed | Exposed / moved / fired Terran combat units | Stationary damage / pathing flags | New combat units after early loss | Single exploit |
|---|---:|---:|---:|---|
| 1007 | 4 / 3 / 4 | 0 / 0 | No early exposed loss | No evidence |
| 1033 | 4 / 1 / 4 | 0 / 0 | No early exposed loss | No evidence |
| 1047 | 9 / 5 / 8 | 0 / 0 | 2 | No evidence |
| 1070 | 8 / 6 / 8 | 0 / 0 | 2 | No evidence |
| 1084 | 7 / 5 / 6 | 0 / 0 | 2 | No evidence |
| 1100 | 32 / 29 / 29 | 0 / 0 | 4 | No evidence |
| 1102 | 23 / 14 / 21 | 0 / 0 | 5 | No evidence |
| 1109 | 51 / 47 / 42 | 1 / 0 | 6 | No evidence |
| 1135 | 34 / 31 / 30 | 0 / 0 | 4 | No evidence |
| 1179 | 44 / 42 / 42 | 0 / 0 | 6 | Unresolved late rebuilding |

The damage flag in 1109 is a Hellion at 540.2 to 543.1 s. Its MOVE order changed to
MORPH_HELLBAT and its health fell to 18 while eight Stalkers were nearby. The stationary segment
coincided with the morph.

Four replays had a first production loss with at least 60 seconds left. No new production
building appeared in the minute after those first losses. In 1100 (Starport), 1109 (Factory) and
1135 (Barracks), surviving production yielded five, five and one combat units, respectively,
while under pressure. In 1179 the Starport was last seen at 581.4 s. Six new combat units had
appeared after the first army loss earlier in the game. None finished in the minute after the
Starport loss, despite spare supply, 163 to 413 minerals and an idle ready Barracks in the sampled
interval.
Protoss combat units were within 14 units of Terran production throughout the interval. A Barracks
queued a Marine at 631.5 s and was lost before it finished. The role of the late rebuild failure
in the win remains unresolved.

The screens can miss short events between samples and unfulfilled unit-target orders. Positive
cooldown is sampled evidence of firing. The audit finds no replay with evidence that a single
exploit caused the win, with one case unresolved. Even counting that case, the audit remains below
K3's six-of-ten threshold. Mix by level: 3 at level 1, 2 at level 2, 4 at level 3 and 1 at level 4.
The sample includes one level 4 win, whose late rebuild check is inconclusive.
