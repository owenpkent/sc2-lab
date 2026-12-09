# v5 switch screen (2026-12-08)

Development games, not a registered evaluation. Nothing here is banked or enters LEARNINGS. The
plan below was written and committed before the first game.

## Question

At the newest v5 commit, which of the ten boolean switches helps, hurts or does nothing when it
alone is flipped from its class default?

## Plan (fixed before play)

- Bot: v5 at commit `c27b8bd` (branch `bot-v5-air`), played from a detached worktree.
- Arms: `base` (class defaults) and ten arms that each flip one switch with `--switch NAME=on|off`:
  `LATE_NATURAL_off`, `FOURTH_GATEWAY_on`, `VOID_RAYS_off`, `GAS_BALANCE_off`, `CHRONO_BOOST_off`,
  `GATHER_FIRST_WAVE_on`, `SAVE_FOR_NATURAL_on`, `GAS_WHEN_NEEDED_off`, `STALKERS_FIRST_off`,
  `UPGRADES_off`.
- Opponent and map: Terran, RandomBuild, AcropolisLE. Two batches: VeryHard first (the level 7
  target), then Harder (the level of the regression games).
- Seeds: 3000 to 3019 in both batches, every arm on every seed. 11 arms by 20 seeds by 2 levels
  is 440 games, one at a time, with no early stop. A crash or a 15-minute timeout is a loss.
- Runner: `scripts/dev_batch.py run --wsl`, Python's random generator and hash seed pinned to the
  game seed. Games replay from their seed under this pinning
  ([seed replay check](seed_replay_2026-12-08.csv)), so two arms differ on a seed only where the
  flipped switch changed what the bot did. A switch that never acts gives rows identical to `base`.
- Rows: `v5_switch_screen_veryhard_2026-12-08.csv` and `v5_switch_screen_harder_2026-12-08.csv`
  in this folder.

## Reading rule (fixed before play)

For each flipped switch and level: wins of 20, and the paired counts against `base` on the same
seeds (only base won, only the flip won).

- A flip is a candidate when it is at least 4 wins ahead of `base` at one level and not 4 or more
  behind at the other. The default of a switch is confirmed for now when its flip is at least 4
  wins behind at one level and not 4 or more ahead at the other.
- Everything else is undecided. Twenty comparisons are made (ten switches, two levels) and none is
  corrected for that, so a candidate is a lead, not a finding.
- A candidate changes no default on this screen alone. It first plays `base` again on 40 fresh
  seeds (3100 to 3139) at the level where it led, plan fixed in advance, and is adopted only if
  the sign test on those 40 pairs gives p below 0.05.
- One switch is flipped at a time, so this screen says nothing about combinations.

## Result

### VeryHard (2026-12-08, 220 of 220 games, no crash or timeout)

[Rows](v5_switch_screen_veryhard_2026-12-08.csv). Wins of 20 on seeds 3000 to 3019, and the paired
counts against `base`:

| Arm | Wins | Only base won | Only the flip won | Wins ahead | Same result and length as base |
|---|---|---|---|---|---|
| `base` | 19 | | | | |
| `LATE_NATURAL_off` | 5 | 14 | 0 | -14 | 5 seeds |
| `CHRONO_BOOST_off` | 13 | 6 | 0 | -6 | 0 |
| `FOURTH_GATEWAY_on` | 16 | 3 | 0 | -3 | 0 |
| `STALKERS_FIRST_off` | 16 | 3 | 0 | -3 | 0 |
| `VOID_RAYS_off` | 17 | 2 | 0 | -2 | 1 |
| `GATHER_FIRST_WAVE_on` | 18 | 1 | 0 | -1 | 0 |
| `UPGRADES_off` | 18 | 1 | 0 | -1 | 0 |
| `GAS_BALANCE_off` | 19 | 0 | 0 | 0 | 6 |
| `SAVE_FOR_NATURAL_on` | 19 | 0 | 0 | 0 | 15 |
| `GAS_WHEN_NEEDED_off` | 19 | 0 | 0 | 0 | 20 |

- `base` won 19 of 20 (Wilson 95 percent interval 0.76 to 0.99); its one loss is seed 3007. Its
  wins end between 417 and 526 game seconds, so the first wave from one base decides them.
- By the reading rule, pending the Harder batch: the defaults of LATE_NATURAL (14 behind when
  flipped) and CHRONO_BOOST (6 behind) hold at this level. No flip is ahead, and with `base` at 19
  of 20 this level leaves no room to show a gain.
- `GAS_WHEN_NEEDED_off` played all 20 seeds exactly as `base`: the switch never acts in these
  games.
- Not a claim about level 7. These are 20 development seeds on one map against one race, the wins
  have had no replay audit for a single exploit, and Simple64 was the harder map for version 4.
  A registered evaluation (candidate A3) is what would measure it.

### Harder

In progress when this was written (2026-12-08). The batch resumes from its file with the same
command; the rows are not committed until all 220 are played.
