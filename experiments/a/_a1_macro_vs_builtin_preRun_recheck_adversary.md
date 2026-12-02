# Adversary report: A1 macro_vs_builtin (PRE-FREEZE RE-CHECK of the fixes)

## Role

Falsify only. No game has been played; StarCraft II is not installed; nothing here was launched. This pass
re-checks the 11 required fixes of
[_a1_macro_vs_builtin_preRun_adversary.md](_a1_macro_vs_builtin_preRun_adversary.md) and the changes made
after it (harness review H3, H4, H11 and its five "Fixes" sections; per-map reporting). Statements in the
review notes about what was fixed were treated as claims to test.

## Sources verified first-hand (2026-12-01)

- CLAUDE.md (gates 1 to 11); experiments/TEMPLATE_adversary.md; the pre-run report (all 154 lines).
- experiments/a/a1_macro_vs_builtin.md (draft registration, all 216 lines) and
  experiments/a/a1_macro_vs_builtin.py (harness, all 1115 lines); bots/protoss_macro.py, bots/helpers.py
  (lines 1 to 40); tests/test_a1_harness.py (all 595 lines).
- `git diff 854fe39 HEAD --stat` (4 files: TEMPLATE_preregistration.md, the registration, the harness, the
  test file; bots/ is unchanged since the scaffold commit 1f69ed6: `git log --oneline -3 -- bots/` printed
  only 1f69ed6).
- .venv/Lib/site-packages/sc2: main.py lines 108 to 237 and 478 to 547, maps.py lines 1 to 60, paths.py
  `latest_executeble` (106 to 118), controller.py map passing (line 29), units.py `random`/`random_or`
  (138 to 143), bot_ai_internal.py `base_build` (74, 639).
- docs/prior-art.md lines 36 to 52; docs/research/sc2-full-game-builtin.md lines 60 to 160.
- Ran, one at a time: `--quick` (23 checks PASS, "quick: ok (0 failed)"); `--registration-hash` (printed
  `073904d9eeb30c1a5a6b6d2814538a2a16ba107e1932c425b33d7623006fb9f5` for the draft);
  `uv run pytest -q tests/test_a1_harness.py tests/test_helpers.py -p no:cacheprovider` (47 passed);
  `pipeline/research/run.py find-all` and `show` (see Citation spot-check).
- Scratch work only under the system temp folder: a local `git clone` of this branch with a fake SC2 folder
  (two dummy map files, no executable), used to follow the freeze sequence and call `preflight()` and
  `determinism_problem()` directly; a fake `sc2.main.run_game` to drive `play_one`; direct calls of
  `restart_split`. `--full` and `--determinism` were never run.

## Overall verdict

PASS_WITH_FIXES

All 11 pre-run fixes are applied in substance (10 APPLIED, 1 PARTLY), and the freeze sequence can be followed
in order (demonstrated in a clone). But four things must change before the registration text is hashed
(fixes 1 to 4 below): a restart can re-roll a level with no registered limit, `restart_split` keeps rows
with an invalid result as losses, the frozen game version is never compared with the installed one, and
the registration contradicts itself and the code in a few hashed sentences. Do not freeze until fixes 1 to 4
are applied.

## Status of the 11 pre-run fixes

