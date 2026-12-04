# Adversary report: a1_macro_vs_builtin (post-run, gate 11)

## Role

Falsify only. Try to break the claim in the dossier; do not rescue it. Claim under test: L* = 4
(H1), level 4 flagged map-dependent, K1 clear, K2 clear, K3 clear, no restarts.

## Sources verified first-hand

All opened on 2026-12-03, on branch `a1-freeze` at 9f45e73, working tree clean. No game, no WSL,
no GPU; CPU only.

- [a1_macro_vs_builtin.md](a1_macro_vs_builtin.md): the frozen registration, read in full (pass rule
  lines 46-53, primary metric and map-dependent rule lines 164-183, stopping rule lines 185-219,
  controls lines 227-252, kill criteria lines 259-266, post-freeze record lines 295-329).
- [a1_macro_vs_builtin.py](a1_macro_vs_builtin.py): constants lines 50-71, `eval_plan`,
  `c1_void`, `c1b_void`, `sample_c3_wins` lines 108-148, `level_interval`, `l_star`,
  `early_stop` lines 173-192, `kill_k1` line 209, `registered_span` and `registration_hash`
  lines 297-311, `play_one` and `on_end` lines 1230-1310, `per_map_table` and `format_per_map`
  lines 713-752, end-of-batch print lines 1516-1530.
- `bots/helpers.py` lines 36-46 (`wilson_interval`, z = 1.96), read only to confirm the formula
  I did not reuse.
- [a1_macro_vs_builtin_results.csv](a1_macro_vs_builtin_results.csv) contains 358 data rows and
  ends with a line terminator. The WSL output used CRLF (56,826 bytes, SHA-256
  `bff94606ec58f6130a5dfb8a0838465dbb0dbfb7f416c71c136a8aabc08faa78`). Git normalized the line
  endings to LF. The canonical blob at `27a08c1` is 56,467 bytes with SHA-256
  `a681721d6854fd34599118ef4eff816b3d9af4e8f6178810a37b6eb34923be6a`.
- [_evidence/a1_full_summary.txt](_evidence/a1_full_summary.txt),
  [_evidence/a1_determinism.txt](_evidence/a1_determinism.txt),
  [_evidence/a1_c3_audit.md](_evidence/a1_c3_audit.md).
- Git: `git log`, `git show --stat` of b3e482f, 083ff1a, 27a08c1, 9f45e73; `git show b3e482f --
  experiments/a/a1_macro_vs_builtin.md`; `git diff --stat 383bc76 083ff1a -- bots
  experiments/a/a1_macro_vs_builtin.py` (empty); the same against HEAD (empty); `git diff --stat
  383bc76 083ff1a -- uv.lock pyproject.toml` (empty); `git rev-parse b3e482f^` (= 383bc76...);
  `git log --all -- scripts/replay_view`.
- `uv.lock` line 74-75 (burnysc2 7.3.0). Installed `.venv/Lib/site-packages/sc2/main.py` lines 103
  and 194-196 (game_time_limit check: `game_loop / 22.4 > game_time_limit` returns Tie), and the
  `Difficulty` enum in `s2clientprotocol/sc2api_pb2.py` (VeryEasy 1, Easy 2, Medium 3, MediumHard 4,
  Hard 5, Harder 6, VeryHard 7, CheatVision 8, CheatMoney 9, CheatInsane 10).
- Research cache, primary text via `pipeline/research/run.py show` (see A8), and
  [docs/research/sc2-full-game-builtin.md](../../docs/research/sc2-full-game-builtin.md) lines 72,
  75, 78.
