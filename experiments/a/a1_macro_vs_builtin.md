# A1: macro_vs_builtin. PRE-REGISTRATION (FROZEN 2026-12-03)

Status: DONE 2026-12-03 (results under Post-freeze record; banked as LEARNINGS #1). Drafted 2026-12-01, before StarCraft II is installed. Revised 2026-12-01 after the
pre-run adversary pass ([_a1_macro_vs_builtin_preRun_adversary.md](_a1_macro_vs_builtin_preRun_adversary.md)).
To freeze: fill every placeholder value under "Frozen values", change the title line to exactly
`# A1: macro_vs_builtin. PRE-REGISTRATION (FROZEN YYYY-MM-DD)`, and commit, before the first
evaluation game. The harness refuses to play while any placeholder remains, the title does not
match, or the registered text no longer matches the hash below. After freezing, changes are dated
amendments under "Post-freeze record" only.

Registration sha256: 80c9e336d4a5efb4c0630328b32af9309b3ff19f8a9c0827c703854a0c818542

## Frozen values

- Commit at freeze: 383bc76fd9674b5c556f6e947287256409a7a568
- StarCraft II game version: Base74741
- Simple64 map pack: Melee (shipped with Blizzard's Linux package SC2.4.9.2.zip)
- Simple64 sha256: a0ce9f46e9033a4e75b1fb1d9804ad4ad452d843839a3a088a81ec0339783fef
- AcropolisLE map pack: Ladder2019Season2 (Blizzard's Ladder2019Season2.zip, zip sha256 64678f86c42c1b83dbc94d3015dfc21a0ac7ee9dcf7089bacc7e3ba064e0ac09)
- AcropolisLE sha256: 7a2788390662e907a4359ca17dd5149fef081a45ec315443d096b637694d753f

"Commit at freeze" is HEAD at the moment "Frozen values" are filled in, that is the parent of the
commit that records them; the harness refuses unless `bots/` and the harness file are unchanged
between it and HEAD, and no other file under `bots/` or `experiments/a/` is modified or untracked
(the results file and `_evidence/` excepted).

"StarCraft II game version" is the base build folder name exactly as the harness reads it from the
installed game (`Base` followed by digits, the highest `Base<build>` folder under `Versions`). The
harness refuses `--determinism` and `--full` when this value is missing, malformed or differs from
the installed one. The installation is resolved the way python-sc2 resolves it: `SC2PATH`, then the
user's `ExecuteInfo.txt` install, then the default folder; the harness checks the installation that
python-sc2 will launch. D0's recorded ping build must equal the number in this value (`Base91115`
means 91115); `--full` refuses a D0 file recorded against another build, and `--determinism` says
so when it writes the file.

## Question

How far up the built-in AI difficulty levels does the scripted Protoss macro bot win, against a
Terran built-in AI, on two fixed maps?

This is the baseline frame for track A. It measures the scripted bot that later learned policies (B1)
must beat; there is no earlier bot to compare with, so gate 8 applies from the next experiment on.

## Hypothesis

Primary quantity: L*, the highest difficulty level L such that every level from 1 to L was played and
has a 95 per cent Wilson lower bound on the bot's win rate, pooled over both maps, above 0.5. A level
that passes above a failed level does not raise L*. L* = 0 if level 1 fails.

At 50 games per level a level passes with at least 32 wins (Wilson lower bound above 0.5 first at
32/50). If the bot's true win rate at a level is 0.70 it passes with probability about 0.86; at 0.75,
about 0.97; at 0.65, about 0.62; at 0.60, about 0.34. So H1 is well powered only if the bot wins at
least about 70 per cent at level 4; a true rate between 0.5 and 0.65 will usually read as a fail.

- H1: L* >= 4 (MediumHard). The bot beats the built-in AI up to at least level 4.
- H0: L* <= 3. The bot does not reliably beat anything above Medium.

## Bots under test

- Candidate: `ProtossMacroBot` in `bots/protoss_macro.py`, at the frozen commit. Constants:
  `ATTACK_SUPPLY = 30`, `MAX_GATEWAYS = 3`, `RALLY_DISTANCE = 12`, `HOME_RADIUS = 20`,
  `RALLY_SLACK = 5`, and two assimilators per finished nexus. Tuning history (gate 7): the first
  two were set by hand when the bot was written in the scaffold commit (1f69ed6, 2026-11-30). The
  bot was revised once before the freeze, on 2026-12-01, from a reading of the code and not from
  any game: the scaffold version built no assimilator, so it could never afford a Stalker and its
  Stalker branch was dead code, and after the first attack it sent each new unit alone. The
  revision adds assimilators (one at a time, after the first gateway is placed) and sends the army
  in waves: units gather at a rally point and leave together when the supply waiting there reaches
  `ATTACK_SUPPLY`. The three new constants were set by hand in that revision. The scaffold
  version was never tried against any opponent. The revised version played one smoke game on
  2026-12-01, twice over (development seed 1, VeryEasy Terran, Simple64, on the headless Linux
  build 4.9.2 in WSL, which is not the build A1 will be frozen against): a win at 367 game
  seconds, with two assimilators, Stalkers produced and the first wave of 15 units sent together
  ([_evidence/smoke_linux_4.9.2_2026-12-01.txt](_evidence/smoke_linux_4.9.2_2026-12-01.txt)). The
  bot was not changed after it. Bot versions written: 2. Configurations run against an opponent
  before this experiment: 1 (one seed, development range, no tuning from it). Known gaps left
  in on purpose (the baseline stays minimal): one base, no upgrades, no warpgate, no defence rule
  for units waiting at the rally point. No change is made to the bot after the freeze (the harness
  refuses to play if `bots/` differs from the freeze commit); a level flagged map-dependent, or
  one that fails, is only reported.
- Revision 2026-12-02 (amendment, before the freeze; bot version 3), from the review of pull request 5
  (threads "Reserve a Probe for the rest of the construction step" and "Retarget only units that
  actually joined a wave"), made from code reading and unit tests with fakes, without a game.
  (1) Construction: each Probe now gets at most one construction order per step (Assimilator,
  Pylon, Gateway, Cybernetics Core); a second order in the same step goes to another free Probe,
  or is deferred to a later step, so it can no longer replace the first while the Probe travels.
  (2) Waves: the bot records the tags of units released in a wave (pruned of dead tags); only
  those are sent on to the next target when idle, and a unit never released is moved to the
  rally point from wherever it is. No constant changed. Not played against any opponent; the
  smoke game above ran on version 2. Bot versions written: 3.
  Sub-note 2026-12-02 (amendment, same revision, still bot version 3, before any opponent game):
  (3) a Probe reserved for a Pylon, Gateway or Cybernetics Core is released again when
  `BotAI.build()` returns False (no valid placement, no order issued), so a later order in the
  same step (for example the Assimilator) can use it. Unit test with fakes, no game.
- Amendment 2026-12-03 (before the freeze): platform. Owen chose the headless Linux build 4.9.2 in
  WSL (`Versions/Base74741`) for A1, in place of a Windows install. The earlier remark that 4.9.2
  "is not the build A1 will be frozen against" is superseded. The game version is still filled in
  at the freeze from the installed build folder. AcropolisLE comes from Blizzard's Ladder 2019
  Season 2 pack (the 4.9.2 season), file sha256
  `7a2788390662e907a4359ca17dd5149fef081a45ec315443d096b637694d753f`. Bot version 3 then played
  one smoke game (development seed 1, VeryEasy Terran, AcropolisLE): a win, about 9 seconds of
  wall-clock from game start to result
  ([_evidence/smoke_linux_4.9.2_acropolis_2026-12-03.txt](_evidence/smoke_linux_4.9.2_acropolis_2026-12-03.txt)).
  No change to the bot after it. Smoke games so far: 3, all on development seed 1 against
  VeryEasy Terran, all wins. Version 2 played twice on Simple64 on 2026-12-01 (once through
  `scripts/run_local.py`, once with the logging subclass); version 3 played once on AcropolisLE.
  Configurations run against an opponent before this experiment: 2 (version 2 and version 3), no
  tuning from either.
- Amendment 2026-12-03 (before the freeze; bot version 4). Exploratory level check, development
  seeds 2 to 8, AcropolisLE, Terran RandomBuild, bot version 3, one game per level: wins against
  VeryEasy, Easy, Medium, MediumHard and Hard; a loss against Harder (15:00); against VeryHard the
  bot crashed (`AssertionError: Units object is empty`) after its Nexus was destroyed, because
  Pylon placement read `townhalls.first`. Rerun on seed 8, same crash. Version 4 anchors Pylon
  placement on the start location when no Nexus is left, and nothing else changes; a unit test
  with fakes covers it and fails on version 3. Version 4 then played seed 8 again: a loss at
  10:32, no crash. These games were not used to tune anything; the fix only turns a crash into
  play on. Bot versions written: 4. Configurations run against an opponent before this
  experiment: 3 (versions 2, 3 and 4). Games so far: 12 (version 2: 2, version 3: 9, version 4:
  1), all on development seeds.
- Baseline: none (this experiment establishes it). Control bots: see Controls.

## Opponent pool

Built-in AI via python-sc2 `Computer(Race.Terran, Difficulty.<level>, AIBuild.RandomBuild)`, levels
1 to 7 by python-sc2 value: VeryEasy (1), Easy (2), Medium (3), MediumHard (4), Hard (5), Harder (6),
VeryHard (7). Level 7 is the strongest non-cheating level; levels 8 to 10 (CheatVision, CheatMoney,
CheatInsane) are out of this experiment.

Naming note: names differ between python-sc2 and the literature summarised in
[docs/prior-art.md](../../docs/prior-art.md#b1-summary-interface-and-first-learned-policy-2026-12-01)
(Sun et al. 2018, Table 2). By level: 4 is MediumHard in python-sc2 and Hard in Sun; 5 is Hard and
Harder; 6 is Harder and VeryHard; 7 is VeryHard and Elite. Comparisons use the numeric level, never
the name.

Games per level: 50 (25 per map). No opponent is added or removed after the first game.

## Map pool

- Simple64. Chosen for comparability with Pang et al. 2018 and Liu et al. 2022 (Protoss vs Terran on
  Simple64).
- AcropolisLE. A ladder map, to catch results that depend on the tiny Simple64 layout.

Map pack and SHA-256 of each `.SC2Map` file are in "Frozen values". The harness plays the exact file
it hashed; if a map is missing, its hash differs, or two files share its name, it abstains with a
message and plays nothing (gate 10). Starting positions are set by the game; the harness records
them per game.

## Game count and seeds

- Total games: at most 350 (7 levels x 2 maps x 25), plus 8 control games.
- Evaluation seeds: 1000 to 1349, assigned in order of (level, map, game index). Control seeds: 1350
  to 1357. Development seeds: 0 to 999 (the determinism check D0 uses 999). The ranges never overlap.
- The game seed is passed to python-sc2 and also seeds Python's `random` (and NumPy's global RNG),
  since the bot draws random units.
- python-sc2 (`burnysc2`) 7.3.0, as pinned in `uv.lock`. Game version (the base build folder name)
  in "Frozen values", and recorded per game.
- Game time limit: 30 minutes of game time, after which the game is a tie (the SC2LE convention,
  Vinyals et al. 2017). Pang et al. 2018 used 15 minutes, so a slow win here could be a tie there;
  game lengths are reported so that a 15-minute reading can be given as secondary. Not realtime.
  Games run one at a time. There is no wall-clock limit per game (see "Primary metric").

## Primary metric

Win rate = wins / games per level, pooled over maps, with a 95 per cent Wilson interval
(`bots.helpers.wilson_interval`). A tie, or an Undecided result, counts as a loss for the win rate;
both are counted and reported. A crash counts as a loss and is reported separately. A crash is a
game that python-sc2 ends with an error (a game crash, a connection loss, or its own timeout error
raised from `run_game`); a bot exception during game start, which python-sc2 reports as a defeat,
is also recorded as a crash. The 30 minute game-time limit ends a game as a tie, not a crash. There
is no wall-clock watchdog: a game that hangs without returning is a harness failure, handled by
the restart rule under "Stopping rule". Higher is better.

Secondary (descriptive, not tested): win rate per level per map; per level, the median game length
(game seconds, over games that did not crash) and the number of wins within 15 minutes of game
time, both computed from the `game_length_s` column and printed in the end-of-batch report beside
the per-map table; and the win-condition mix from the replay audit.

The per-map split is reported beside every pooled level: wins and games per map with a Wilson
interval each, to three decimals. A level whose two per-map intervals do not overlap is flagged
"map-dependent", and L* is then reported with that flag on every level it rests on. The flag is
descriptive: it changes no pass or fail and no kill criterion. A flagged level is only reported;
no change is made to the bot after the freeze. (A level passes pooled at 32 of 50, which can
be 25 of 25 on one map and 7 of 25 on the other.)

## Stopping rule

Fixed N per level. Order: D0, then C1 and C1b, then the levels in ascending order, all 50 games of a
level before the next.

Registered early stop across levels: if a level ends with the Wilson upper bound below 0.2 (at most
4 wins of 50), the higher levels are not played and are recorded as not played. This assumes win
rate does not rise with difficulty; the report states the assumption. Early stop cannot change L*:
a level with at most 4 wins already fails the 32-win bar, so L* is fixed below it. No other look at
results changes what is played.

A harness failure (not a result) may stop the batch; a restart replays the affected stage in full with
the same seeds. The harness refuses to overwrite an existing results file, so a restart is an
explicit, logged step: `--full --restart --reason "<text>"` keeps the completed stages, replays the
affected stage (a control set or a level) in full with the same seeds, archives the partial file in
`_evidence/`, and logs each restart. `--restart` is for a harness failure only, never for a result.
Every restart must give a reason (one line, at least 10 characters) and records, in the restart
log, the wins, losses, ties, undecided and crashes of every discarded row; the report lists every
restart with its reason and discarded outcomes, names every partial file and gives the restart
count. At most 3 restarts are allowed per batch; after that the batch stops and needs a dated
amendment under "Post-freeze record". A results file with no bytes in it (a run that stopped
before its header) holds no games and is treated as a batch that has not started. A restart is
refused when a kept control stage is void, a kept level already triggers the early stop, every
stage is complete, a row does not match the plan (every complete row is checked against the plan
first, including rows a ping failure would cut), a row of the partial file other than the last is
invalid, or the kept rows disagree with the current run on game version, python-sc2 version or
code. A row is invalid when a column is missing, its result is not one of win, loss, tie,
undecided or crash, or its crash column disagrees with its result. A final row is torn, and is
dropped as a game that did not finish, when the partial file does not end with a line terminator
(rows are written whole, so without the terminator the row is not known to be complete, even if
every column is filled) or when that row is invalid; its stage is replayed in full, and the restart
log records `torn_rows=1`. Before the split, the first row that fails the ping rule against D0's
ping build (see control D0) and every row after it are discarded, so a stage whose last game caused
the abort is replayed from its first seed; they stay in the archive, count in the discarded
outcomes, and the restart log records `ping_failed_rows=<count>`.

The restart log belongs to one batch. A fresh start (a `--full` that begins a new results file)
moves an earlier batch's restart log to `_evidence/a1_restart_log_prev_<n>.txt` and a leftover
pending restart record to `_evidence/a1_restart_pending_prev_<n>.json`, so the three-restart cap and
the report count the new batch only; the partial-file archives are kept and their numbering
continues.

## Controls

- D0, determinism: before the batch, development seed 999 is played twice (macro bot vs VeryEasy on
  Simple64). Result, game length, the bot's start position and the enemy's start position are
  compared and written to `_evidence/a1_determinism.txt`, together with the ping build both games
  report; that ping build must equal the frozen game version's build number, or `--full` refuses the
  file. If the two games differ, seeds are reported as labels for each game, not as a guarantee that a
  game can be replayed, and the report says so. The ping build of every `--full` game must equal
  the one D0 recorded; the first game that differs aborts the batch as a harness failure (its row
  stays in the results file), and the batch continues only through the restart rule.
- C1, negative control: a bot that does nothing, 5 games against VeryEasy on Simple64 (seeds 1350 to
  1354). Every game must end in a Defeat. Any win, tie, Undecided or crash means result recording is
  broken; the batch is void.
- C1b, positive control: the macro bot against the do-nothing bot, 3 games on Simple64 (seeds 1355
  to 1357). The macro bot must win all 3; otherwise result recording is broken and the batch is void.
- C2, result recording: the harness's offline `--quick` mode checks the result parser, the interval
  code, the seed plan, the control rules and the replay sampler on synthetic results, with no game.
- C3, replay audit: up to 10 wins drawn at random (seed 4242) from all evaluation wins across all
  levels; fewer if fewer exist, and the audited n is reported. For each, record how the game ended
  (all enemy structures destroyed, opponent left, time limit) and whether the win depends on one
  exploit (a pathing bug, a stuck unit, a map quirk). Report the mix by level. The audit table is
  written by hand after the batch to the tracked file `experiments/a/_evidence/a1_c3_audit.md`,
  one row per audited win: seed, level, map, how the game ended, exploit yes or no, and one line
  of what was seen. Rubric: a win "rests on a single exploit" when the replay shows it came from
  one opponent malfunction and not from army strength: units stuck or idle while being killed, a
  pathing failure, or the opponent not rebuilding after an early loss it could afford to replace.

## Multiple-testing accounting

Configurations tried: 1 bot x 1 build x 7 levels x 2 maps. One primary quantity (L*); per-level and
per-map intervals are descriptive and carry no claim of significance.

## Kill criteria (any one ends the experiment)

- K1. Crash rate above 5 per cent of games (a crash is as defined under "Primary metric": a game
  python-sc2 ends with an error; the game-time limit is a tie and does not count): result not
  interpretable.
- K2. C1 records anything but Defeat, or C1b anything but three wins: recording broken, batch void.
- K3. The replay audit finds that more than half of the audited wins rest on a single exploit: L* is
  not reported as strength.

L* itself has no kill criterion: H0 standing is a result, not a failure.

## Null result plan

If H0 stands (L* <= 3), bank in LEARNINGS: the per-level win rates with intervals, the level where the
bot stops winning, and the replay-audit mix, as the baseline B1 has to beat. At 50 games per level the
Wilson half-width near a 0.5 win rate is about 0.13, so differences smaller than that between levels
are not resolved. A larger follow-up is justified only to place L* more precisely, not to rescue H1.

## Modes

- `--quick`: offline checks with no game (C2).
- `--determinism`: D0 only.
- `--full`: D0 must already be recorded; plays C1, C1b and the registered levels once, and writes
  `a1_macro_vs_builtin_results.csv`, one row per game: kind (eval, C1 or C1b), seed, map, level,
  opponent, start positions, result, game length, crash flag, StarCraft II game version, python-sc2
  version and bot commit (gate 5).
- `--full --restart --reason "<text>"`: continues a partial batch as described under "Stopping
  rule"; it runs every `--full` gate first. `--reason` is required with `--restart` and is an
  error without it.

Both game modes refuse to run unless StarCraft II and both maps are present with the frozen hashes,
the installed game version equals the frozen one, no placeholder remains, and the freeze-commit
check passes; `--full` also requires the FROZEN title, a matching registration hash and the D0
evidence file (which must record the ping build). The ping build of every `--full` game must equal
D0's (see control D0).

## Post-freeze record

Everything above this heading, from the first section heading, is covered by the registration
hash and is not edited after the freeze. Below it: the freeze checklist, then dated amendments,
status and results.

### Freeze sequence

Done:
- Harness written: [a1_macro_vs_builtin.py](a1_macro_vs_builtin.py), revised for the adversary fixes.
- Pre-run adversary pass: 2026-12-01, PASS_WITH_FIXES; fixes applied in this revision and the harness.

To do, in this order:
1. [x] Install StarCraft II and the two map packs ([SETUP.md](../../SETUP.md)). Done 2026-12-03:
   the Linux build 4.9.2 in WSL (`Versions/Base74741`), Simple64 from the Melee pack and AcropolisLE
   from the Ladder 2019 Season 2 pack; a smoke game passed on each map.
2. [x] A short adversary re-check of the fixes (done 2026-12-01,
   [report](_a1_macro_vs_builtin_preRun_recheck_adversary.md)).
   - [x] 2a. A short adversary pass on the four fixes that re-check asked for. Waived by Owen on
     2026-12-03 under the new freeze rule in [CLAUDE.md](../../CLAUDE.md) (a pre-freeze pass only
     for evaluations over about 8 hours of compute; A1 takes 2 to 4). The adversary pass after the
     run (gate 11) still gates LEARNINGS.
3. [x] (2026-12-03) The freeze, one commit: fill "Frozen values" ("Commit at freeze" is HEAD at this point, bots and
   harness final; the game version `Base<digits>`, the installed base build folder name; map packs
   and hashes), run `uv run python experiments/a/a1_macro_vs_builtin.py --registration-hash`, paste
   the printed hash on the `Registration sha256:` header line, set the title to
   `(FROZEN YYYY-MM-DD)`, and register the A1 frame in [TODO.md](../../TODO.md) (question, numbered
   exits, tripwire, expiry; see [OPERATIONS.md](../../OPERATIONS.md)). All of it in that one commit.
4. [x] (2026-12-03, `083ff1a`) Run D0 (`--determinism`) and commit `_evidence/a1_determinism.txt`. `--full` reads it back and
   refuses unless both D0 games finished and the file was recorded at a commit whose `bots/` and
   harness file equal the freeze commit's. A D0 that finished but differs does not refuse: it is
   reported as in control D0.
5. [x] (2026-12-03, `27a08c1`) Run `--full`, which also refuses if the registered text (from the first section heading down to
   "Post-freeze record") no longer matches the recorded hash. Tick these steps off here; this
   checklist is outside the hash.

### Results (2026-12-03)

The batch ran in the WSL clone at `083ff1a` (bots and harness equal to the freeze commit
`383bc76`) from about 13:18 to 15:46 MST: 350 evaluation games and 8 control games, no restarts
(the clone's `_evidence/` holds no restart log). L* = 4, level 4 flagged map-dependent. Pooled and
per-map wins with Wilson intervals are in [_evidence/a1_full_summary.txt](_evidence/a1_full_summary.txt).
Outright defeats at levels 1 through 7 were 0, 3, 5, 15, 22, 44, and 45, respectively.
Crashes 0, undecided 0, ties 2 (seeds 1142 and 1240, both AcropolisLE, at 1201.4 and 1195.4 game
seconds, below the 30-minute limit; cause not established). K1 and K2 clear. The Terran-view
[C3 follow-up](_evidence/a1_c3_audit.md#follow-up-on-the-registered-exploit-rubric-2026-12-03)
found zero wins attributed to a single exploit and one unresolved rebuilding case. K3 did not
trigger even if that case is counted. Post-run adversary pass:
[PASS_WITH_FIXES](_a1_macro_vs_builtin_postRun_adversary.md), grade UNMOVED; its blocking fixes are
applied. Banked as LEARNINGS #1.

The canonical [results CSV](a1_macro_vs_builtin_results.csv) is the 56,467-byte LF-normalized Git
blob at `27a08c1`, with SHA-256 `a681721d6854fd34599118ef4eff816b3d9af4e8f6178810a37b6eb34923be6a`.