| # | Fix | Status | Evidence and attempt to defeat |
|---|---|---|---|
| 1 | Exact FROZEN title token, tests, TBD refusal | APPLIED | `TITLE_RE` (harness line 62), `title_is_frozen` (210 to 213), TBD check (822 to 823), tests 58 to 73. Tried "NOT FROZEN", "NOT YET FROZEN", "UNFROZEN", "(to be FROZEN)", "(FROZEN)", trailing text: all refused. Residue: `(FROZEN 9999-99-99)` is accepted (clone run, preflight returned None); the date is never validated. |
| 2 | Hash the labelled field, play the hashed file, refuse duplicates | APPLIED | `frozen_map_hashes` reads `- <Map> sha256:` only inside "Frozen values" (221 to 229); `map_files` + `len(found) > 1` refusal (829 to 830); `play_one` passes `Map(map_path)` (917), `_setup` passes `map_files(root, n)[0]` (962). In the clone a second `Simple64.SC2Map` under `maps/Ladder/` gave "more than one Simple64.SC2Map ... Nothing played"; a changed file gave "hash ... differs from frozen". Caveat: python-sc2 sends only the relative path (controller.py 29), SC2 reads the file itself, and the hash is taken once at preflight, so a swap mid-batch is not seen. |
| 3 | Seed Python `random`/NumPy; register a determinism check | APPLIED (with a deviation) | `seed_python_rngs` (879 to 885) called in `play_one` (913); D0 in `determinism()` (965 to 984), gate `determinism_problem` (275 to 296). The pre-run fix asked for "enemy build" in the comparison; `compare_determinism` (144 to 155) compares result, length and enemy start position only, and the registration (line 139 to 142) says "start positions" in the plural. See Registration against code. |
| 4 | Crash accounting: on_start Defeat, tracebacks, narrowed except | APPLIED | `Recorder.on_start` sets `started` last (853 to 862); `play_one` narrows the try to `run_game` (915 to 930) and maps "not started" to CRASH (931 to 935); `log_crash` (888 to 891). Driven with a fake `run_game`: Victory+started -> win; Defeat+not started -> crash; exception -> crash and a log file written; C1b `[Victory, Defeat]` -> win; C1b opponent not started -> crash; `[None, Victory]` -> crash; Tie -> tie; Undecided -> undecided. Gap: no test in the suite exercises `play_one` (I did it by hand). |
| 5 | Strengthen C1 (Defeat only) and add a positive control | APPLIED | `c1_void` (126 to 129), `c1b_void` (132 to 134), stages in `batch_stages` (316 to 321), `full()` voids at 1068 to 1073. Tests 89 to 98. Both controls run on Simple64 only (see fix 8 below). |
| 6 | Compare HEAD to Commit at freeze, count untracked files, record build per game | PARTLY | `tree_refusal` (793 to 807) uses `git diff --quiet <freeze> HEAD -- bots harness` and `--untracked-files=all`; per-game `sc2_ping_build` (942). Confirmed: untracked `experiments/a/new.txt` refused. Defeated in part: (a) "Commit at freeze" may be HEAD itself or any commit with identical code (clone run, preflight None); no ancestry or ordering check. (b) Gitignored files under `bots/` are invisible to `git status` (`.gitignore` has `data/`; a `bots/data/x.py` was not flagged, clone run). (c) The frozen "StarCraft II game version" is never compared with the installed build (no code reads it; `rg` for the field in the harness finds nothing). (d) The per-game ping build is recorded but never checked against anything. |
| 7 | State thresholds, power, 15 vs 30 min, early stop cannot change L* | APPLIED | Registration lines 40 to 43, 92 to 94, 120 to 123. I recomputed: Wilson 31/50 lower 0.4815, 32/50 lower 0.5014; 4/50 upper 0.1884, 5/50 upper 0.2136; power at 0.60/0.65/0.70/0.75 = 0.336/0.622/0.859/0.971 (exact binomial, P(X>=32)). All agree with the text. No test pins 31 vs 32 or 4 vs 5 (see Tests). |
| 8 | C3 from every level, report fewer if fewer | APPLIED | `sample_c3_wins` (137 to 141), `full()` 1081 and 1085, registration 150 to 153. Uniform over all levels means the audit is dominated by easy-level wins; non-blocking note below. |
| 9 | Tuning history of `ATTACK_SUPPLY`, `MAX_GATEWAYS` | APPLIED | Registration 50 to 54. Verified: `git log --oneline -S"ATTACK_SUPPLY" -- bots/protoss_macro.py` printed only 1f69ed6; bots/ has no later commit. But see the contradiction in Registration against code item 1. |
| 10 | Naming note for levels 4 and 5 | APPLIED | Registration 64 to 68 matches Sun et al. Table 2 in the cache (L-4 Hard, L-5 Harder, L-6 Very Hard, L-7 Elite) and python-sc2 `Difficulty` (1..7 = VeryEasy..VeryHard; printed from `sc2.data`). |
| 11 | Reword prior-art line 43, re-fetch Pang at source | APPLIED | docs/prior-art.md lines 41 to 45 now says the 96/97/94 per cent are for "a 3-layer hierarchy trained against those cheating levels". Pang 2018 is in the cache as primary full text (`arxiv:1809.09095`, fetched_at 2026-12-01T19:45:52+00:00) and I read it (see Citation spot-check). |