- My own script (scratchpad, untracked, not cited as evidence; every number it produced is written
  out below): parses the CSV with `csv.DictReader`, computes Wilson bounds as the roots of
  (n + z^2) p^2 - (2k + z^2) p + k^2/n = 0 with z = `NormalDist().inv_cdf(0.975)` (not the
  harness's closed form, not z = 1.96), plus Clopper-Pearson, exact binomial and Fisher tests. The
  registration hash was recomputed a second way with `git show <commit>:file | tr -d '\r' | awk |
  sha256` on the committed blobs at b3e482f, 083ff1a and HEAD.

## Overall verdict

PASS_WITH_FIXES

Independent recomputations: 60 of 60 matched the dossier, 0 mismatches (21 pooled and per-map
win counts with Wilson intervals to three decimals, L*, 7 map-dependent flags, 7 medians, 7
wins-within-15-min counts, K1, C1, C1b, the early-stop decision, the C3 sample in exact order, the
registration hash, the total of 214 evaluation wins, and the seed, level, map and length of the 10
audited rows).

No number in the summary is wrong. The fixes are about what is reported (ties), what is recorded
(post-freeze record, audit tooling, restart evidence) and how the result is worded for banking.

## Checks

- A1 Reproduction: matched. From the CSV, by my own code path:

  | Level | Pooled | Wilson 95% | Simple64 | Wilson 95% | AcropolisLE | Wilson 95% | Flag |
  |---|---|---|---|---|---|---|---|
  | 1 | 50/50 | [0.929, 1.000] | 25/25 | [0.867, 1.000] | 25/25 | [0.867, 1.000] | |
  | 2 | 47/50 | [0.838, 0.979] | 25/25 | [0.867, 1.000] | 22/25 | [0.700, 0.958] | |
  | 3 | 44/50 | [0.762, 0.944] | 24/25 | [0.805, 0.993] | 20/25 | [0.609, 0.911] | |
  | 4 | 35/50 | [0.562, 0.809] | 12/25 | [0.300, 0.665] | 23/25 | [0.750, 0.978] | map-dependent |
  | 5 | 27/50 | [0.404, 0.670] | 13/25 | [0.335, 0.700] | 14/25 | [0.371, 0.733] | |
  | 6 | 6/50 | [0.056, 0.238] | 4/25 | [0.064, 0.347] | 2/25 | [0.022, 0.250] | |
  | 7 | 5/50 | [0.043, 0.214] | 4/25 | [0.064, 0.347] | 1/25 | [0.007, 0.195] | |

  Pass rule (registration lines 46-50): lower bound above 0.5 at levels 1 to 4, not at 5, so
  L* = 4. Map-dependent rule (lines 178-183): only level 4 has non-overlapping per-map intervals
  (0.665 < 0.750). Medians (377.6, 401.7, 577.5, 722.0, 683.5, 750.4, 620.9 s) and wins within
  15 min (50, 47, 39, 30, 25, 6, 5) match the summary; `<=` and `<` 900 s give the same counts.
  Clopper-Pearson cross-check at level 4: [0.554, 0.821], also above 0.5. Exact one-sided binomial
  P(X >= 35 | p = 0.5, n = 50) = 0.0033.
- A2 Opponent and map pool: matched. Every evaluation row's opponent is
  `Terran/<level name>/RandomBuild` with the name matching the level by python-sc2 value
  (checked against the installed enum); 25 games per (level, map) cell; both maps only; C1 rows
  vs `Terran/VeryEasy/RandomBuild` on Simple64, C1b rows vs `Bot/DoNothing` on Simple64.
- A3 Stopping rule and game count: matched. 350 evaluation rows plus 5 C1 plus 3 C1b; the row
  sequence equals exactly C1 (1350-1354), C1b (1355-1357), then the registered plan seeds
  1000-1349 in (level, map, game index) order; no duplicate or missing seed. The registered early
  stop did not trigger: level 6 upper bound 0.238 and level 7 upper bound 0.214 are both above 0.2
  (level 7 is last anyway), so all levels were played as required. "Restarts: 0" is the harness's
  own reading of a restart log that lives in the WSL clone; no restart log, partial-file archive or
  crash log was copied into the tracked `_evidence/`, so the zero cannot be confirmed from tracked
  files (fix 5). Commit timing (D0 13:17, results 15:46, 2.5 h for 358 games) is consistent with a
  single batch; a discarded earlier batch in another clone cannot be excluded from the repo alone.
- A4 Seed separation and freeze integrity: matched.
  - Seeds: evaluation 1000-1349, controls 1350-1357, D0 999, pre-freeze practice on development
    seeds 1-8 (registration lines 70-119); disjoint. Scripted bot, no training set.
  - Registration hash: `--registration-hash` prints
    `80c9e336d4a5efb4c0630328b32af9309b3ff19f8a9c0827c703854a0c818542`; my awk path on the committed
    blobs at b3e482f, 083ff1a and HEAD gives the same; it equals the header line 11. No change to
    the registration file since b3e482f.
  - The freeze commit b3e482f has parent 383bc76 (the "Commit at freeze", line 15) and changes only
    TODO.md, the registration (title, hash, frozen values, checklist tick) and
    `tests/test_a1_harness.py`. `git diff 383bc76 083ff1a -- bots experiments/a/a1_macro_vs_builtin.py`
    and the same to HEAD are empty; `uv.lock` and `pyproject.toml` are unchanged too.
  - Per row: `sc2_base_build` Base74741 (358/358), `sc2_ping_build` 74741 (358/358), burnysc2 7.3.0
    (358/358, equals uv.lock), `bot_commit` 083ff1a (358/358). D0 records ping build 74741, bot
    commit b3e482f, both runs identical (win, 463.6 s, same start positions); b3e482f and 083ff1a
    have the same `bots/` and harness as 383bc76.
- A5 Crash, draw and timeout accounting: counts correct, reporting incomplete.
  - Crashes 0 of 358 (crash column all 0 and consistent with result); K1 clear. Undecided 0.
  - Ties 2, both counted as losses as registered: seed 1142 (level 3, AcropolisLE, 1201.4 s) and
    seed 1240 (level 5, AcropolisLE, 1195.4 s). Neither summary line reports them, and the
    registration (lines 165-166) says ties are "counted and reported" (fix 2).
  - Both ties ended near 20 minutes of game time, well below the 1800 s limit (longest game in the
    file: 1761.1 s; python-sc2 declares the limit tie only when `game_loop / 22.4 > 1800`). So
    these ties did not come from the registered time-limit mechanism (registration lines 157-159,
    169-170); their cause is not established. They do not move any number (a tie is a loss either
    way), but they are an unexplained game outcome and must be named as such.
  - K2: C1 5 of 5 loss (Defeat), C1b 3 of 3 win; not void.
- A6 Baseline and exploit audit (C3, K3): sample correct, method thin, level 4 nearly unaudited.
  - The sample is the registered one: `random.Random(4242).sample(sorted(wins), 10)` over the 214
    evaluation wins gives [1109, 1033, 1007, 1179, 1102, 1100, 1084, 1070, 1047, 1135], the summary
    order. The audit rows' level, map and length agree with the CSV (lengths rounded).
  - The initial screen recorded 0 of 10 for K3. The Terran-view follow-up below revisits these labels.
  - Method versus rubric (registration lines 250-252): the rubric names three malfunctions (enemy
    units stuck or idle while being killed, pathing failure, opponent not rebuilding an affordable
    early loss). The audit says itself (lines 15-18) that stuck or idle units were not looked for
    frame by frame, eight of ten games were judged from extracted counts only, and enemy counts are
    only what the bot could see. "Not rebuilding" and "pathing failure" are not addressed at all.
    What the audit does show: each audited win ended with the bot holding 20 to 33 army units and
    the enemy's structures gone, which is consistent with army strength. What it cannot show: that
    the opponent did not malfunction. The "no" in the exploit column is "no sign in this capture",
    which the audit's own closing sentence says correctly.
  - "How the game ended" is inferred (visible structures to zero, melee rule), not observed; the
    two sub-limit ties show that game end is not always the mechanism the registration expected,
    though no audited game was a tie.
  - Tooling: `scripts/replay_view/extract.py` and `render.py` are not on this branch (only an
    untracked `__pycache__/render.cpython-312.pyc` exists here); they came from PR 11 (head
    8d67402, merged to main as 0afc3fa), whose last fix concerned proto2 reading an unset result as
    Victory. The audit does not name the commit it ran, and the extracted unit lists behind every
    number in its table are not tracked, so the table cannot be reproduced from the repo (fix 4).
  - Level 4: one audited win (1179, AcropolisLE) of 35. Level 4 is the level L* rests on, and its
    map split (AcropolisLE 23/25 vs Simple64 12/25, Fisher exact two-sided p = 0.0015, post hoc
    and descriptive only) is the signature a map-specific AI weakness would leave, which the
    rubric lists as an exploit. The audit cannot judge that for level 4. It says so itself
    (last sentence). The sample covers one of the level 4 wins and leaves other map-specific
    AI behaviour beyond its scope.
  - Gate 8 does not apply (this is the first baseline, registration line 42). The strongest
    registered opponent, level 7, beats the bot 45 of 50 times.
- A7 Multiple testing: matched. One primary quantity; L* is an intersection-union chain (every level
  must pass), which does not inflate the error rate. Configurations before the freeze are counted
  honestly in the registration (bot versions 2 to 4, 12 practice games on development seeds, no
  tuning, version 4 a crash fix only). No evaluation configuration other than the registered one
  appears in the git history.
- A8 Citation spot-check: 3 cited claims plus 1 software fact read in primary text; 0
  confabulation catches. No WebFetch tool was available in this session, so these are reads of the
  pipeline's cached full text (fetched 2026-12-01, sha256 shown by `show`), not fresh network
  fetches.
  1. Pang et al. 2018 (`arxiv:1809.09095`, cached sha256 54d40700...): paragraph [21], "The map we
     used is the 64x64 map simple64 on SC2LE. We set the maximum length of each game to 15
     minutes." Supports registration lines 139-140 and 158-159.
  2. Vinyals et al. 2017 (`arxiv:1708.04782`, cached sha256 692c01fe...): paragraph [23], "Maximum
     game length was set to 30 minutes, after which a tie was declared". Supports line 157-158.
  3. Sun et al. 2018 (`arxiv:1809.07193`, cached sha256 373e4990...): paragraph [37], Table 2
     level descriptions "Very Easy Easy Medium Hard Harder Very Hard Elite Cheat Vision Cheat
     Resources Cheat Insane" for L-1 to L-10. Supports the naming note, lines 129-133 (level 4 is
     Hard in Sun, MediumHard in python-sc2).
  4. python-sc2 level names: the installed protocol enum gives MediumHard = 4 and VeryHard = 7, as
     the registration and the CSV opponent column use.

