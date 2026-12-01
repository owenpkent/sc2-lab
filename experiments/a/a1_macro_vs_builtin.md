# A1: macro_vs_builtin. PRE-REGISTRATION (DRAFT, NOT FROZEN)

Status: PLANNED. Drafted 2026-12-01, before StarCraft II is installed. Not frozen: the fields marked
TBD-AT-FREEZE (game version, map file hashes, bot commit) are filled in, and the file is committed
with "FROZEN" in the title, before the first evaluation game. After that, changes are dated
amendments only.

Frozen on: TBD-AT-FREEZE   Commit at freeze: TBD-AT-FREEZE

## Question

How far up the built-in AI difficulty levels does the scripted Protoss macro bot win, against a
Terran built-in AI, on two fixed maps?

This is the baseline frame for track A. It measures the scripted bot that later learned policies (B1)
must beat; there is no earlier bot to compare with, so gate 8 applies from the next experiment on.

## Hypothesis

Primary quantity: L*, the highest difficulty level L such that every level from 1 to L was played and
has a 95 per cent Wilson lower bound on the bot's win rate, pooled over both maps, above 0.5. A level
that passes above a failed level does not raise L*. L* = 0 if level 1 fails.

- H1: L* >= 4 (MediumHard). The bot beats the built-in AI up to at least level 4.
- H0: L* <= 3. The bot does not reliably beat anything above Medium.

## Bots under test

- Candidate: `ProtossMacroBot` in `bots/protoss_macro.py`, commit TBD-AT-FREEZE. Constants as
  committed: `ATTACK_SUPPLY = 30`, `MAX_GATEWAYS = 3`. No tuning after the first evaluation game.
- Baseline: none (this experiment establishes it). Control bot: a do-nothing bot (see Controls).

## Opponent pool

Built-in AI via python-sc2 `Computer(Race.Terran, Difficulty.<level>, AIBuild.RandomBuild)`, levels
1 to 7 by python-sc2 value: VeryEasy (1), Easy (2), Medium (3), MediumHard (4), Hard (5), Harder (6),
VeryHard (7). Level 7 is the strongest non-cheating level; levels 8 to 10 (CheatVision, CheatMoney,
CheatInsane) are out of this experiment.

Naming note: python-sc2 calls level 7 VeryHard; the literature summarised in
[docs/prior-art.md](../../docs/prior-art.md#b1-summary-interface-and-first-learned-policy-2026-12-01)
calls level 7 Elite and level 6 VeryHard. Comparisons use the numeric level, never the name.

Games per level: 50 (25 per map). No opponent is added or removed after the first game.

## Map pool

- Simple64, from a Blizzard map pack (which pack: TBD-AT-FREEZE, confirmed at install), file hash
  TBD-AT-FREEZE. Chosen for comparability with Pang et
  al. 2018 and Liu et al. 2022 (Protoss vs Terran on Simple64).
- AcropolisLE, from a Blizzard ladder map pack (which pack: TBD-AT-FREEZE), file hash
  TBD-AT-FREEZE. A ladder map, to catch results that depend on the tiny Simple64 layout.

Starting positions are set by the game from the seed; the harness records them per game. The frozen
hash is the SHA-256 of each `.SC2Map` file. If either map file is missing, or its hash differs from the
frozen one, the harness abstains with a message and plays nothing (gate 10).

## Game count and seeds

- Total games: at most 350 (7 levels x 2 maps x 25), plus the control games below.
- Evaluation seeds: 1000 to 1349, assigned in order of (level, map, game index). Development seeds:
  0 to 999. The two ranges never overlap.
- StarCraft II game version: TBD-AT-FREEZE. python-sc2 (`burnysc2`) 7.3.0, as pinned in `uv.lock`.
- Game time limit: 30 minutes of game time, after which the game is a tie (the SC2LE convention,
  Vinyals et al. 2017). Not realtime. Games run one at a time.

## Primary metric

Win rate = wins / games per level, pooled over maps, with a 95 per cent Wilson interval
(`bots.helpers.wilson_interval`). A tie, or an Undecided result, counts as a loss for the win rate;
both are counted and reported. A crash, timeout or disconnect counts as a loss and is reported
separately. Higher is better.

Secondary (descriptive, not tested): win rate per level per map, median game length, and the
win-condition mix from the replay audit.

## Stopping rule

Fixed N per level. Control C1 is played first. Levels are then played in ascending order, all 50
games of a level before the next.
Registered early stop across levels: if a level ends with the Wilson upper bound below 0.2, the higher
levels are not played and are recorded as not played. This assumes win rate does not rise with
difficulty; the report states the assumption. No other look at results changes what is played.
A harness failure (not a result) may stop the batch; a restart replays the affected level in full with
the same seeds. The harness refuses to overwrite an existing results file, so a restart is a manual,
logged step: the partial file is moved to `_evidence/` and named in the report.

## Controls

- C1, do-nothing bot: a bot whose `on_step` does nothing, 5 games against VeryEasy on Simple64 (seeds
  1350 to 1354). Expected 0 wins. Any win means the result recording is broken; the batch is void.
- C2, result recording: the harness's offline `--quick` mode checks the result parser, the interval
  code and the seed assignment on synthetic results, with no game.
- C3, replay audit: 10 wins drawn at random (seeded) from the highest level with any wins. For each,
  record how the game ended (all enemy structures destroyed, opponent left, time limit) and whether
  the win depends on one exploit (a pathing bug, a stuck unit, a map quirk). Report the mix.

## Multiple-testing accounting

Configurations tried: 1 bot x 1 build x 7 levels x 2 maps. One primary quantity (L*); per-level and
per-map intervals are descriptive and carry no claim of significance.

## Kill criteria (any one ends the experiment)

- K1. Crash, timeout or disconnect rate above 5 per cent of games: result not interpretable.
- K2. C1 records any win for the do-nothing bot: recording broken, batch void.
- K3. The replay audit finds that more than half of the audited wins rest on a single exploit: L* is
  not reported as strength.

L* itself has no kill criterion: H0 standing is a result, not a failure.

## Null result plan

If H0 stands (L* <= 3), bank in LEARNINGS: the per-level win rates with intervals, the level where the
bot stops winning, and the replay-audit mix, as the baseline B1 has to beat. At 50 games per level the
Wilson half-width near a 0.5 win rate is about 0.14, so differences smaller than that between levels
are not resolved. A larger follow-up is justified only to place L* more precisely, not to rescue H1.

## Modes

`--quick` runs offline checks with no game (C2). `--full` plays the registered batch once and writes
`a1_macro_vs_builtin_results.csv`, one row per game: kind (eval or C1), seed, map, level, opponent,
start positions, result, game length, crash flag, StarCraft II base build, python-sc2 version and bot
commit (gate 5). `--full` refuses to run unless the title says FROZEN, StarCraft II and both maps are
present with the frozen hashes, and the repo has no modified tracked files, so the recorded commit is
the code that ran.

## Before freezing

- Install StarCraft II and the two map packs ([SETUP.md](../../SETUP.md)); record game version and map
  hashes here.
- Harness written: [a1_macro_vs_builtin.py](a1_macro_vs_builtin.py), `--quick` passing, `--full`
  refusing while not frozen (2026-12-01).
- Run a pre-run adversary pass (`_a1_macro_vs_builtin_preRun_adversary.md`).
- Fill every TBD-AT-FREEZE field, change the title to FROZEN, and commit before the first game.