Count: APPLIED 10, PARTLY 1 (fix 6), NOT APPLIED 0.

## Registration against code

Matches I checked line by line (no finding): opponent `Computer(Race.Terran, Difficulty(level), AIBuild.RandomBuild)`
for levels 1 to 7 (harness 46, 905; printed from the fake run: Race.Terran, MediumHard, RandomBuild, seed 1000,
game_time_limit 1800, realtime False); maps Simple64 and AcropolisLE (50); 25 games per map and level (51);
seeds 1000 to 1349 in (level, map, index) order (103 to 112), C1 1350 to 1354, C1b 1355 to 1357, D0 999;
`seed_python_rngs`; 350 + 8 games; L* with lower bound > 0.5 and "every level below played"
(`l_star` 171 to 180); early stop at upper < 0.2 and break (183 to 197, 1077 to 1079); K1 strictly above 5 per
cent (200 to 202); K2 (`c1_void`/`c1b_void`); crash, tie, undecided accounting (88 to 100, 931 to 935);
per-map table and flags (502 to 542) change no pass or fail (L* is computed from `by_level` only, 1083);
the `--full` stage order (316 to 321); the empty-file rule (998 to 1003).

Differences (code vs registration):

1. Contradiction inside the registration: line 54 says "No tuning after the first evaluation game", while
   lines 111 to 113 say a flagged level "is where losses are looked at first before any change to the bot".
   The harness forbids any bot change after the freeze (`tree_refusal`), so the second sentence promises
   something the gate refuses. Hashed text; must be fixed before freezing.
2. D0: registration line 140 to 141 says "Result, game length and start positions are compared";
   `compare_determinism` compares `enemy_start_pos` only (146 to 150). Own start position is not compared.
3. Frozen values: "StarCraft II game version" (line 16), "map pack" (17, 19) are free text that nothing reads
   or checks (preflight only checks `TBD-AT-FREEZE`, the map hashes and the commit). The registration says
   the game version is "recorded per game", which is true, but a different installed build than the one
   frozen would run without complaint on a first `--full`. Only `--restart` compares builds, and only to
   the kept rows.
4. Line 22 to 24: "'Commit at freeze' is the last commit before the freeze commit". The sequence (lines
   206 to 208) makes it the parent of the commit that records the Frozen values, while the title commit
   (step 5) is also called the freeze. Read literally, "the last commit before the freeze commit" would be
   the D0 commit of step 4, which cannot be named in the file. The wording is ambiguous in hashed text.
5. K1 lists "timeout": there is no wall-clock timeout anywhere in `play_one` or `full()`. A hung game hangs
   the batch and is never recorded. K1 and K3 are also only evaluated at the end (`full()` 1083); K1 never
   ends a batch early although the heading says "any one ends the experiment" (cost only).
6. Secondary measures "median game length" and "wins within 15 minutes" are promised (lines 105 to 107);
   no code computes them (only the CSV column exists). "Report the mix by level" in C3 is manual with no
   registered place where the audit table is recorded in a tracked file (CLAUDE.md evidence rule).
7. Both game modes: harness docstring (line 11) says D0 runs "same preflight minus the title"; code also
   skips the registration-hash check in D0 (`require_frozen_title` gates both, 813 to 818). Harmless, but D0
   can be recorded against text that fails the hash.
8. Per-game run parameters not registered or recorded: python-sc2's default `game_step`, `disable_fog`, and
   the map hash per row (only the map name is in the CSV). They are fixed by the pinned python-sc2 version,
   so this is a reproducibility note, not a hole.

## Attacks on the newer gates