## Interpretation risks for banking (item 5 of the brief)

- Margin: level 4 has 35 wins against a 32-win bar. Three wins of slack; four of the 35 wins turned
  into losses (31/50, lower bound 0.4815) would fail level 4 and give L* = 3.
- Replication: if the true per-map rates were the observed 0.48 and 0.92, a fresh 25 + 25 batch
  would pass level 4 with probability about 0.89; at a pooled 0.70 (unstratified), 0.86. Roughly a
  one-in-eight to one-in-nine chance that an identical rerun reads H0.
- Map dependence: the pooled pass is carried by AcropolisLE. On Simple64 alone, level 4 is 12/25
  [0.300, 0.665], an interval that contains 0.5; a reader must not conclude that the bot beats
  level 4 on Simple64. On AcropolisLE alone level 4 is 23/25 [0.750, 0.978] and level 5 is 14/25
  [0.371, 0.733]. The per-map reading is descriptive (registration lines 178-183) and changes no
  pass or fail. The direction also flips across levels (AcropolisLE is the weaker map at levels 2
  and 3, Simple64 at level 4), so the level 4 split is not a simple "Simple64 is harder" effect.
- Game-time convention: under the registered secondary 15-minute reading, level 4 has 30 wins
  within 15 minutes, 30/50 [0.462, 0.724], which would not pass; level 3 gives 39/50
  [0.648, 0.872]. Any comparison with Pang et al. 2018 or Liu et al. 2022 (15-minute games) must
  say that at their limit this bot's level 4 result does not clear the bar.
- Weak opponent: the built-in AI at python-sc2 level 4 (MediumHard, Hard in Sun et al. 2018
  numbering) is a weak, scripted opponent with a random build. This is a baseline frame for B1,
  not a claim of playing strength; levels 6 and 7 are lost 44 and 45 times of 50.
- Exploit coverage: one of 35 level 4 wins was audited, and the audit did not check the rubric's
  malfunction criteria frame by frame. "No single exploit" holds only for the 10 audited games, as
  far as the capture shows.

## Required fixes

Blocking (before or in the LEARNINGS entry):

1. `experiments/LEARNINGS.md` (new A1 entry): use the headline wording recommended below. It must
   give L* with the level 4 pooled and per-map Wilson intervals, the map-dependent flag, the
   weak-opponent caveat, the one-audited-level-4-win limit on K3, and the 15-minute secondary
   reading at level 4 (30/50 [0.462, 0.724]). No bare percentages (gate 4).
2. Ties not reported: `experiments/LEARNINGS.md` entry and the post-freeze record in
   `experiments/a/a1_macro_vs_builtin.md` must state ties 2 (seed 1142, level 3, AcropolisLE,
   1201.4 s; seed 1240, level 5, AcropolisLE, 1195.4 s), undecided 0, crashes 0 of 358, losses per
   level, as registration lines 165-166 require; and state that both ties ended below the 30-minute
   limit, so their cause is not the registered time-limit rule and is not established.
   `_evidence/a1_full_summary.txt` (lines 3-11) carries no tie count.