Registration-hash gate (`registered_span`, `registration_hash_problem`, harness 244 to 272):
- Tried in the clone, with the freeze sequence followed in order (steps 3, 4, 5, preflight returned None, and
  `determinism_problem` returned None): editing K1 from 5 to 50 per cent without touching the hash line was
  refused ("edited after the freeze"). Editing it, running `--registration-hash`, pasting the new hash and
  committing was ACCEPTED (preflight None). The gate is self-attested: it catches an accidental edit, not a
  deliberate silent one; only `git log` shows the change. Editing the header (`Status:` lines 3 to 9) and
  the title date is not covered by the hash and was accepted. The registration wording ("the harness
  refuses ... the registered text no longer matches the hash") is literally true, but the review note's
  claim that H4 is closed overstates it. NON-BLOCKING (fix 5).
- Freeze order works: HEAD0 recorded, Frozen values filled and the hash pasted (commit S3, title still
  DRAFT), D0 evidence committed with `commit: S3`, title set and committed; `tree_refusal` passes because
  `git diff --quiet HEAD0 HEAD -- bots harness` is empty. Naming a commit that exists before the file that
  names it is therefore possible. Two traps: (a) any file under `experiments/a/` that is untracked or
  modified blocks every game mode, including this report, so it must be committed before step 3;
  (b) the named SHA must survive on the branch used to play (a squash or rebase merge would orphan it; the
  git command then fails and the harness refuses, fail closed, but with no way forward).
- The D0 evidence file is hand-writable: I wrote a four-line file with `reproducible: True`,
  `completed: True`, `commit: S3` and it passed `determinism_problem`. The `run i:` lines are not
  cross-checked. D0 can be rerun until it is reproducible; the file is overwritten and the reruns are not
  logged (gate 7).

`--full --restart` (`restart_split` 328 to 393, `commit_restart` 436 to 499, `full()` 998 to 1036):
- No path found that loses rows: the archive is a byte copy of the partial file taken before the swap
  (473 to 478), the swap is `os.replace` of a fully written staged file, and the pending record covers a
  failure before and after the swap. The tests for these paths (388 to 524) do assert the archive bytes, the
  log line and the pending record, so they can fail.
- No path found that replays a completed stage or a completed game, except the affected stage by design.
- Re-roll: yes. The registration allows a restart after "a harness failure (not a result)", but the code
  cannot tell a harness failure from a user who interrupts a bad level (Ctrl-C is not caught) and restarts:
  the same seeds are replayed and, if D0 says `reproducible: False`, the draw is different. There is no cap
  (registration line 133 to 134), no reason is recorded, and the log line (487 to 488) holds only counts of
  rows, not the discarded wins, losses and crashes. The discarded result survives only in
  `_evidence/a1_partial_<n>.csv`, which is untracked until committed and not required to be reported.
  Gate 3 hole. BLOCKS (fix 1).
- Invalid rows are kept: calling `restart_split` with a complete L1 whose row 20 has `result = "garbage"`
  and whose last row has `result = None` returned 58 kept rows and next stage "L2" with no problem. It
  checks kind, seed, map and level only (349 to 359). Such rows count as losses in `level_interval` and
  are written back. Gate 4 and gate 10. BLOCKS (fix 2). A torn last row is refused only by accident (a
  truncated `bot_commit` fails the code-identity check), which leaves no sanctioned way to drop it.
- Empty-file rule (998 to 1003): safe for an interrupted first write, but it also accepts a file that someone
  truncated by hand, then deletes and replays from C1 with no archive, no log and no note in the audit
  trail. Deleting the file has the same effect; the "refuses to overwrite" claim only guards accidents.
  NON-BLOCKING (fix 9).
- Pending record and log repair: checked the branches (pending matches the original, matches the staged
  file, matches neither; torn log tail; locked read). The logic is consistent with the tests. The name
  check `prev.name not in logged` cannot confuse `a1_partial_1.csv` with `a1_partial_10.csv`.
- A restart with a kept stage whose rows were written by different code is refused only if
  `same_code` (git) says they differ; a row's `bot_commit` is a free text cell and can be edited.

D0 gate: see above (hand-writable file); `reproducible: False` is accepted as registered.

Per-map reporting: `per_map_table`/`format_per_map` (502 to 542) read rows only; `l_star`, `early_stop`,
`kill_k1`, `kill_k2` do not call them. The final loop prints after `l_star` is computed (1083 to 1087). I
found no pass or fail that changes. A flagged level rests on non-overlap of two n=25 Wilson intervals
(strict inequality, so touching intervals are not flagged). Confirmed by the test at 534 to 550 and by
`--quick`.

## Discipline gates

- Gate 3 (optional stopping): the early-stop rule is registered and cannot change L*. The restart path above
  is the exception (re-roll without a recorded reason). D0 reruns are unlogged. K1/K3 are post hoc.
- Gate 4 (crash, tie, draw accounting): crash, tie, undecided are separate outcomes (`tally`, 158 to 163) and
  count as losses; an on_start failure is a crash. Violation: `restart_split` accepts an invalid result.
  `full()` prints no per-outcome tally in the end report (only K1 fired/clear); the counts must be computed
  from the CSV by hand.
- Gate 5 (provenance): per row seed, SC2 base build and ping build, python-sc2 version, bot commit; map hash
  only in the registration. Missing: the frozen game version is not enforced (fix 3).
- Gate 7 (tries): restarts logged; D0 reruns not logged; tuning history stated and verified.
- Gate 9 (exploit audit): C3 is manual and "single exploit" has no rubric beyond three examples; the audit
  table has no registered tracked location; `replays/` is untracked and must not be cited.
- Gate 10 (fail closed): preflight is closed for title, TBD, hash, map presence, duplicates, hash, commit,
  dirty tree. Open: ignored files under `bots/`, frozen game version, invalid CSV rows on restart, no
  timeout.

## Tests

- Cannot fail after the freeze (time bomb): `test_full_and_determinism_refuse_today` (tests 115 to 123)
  asserts `"FROZEN" in preflight()`. On the frozen file with no SC2, preflight returns "StarCraft II not
  found", so the test fails at step 5 and `tools/run_all_checks.py` goes red. It must be rewritten at freeze
  (tests/ is outside the code-pin, so this does not break the gate).
- Missing for registered numbers: no test pins that 32/50 passes and 31/50 fails L*, or that 4/50 triggers
  the early stop and 5/50 does not (only 25/50, 40/50, 10/50 are used; `test_per_map_...` happens to assert
  32/50 passes). I computed the boundaries by hand (table above), so they are right today.
- Missing: nothing tests `play_one` (the opponent construction, `started`/crash mapping, the C1b list
  result), `preflight` map branches, `tree_refusal`, `seed_python_rngs`, or that `LEVEL_NAMES[l] ==
  Difficulty(l).name`. I checked the last three by hand (they hold) but a regression would not be caught.
- Missing: `restart_split` is never given an invalid `result` or a missing column.
- Meaningful as written: `test_title_refused`, the hash normalisation test (loops over every character of the
  span), the D0 gate tests, the restart interruption tests, `test_per_map_table...`.

## Citation spot-check

Cache commands worked (`uv run python -X utf8 pipeline/research/run.py find-all ... --slug
sc2-full-game-builtin`). Five claims checked against the cached primary text and against
docs/research/sc2-full-game-builtin.md:

1. Pang et al. 2018, "maximum length of each game to 15 minutes", Protoss vs Terran, simple64: cached
   `arxiv:1809.09095` paragraph [21]; rendered page lines 80 (claim) and the quote c23. Supports registration
   lines 74 to 75 and 92 to 94. OK.
2. Vinyals et al. 2017, Abyssal Reef, easiest AI, TvT, "Maximum game length was set to 30 minutes, after
   which a tie was declared": `find-all "Maximum game length"` hit `arxiv:1708.04782`; page quote c9. Supports
   line 92 to 93 ("the SC2LE convention"). OK (their setting is the full-game baseline experiment).
3. Liu et al. 2022, "18000 game steps (about 15 minutes)": `find-all "15 minutes"` hit `arxiv:2209.11553`.
   Consistent with the registration's note that the 15-minute limit is Pang's and Liu's, not the 30 of this
   registration. OK.
4. Pang 2018 and Liu 2022 "93% ... level-7" (prior-art line 42): `find-all "93%"` hit both papers plus the
   Liang 2023 abstract. OK.
5. Sun et al. 2018 Table 2 level names (registration lines 64 to 68): `find-all "Very Easy"` hit only
   `arxiv:1809.07193`; the table row reads "Very Easy Easy Medium Hard Harder Very Hard Elite Cheat Vision
   Cheat Resources Cheat Insane" for L-1..L-10. Registration mapping (4 Hard, 5 Harder, 6 Very Hard, 7 Elite)
   OK. Python-sc2 names checked from `sc2.data.Difficulty` directly.

Tool quirk, not a catch: `show arxiv:1809.09095 --find "93%"` printed only the header (the source uses the
ligature in "difficult" and a different quote character); `find-all` found it. The registration also uses
the 0.93 figure only through prior-art, not directly.

Confabulation catches: 0.

## Required fixes

1. BLOCKS FREEZE. Close the restart re-roll path. Registration: say that `--restart` is for a harness
   failure only, that every restart records its reason and the wins, losses, ties and crashes of every
   discarded row, and that the report lists them (not just the restart count). Harness: `commit_restart`
   writes those counts into the log line (the data is already in `data`); optionally require `--reason
   "<text>"` and store it. Test: a restart log line contains the discarded win count.
2. BLOCKS FREEZE. `restart_split` must validate each kept row: every column present (no `None`), `result` in
   `OUTCOMES`, `crash` equal to `int(result == "crash")`; refuse otherwise with a message. Add tests with
   `result="garbage"`, `result=None` and a missing column. Decide and register what happens to a torn last
   line (drop with a log entry, or refuse and say how to proceed).
3. BLOCKS FREEZE. Make the frozen game version real: register its exact form (for example the base build
   number printed by `sc2_base_build`), parse it from "Frozen values", and refuse in `preflight` when the
   installed build differs; also compare the first game's `sc2_ping_build` with it.
4. BLOCKS FREEZE. Fix the hashed wording: (a) line 54 vs lines 111 to 113 (state that no bot change is made
   after the freeze; a flagged level is only reported); (b) D0 "start positions" vs enemy-only in code (change
   one); (c) line 22 "last commit before the freeze commit" to "the parent of the commit that records the
   Frozen values"; (d) K1 "timeout": add a wall-clock limit per game in `play_one` and record it as a crash,
   or remove "timeout"; (e) secondary measures: add the code (median length, wins within 15 minutes) or
   drop them from the registration; (f) register where the C3 audit table is stored (a tracked
   `_evidence/` file) and a one-line rubric for "single exploit".
5. NON-BLOCKING. Bind the registration hash to something the registration cannot rewrite: have `--determinism`
   write `registration_sha256:` into the D0 file and have `--full` compare it with the current span hash, so
   a silent edit plus re-hash after D0 forces a visible D0 rerun. Soften the H4 wording in the review note.
6. NON-BLOCKING. Tests: add boundary tests (31/50 fails L*, 32/50 passes, 4/50 early-stops, 5/50 does not);
   a `play_one` test with a fake `run_game` (the cases I ran above); `preflight` duplicate-map and
   hash-mismatch tests; `LEVEL_NAMES` equals `Difficulty(l).name`; rewrite
   `test_full_and_determinism_refuse_today` so it survives the freeze.
7. NON-BLOCKING. Log each D0 run (append, do not overwrite) so reruns are countable.
8. NON-BLOCKING. Controls run on Simple64 only; a recorder problem that depends on AcropolisLE (for example
   `enemy_start_locations`) would pass C1 and C1b. Either run one C1b game on AcropolisLE or state the limit.
9. NON-BLOCKING. Audit trail: record `git ls-files` state of the results file; refuse or log when the CSV is
   missing but `_evidence/a1_partial_*` or a tracked CSV exists; add a read-only `--report` mode so the L*,
   per-map and C3 output can be reproduced from the CSV after an interrupted batch.
10. NON-BLOCKING. Freeze procedure: commit this report and every other `experiments/a/` file before step 3
    (untracked files block all game modes); validate the title date; check that "Commit at freeze" is an
    ancestor of HEAD; consider `git status --ignored` for `bots/`; rehash the maps once at the end of the
    batch; stratify the C3 sample so some audited wins come from levels at and just below L*.

## Grade

MOVED. The report changes the registered text (items 1, 3 and 4 add or reword hashed sentences), the
harness (items 1 to 3) and the freeze order (this report must be committed first), and it replaces the
claim that the freeze and restart gates are closed with the narrower claim that they catch accidents, not
deliberate edits or re-rolls.