3. `experiments/a/a1_macro_vs_builtin.md`: the record is stale. Line 3 still says "Status:
   PLANNED"; checklist steps 4 and 5 (lines 323-329) are not ticked; there is no dated results
   entry under "Post-freeze record". Add, below line 299 only (outside the hash), a dated entry:
   D0 done (083ff1a), batch done (27a08c1, results sha256 above), L* = 4 with the table, K1 to K3,
   restarts 0, C3 audit link, and a link to this report.

Not blocking:

4. `experiments/a/_evidence/a1_c3_audit.md` line 9: name the commit of `scripts/replay_view` used
   (it is not on `a1-freeze`; PR 11 head 8d67402 / merge 0afc3fa) and where the extracted unit
   lists are; add a line saying the table cannot be reproduced from tracked files, or track a small
   per-game summary of the extracted counts in `_evidence/`.
5. `experiments/a/_evidence/a1_full_summary.txt` lines 1-3: add a listing of the WSL clone's
   `experiments/a/_evidence/` after the batch (expected: no `a1_restart_log.txt`, no partial-file
   archive, no crash log), so "restarts: 0" and "0 crashes" rest on more than the harness print.
6. Optional follow-up, labelled exploratory and post hoc (it changes no registered result and no
   K3 verdict): audit the AcropolisLE level 4 wins (or a seeded sample of at least 5) and the
   Simple64 level 4 losses with the rubric's three malfunction checks done frame by frame, before
   any later claim that level 4 strength is map-general. Track it as a candidate in `TODO.md`, not
   as a change to A1.
7. `TODO.md` lines 95-100: A1 is still listed under "Candidate frames (not registered)" although
   it is registered (line 76); line 91 is unticked although D0 and the batch are done.

Recommended LEARNINGS headline sentence:

"A1 baseline: the scripted Protoss macro bot (version 4) reaches L* = 4 against the Terran
built-in AI (python-sc2 level 4, MediumHard, random build) under the registered rule, on 35 of 50
games at level 4, 95 per cent Wilson [0.562, 0.809], three wins above the 32-win bar and flagged
map-dependent (AcropolisLE 23/25 [0.750, 0.978], Simple64 12/25 [0.300, 0.665]); level 5 fails
at 27/50 [0.404, 0.670]; a baseline against a weak scripted opponent, not a measure of playing
strength."

## Grade

UNMOVED. Every number and the L* = 4 verdict stand as the dossier gives them. This report adds
required reporting (ties), record-keeping fixes and banking wording; it changes no number and no
verdict.

## PR review follow-up (2026-12-03)

The [C3 follow-up](_evidence/a1_c3_audit.md#follow-up-on-the-registered-exploit-rubric-2026-12-03)
replayed the same seeded sample from the Terran perspective and inspected movement, firing,
orders and production after losses. Zero of the ten wins were attributed to a single exploit.
One case, seed 1179, remains unresolved for rebuilding after a late Starport loss under attack.
Counting that case would yield 1/10, below K3's registered majority threshold. It is the only
level 4 win in the audit. LEARNINGS and the post-freeze record now list the outright defeats by
level, and the results record identifies the canonical LF Git checksum.
