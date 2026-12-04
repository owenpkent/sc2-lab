# Adversary report: B0 (short pre-freeze pass on the fixes, 2026-12-04)

## Role

Falsify only. Nothing was fixed, tuned or rescued, and nothing was frozen. This is the short pass
CLAUDE.md gate 1 asks for before a freeze whose batch is over about 8 hours. Scope: the fixes TODO.md
marks done for B0, whether the registration and the code agree on what will be frozen, and whether a
finished batch can still write its summary. It is not a full re-review and it is not the gate 11
report for a result (the file name keeps `preRun` so that `tools/check_records.py` never accepts it
as one).

Not run: the GPU, WSL, `--pilot`, `--full`, `--hook-validate`, `--cpu-smoke`, `--quick`, pytest and
`tools/run_all_checks.py`. Tests were read by name only, so "has a regression test" below means a
test with that name exists, not that it passed today.

## Sources verified first-hand

Opened 2026-12-04, at HEAD `63acb41` (branch `replay-view-two-player`, tree clean under
`experiments/b` before this report was written):

- `CLAUDE.md`, `TODO.md` lines 110 to 244, `experiments/README.md`, `experiments/TEMPLATE_adversary.md`
- [b0_smax_ippo_vs_mappo.md](b0_smax_ippo_vs_mappo.md) (355 lines), [b0_logic.py](b0_logic.py)
  (1,170 lines), [b0_smax_ippo_vs_mappo.py](b0_smax_ippo_vs_mappo.py) (871 lines), all read in full
- [the re-check report](_b0_smax_ippo_vs_mappo_preRun_recheck_adversary.md) (R1 to R12 are its ids)
- `_evidence/b0_hook_validation.txt`, `b0_cpu_smoke.txt`, `b0_quick.txt`, `b0_pilot.txt`
- `vendor/jaxmarl_3f4f3d3/ippo_rnn_smax.py` lines 466 to 601 (the hook), the scan lines of both
  trainers, both `.orig.yaml` files (budget, sizes, env settings, the three disclosed hyperparameters)
- `notes/reviews/harness_review_2026-12-01.md` (H1 to H15 and the fix tables), `tools/check_records.py`
- `tests/test_b0_logic.py`: test names only (97 tests)
- `docs/research/smac-testbeds.md` lines 136 and 167, `docs/research/marl-evaluation.md` lines 32, 49,
  63, 64 and 76
- Git, read only: `git diff --name-only bbba934 HEAD -- experiments/b`, the same for `c96c182`,
  `git merge-base --is-ancestor` for both, `git status --porcelain`, `git check-ignore`
- One scratch script in the session scratchpad (not in the repo), run with the project interpreter
  and `-B`: it imports `b0_logic` only (numpy, no jax), reads the registration and the evidence, and
  builds everything else in memory. Its outputs are quoted below as "probe".

## Overall verdict

PASS_WITH_FIXES

All 16 listed fixes are present at file and line and do what their TODO line says. A freeze simulated
in memory passes the gate with the tracked pilot and hook evidence, and a synthetic finished batch
(rows read back from CSV as strings, with crash rows, NaN rows and a failed control) writes its
summary. One thing must change before the freeze: the registered definition of a crash and of an
aborted batch is narrower than what the code does, and the two disagree on a reachable case (a
device fault whose message is not on the harness's pattern list). That is a text edit in the hashed
span; it needs no code change and no evidence re-run.

## 1. The fixes, each checked in code and text

| Fix | Status | Where |
|---|---|---|
| B0-R1 CPU evidence at one commit | CONFIRMED | Line 1 of `b0_hook_validation.txt`, `b0_cpu_smoke.txt` and `b0_quick.txt` names `bbba934`; writers at harness 73, 774, 813; label 245-250. `git diff --name-only bbba934 HEAD -- experiments/b` lists only `_evidence/` files and the registration, so the code is unchanged since. |
| B0-R2 hook validation is a gate | CONFIRMED | `hook_validation_problems` logic 895-911; `freeze_problems` 985-992; pilot harness 528 with 501-506; full 668-669. Registration 221-225, 285. Probe: the tracked file returns no problems. |
| B0-R3 NaN and bad hook count restart | CONFIRMED | NaN flag harness 361-362; inconsistent count or NaN win rate 368-371; restart loop 405-425, cap logic 86; `hook_problem` refuses a non-finite rate, logic 734-735. Registration 158-159, 175-177, 257-259. |
| B0-R4 pilot evidence checked for content | CONFIRMED | `pilot_problems` logic 831-887 (planned runs 852-860, backend 867, win rate 873-878, one driver 884-886); frozen driver and wall-clock 927-953; real date 658-663 and 679-680. Probe: the tracked pilot file returns no problems. |
| B0-R5 rows validated at start and in summarise | CONFIRMED | Full harness 683-689; `summarise` logic 486-489; `results_problems` 412-439. Registration 184-186. |
| B0-R6 wording | CONFIRMED | Null plan conditional on fit 267-271; K1 judged once 258-259; endpoints 73-75 and logic 250-259; resume is the freeze commit 181-183 and logic 720-723; mirror reading 88-93 and logic 45-48, 526-535. Probe: `MIRROR` is the eight scenarios the text lists. |
| B0-R7 resource error aborts, M0 probe | CONFIRMED, with finding 3.1 | Abort harness 411-415 and 705-707; patterns logic 742-750; M0 plan logic 32-38, 132-145; M0 run harness 580-604. Registration 177-179, 206-216. Pilot file lines 6 to 9: four M0 lines, flag ok, fraction 0.5. |
| B0-R8 profiles removed, C4 computed and saved | CONFIRMED | No "profile" in the registration or the code (`rg -i profile`). `c4_summary` logic 1068-1149; `write_summary` harness 652-663, called at 737; file name logic 36. Registration 234-244, 306-307. |
| Decision rule (revised) | CONFIRMED | `decide` logic 369-386, called at 522; H1 at 509; reading at 511. Registration 82-104. |
| H1 one role name `C3` | CONFIRMED | Logic 127, 741, 844, 856; pilot file line 5 starts `C3 `. |
| H2 K2 on 2s3z, measured control only | CONFIRMED | Logic 43, 389-409, 506-516; stop after C1 harness 722-726. Registration 260-261, 293-295. |
| H4 registered text hashed | CONFIRMED | Logic 623-655, 670-672; harness 853-855. Probe: an edit in the span is refused, an edit below `## Post-freeze record` leaves the hash unchanged. |
| H12 environment hash recomputed | CONFIRMED | Logic 605-620; harness 195-199, 675-676, 856-858. |
| H13 `restarts` and `head_commit` columns | CONFIRMED | Logic 81, 84, 301-305; harness 384, 408. |
| H14 C3 comparison must have run | CONFIRMED | Logic 87, 777-782, 879-881; harness 576-579, 627-630. Pilot line 5: `c3_max_abs_param_diff=0.000e+00 repeats=exactly`. |
| H15 D and its reading computed | CONFIRMED | Logic 233-259, 510-511, 520-521. |

Count: 16 of 16 confirmed. H3 and H11 are A1 only; H5 to H10 do not touch B0.

Sampled from the two pull request 4 review rounds (TODO 192-203), also present: an incomplete last
record is refused (logic 442-479; probe: a cut inside the last record is refused, a cut before the
final CR LF or between CR and LF asks only for the newline); `--full` needs at least the probed
memory fraction (harness 680, logic 810-828; probe: 0.4 refused, 0.5 accepted); every pilot attempt
is kept (harness 509-521, 533); the CR and LF repair (harness 695-701); only sidecars named by the
rows are opened (harness 634-649); a missing dependency keeps the pilot evidence (harness 541-552).

Pilot numbers in the dossier recomputed from `b0_pilot.txt`: 1021/1024 = 0.9971 and 1022/1024 =
0.9980; mean P0 wall-clock 302.145 s; 280 x 302.145 + 14 x 5.085 = 84,672 s = 23.52 h; the run
wall-clocks sum to 27.7 minutes. All match the "Pilot attempts" entry (registration 345-354).

## 2. Registration against code, for what will be frozen

Agree, checked line by line: the 14 scenarios and their order (registration 128-130, logic 21-25);
280 runs, seeds 0 to 9, pilot seeds 100 and 101, keys 10000 + index, 20000 + scenario index, 30000
to 30003, 40000 to 40003 (136-140; logic 26-34, 94-140; probe: `check_key_separation` returns no
problems); 1,024 episodes (141, logic 37); 10,000 resamples, seed 7 (161-162, logic 39-40); budget,
sizes and env settings come unchanged from the two `.orig.yaml` files (lines 2 to 6 and 17 to 24 of
each), and the disclosed learning rate, clip and entropy values match them; H1, the margin and the
three readings; pipeline fit and the trainer choice; K1 (more than 14 of 280: probe, 14/280 is not
above 0.05 and 15/280 is); K2; the order C1, IPPO, MAPPO (173-175, harness 713-735); resume and the
file checks (181-197, harness 673-689); the pilot content checks and the `--full` refusals
(285-301).

Simulated freeze (probe, in memory, the registration file untouched): title set to FROZEN, the four
placeholders filled with HEAD, a 64-hex stand-in, a date and the pilot's 302.1, the hash recomputed
and written on the header line. `freeze_problems` then returns no problems with the tracked pilot
and hook files. Accepted forms for the wall-clock: `302.1`, `302.1s`, `302.1 s`, `302`. Refused:
`303.2`, `about 302 s`, `5 min`. Accepted date: `2026-12-04`. Refused: `2026-13-40`, `4 Dec 2026`.
The frozen driver (621.14) equals the pilot's on all nine lines.

Disagree: see 3.1 (blocking) and the wording items under N5.

## 3. What a fix broke or left inconsistent

### 3.1 The registered crash and abort rule is not the code's rule (blocking, text only)

Registration 175-179 names three events that restart a run (a crash, NaN parameters, an inconsistent
hook count) and one that aborts the batch (a GPU resource error, with four examples). The code has
three more outcomes the text does not state:

- A "resource error" is whatever matches a fixed pattern list (logic 742-744). Any other
  `RuntimeError` is a crash: restarted twice, then written as a row scoring 0 (harness 416-437),
  and never repeated, because a resume skips every row already written (harness 711, 728).
- An exception that is neither `RuntimeError` nor `ArithmeticError` is re-raised (harness 416-417):
  the batch stops with a traceback and no row. Under the registered wording that is "a crash" and
  would restart and then score 0.
- A missing scenario, a non-GPU backend, an `ImportError` and a `MemoryError` also abort with no row
  (harness 409-415, 338-347, 216-217). The text covers the first two elsewhere (132, 153-154).

Falsifying test (probe). Error texts written by me, not captured from jax, so they show what the
pattern list does and not what jax prints: `RESOURCE_EXHAUSTED: Out of memory` and
`CUDA_ERROR_UNKNOWN` abort; `INTERNAL: cuBLAS error`, `INTERNAL: cuSolver internal error`,
`DNN library initialization failed`, `Failed to execute XLA Runtime executable` and `the GPU has
fallen off the bus` do not, so each would become a zero row. Then, on a synthetic batch where both
methods are drawn from the same distribution (win rates 0.86 to 0.94 everywhere):

| MAPPO rows scored 0 | D, 95 per cent interval | Reading | K1 | Pipeline fit |
|---|---|---|---|---|
| 0 | +0.001 [-0.004, +0.007] | practically_equivalent | no | yes |
| 7 | -0.044 [-0.062, -0.024] | small_or_uncertain | no | yes |
| 14 | -0.090 [-0.110, -0.070] | small_or_uncertain | no | yes |
| 15 | -0.096 [-0.116, -0.076] | small_or_uncertain | yes | no |

What the attack did and did not do: up to 14 such rows leave K1 clear and the pipeline "fit", move D
by more than the margin and turn an equivalent result into an uncertain one. It did not produce a
`meaningful_difference` here: the PoI interval still held 0.5 ([0.371, 0.509] at 14 rows), so the
trainer stayed IPPO. The registered two-key reading (H1 and D) limits the damage; it does not remove
it for a result already near a boundary. MAPPO runs all come last, so a fault late in the batch
lands on one method only.

The disagreement is in a definition the freeze will fix in place, and after the batch there is no
registered way to repeat such a row. See required fix 1.

### 3.2 Could the batch finish and fail to write its summary

Tried and not broken (probe): 294 rows built to the schema, written with `csv.DictWriter` and read
back with `csv.DictReader` (every value a string), with an empty and a `nan` training win rate, two
NaN rows with `restarts` 2 and a crashed C1 control on 3m. `results_file_check`, `results_problems`,
`summarise`, `c4_summary` with no sidecar on disk (63 listed as missing, nothing raised) and
`summary_json` all ran; the JSON was about 7,000 bytes. The one case that raises in `summarise`, a
2s3z control that measured nothing (logic 506-508), is stopped after C1 and before any training run
(harness 722-726; probe: `k2_control_problem` reports it). If the summary step itself failed after
the last run, the rows are already on disk and a second `--full` skips every run and goes straight
to the summary (harness 711-737). No path found where 280 rows exist and no summary can be made.

Not settled by reading: that the real hook output always satisfies `validate_row` at `append_row`
(harness 453-458). An invalid row there raises after the run has trained and would repeat on every
resume. The pilot's nine runs give consistent counts and the hook computes `win_rate` as wins over
1,024 (trainer 567-568), so I could not make it fail on paper.

### 3.3 Freeze-flow traps (none is a defect; each fails closed)

- This report is an untracked `.md` under `experiments/b`. `dirty_problems` (logic 706-717) exempts
  only the results file and `_evidence/`, so `--hook-validate`, `--pilot` and `--full` refuse until
  it is committed (probe confirmed). See required fix 2.
- Any change to a `.py` file under `experiments/b`, a comment included, voids both the hook
  evidence and the pilot evidence (`tree_problems`, logic 688-703; `--full` checks the pilot commit
  at harness 678; probe confirmed). So no code tidy-up before the freeze unless the CPU evidence and
  the GPU pilot are re-run.
- "Commit at freeze" must stay an ancestor of the HEAD that runs (harness 266-269). A squash or
  rebase merge of the freeze branch breaks that and `--full` refuses; a merge commit keeps it.
- The placeholder check searches the whole file (logic 978-981). Writing the literal placeholder
  word anywhere below `## Post-freeze record`, for example in an amendment, makes `--full` refuse
  (probe confirmed).

## 4. Non-blocking items

From the re-check report:

- R9, open. The hash is not anchored outside the file and nothing stops a re-run after the results
  file is deleted. Should not block: the freeze commit's diff shows any later edit, and the pilot's
  C3 repeated exactly, so a re-run would reproduce the same rows. Free mitigation: put the
  registration hash in the freeze commit message.
- R10, mostly done. Tests now exist by name for the NaN restart (872, 880), the resource abort (909,
  948, 983), the endpoints (1112), fake pilot content (1021), a truncated record (1377) and the
  summary file (1229). I found none that runs `full()` with its real gates in order or asserts that
  no win rate reaches the console. Should not block.
- R11, part resolved. The backend string is `gpu` on all nine pilot lines. `jax.effects_barrier()`
  was not added (`rg effects_barrier` finds nothing); it affects only the reference column
  `train_win_rate_last` and the P0 check, which passed at 1.0 against 0.997 to 1.000. Should not
  block, and must not be added now (see 3.3).
- R12, open. The registration does not say that the bootstrap treats same-seed IPPO and MAPPO runs
  as independent (`rg -i independen` finds lines 165 and 222 only; the code does so at logic
  220-230, 239-247). Should not block, but it is free to add in the same edit as fix 1; after the
  freeze it needs a dated amendment. The heuristic-copy baseline is for a later experiment.

New in this pass:

- N1. "Reported separately" (registration 158-159) has no code: the summary holds one number,
  `crash_nan_share` (logic 542), with no split by method, scenario or flag. The report must list the
  failed rows from the results file by hand.
- N2. Provenance columns are recorded per row and never compared after the start: `validate_row`
  (logic 287-346) does not look at `trainer_sha256`, `config_sha256`, `driver` or the versions, and
  the trainer file is read from disk again for every run (harness 287-301). A branch switch or an
  edit in a shared working tree during a 24 hour batch would be recorded, not refused. Mitigation
  with no code change: run the batch from a clone or worktree nothing else touches, and have the
  post-run adversary check each of those columns holds one value equal to its pin.
- N3. The frozen driver is compared with the pilot file only (logic 927-937). The live driver is
  recorded, not enforced, and `driver_version` returns `unknown` on any failure (harness 202-209).
- N4. Registration 207-208 says the two-update M0 probe has "the full run's" memory footprint. Both
  trainers return the per-update metric from the outer scan (ippo 453 and 464-465, mappo 615 and
  626-627), which stacks one slice per update: 2 in M0, 610 in a real run. Whether jax removes the
  unused stack was not checked (it needs a run). If it does not, the first 27m_vs_30m run could
  exhaust memory; that aborts with no row and a resume at a larger fraction is allowed, so the cost
  is a stop, not a bias.
- N5. Wording: the console can print `nan` as well as ok or crash (registration 173-174, harness
  719, 735); the Modes column list (301-305) omits `episodes`; "seeds of one cell may be vectorised"
  (150) is not what the harness does (one run per seed, harness 727-733).
- N6. Outside the hash: `experiments/README.md` line 23 still says B0 waits on a GPU for the pilot;
  freeze step 2 (registration 323-325) is not ticked although the evidence exists; the comment at
  logic 31 is out of date (leave it, see 3.3).

None of R9 to R12 or N1 to N6 should block the freeze.

## Checks

- A1 Reproduction: no results yet. The pilot figures in the dossier recompute from `b0_pilot.txt`
  (section 1). Result: PASS for the pilot record.
- A2 Opponent and map pool: scenarios, enemy and settings match between text, code and the vendored
  configs. Result: PASS.
- A3 Stopping rule and game count: fixed N in code; no interim print of a win rate in `--full`.
  The crash and abort rule differs between text and code. Result: FIX (required fix 1).
- A4 Seed separation and held-out integrity: key ranges disjoint (probe); no evaluation key has been
  used (no results file exists; pilot and M0 keys are their own ranges). Result: PASS.
- A5 Crash, draw and timeout accounting: counted per row and validated; failed runs are not listed
  per method in the summary (N1). Result: PASS with N1.
- A6 Baseline and exploit audit: random floor only, as registered; C4 summary is computed by code.
  Result: PASS for a calibration run.
- A7 Multiple testing: two configurations, one primary comparison. Result: PASS.
- A8 Citation spot-check: nothing was fetched from the network in this pass. Three claims the fixes
  lean on were re-read against the verbatim quotes in the rendered pages: the 50 per cent and
  failure-to-learn sentence (`smac-testbeds.md` 167, registration 85-88), the probability of
  improvement definition and that it ignores effect size (`marl-evaluation.md` 76 and 64,
  registration 55-65), and R = 10 (`marl-evaluation.md` 49, registration 136-137). The registration
  matches all three. Confabulation catches: 0. Result: PASS, cache re-read only.

## Open checks that need a run (for the owner, none run here)

1. After the freeze commit, in the WSL venv: `--full --mem-fraction 0.5` without
   `--gpu-free-confirmed`. It runs every refusal check, imports no jax and writes nothing (harness
   666-694). The only output should be the line about the GPU flag. Anything else is a freeze
   problem found before the GPU is asked for.
2. `nvidia-smi` in WSL just before the batch: the driver should still read 621.14 (N3).
3. Optional, N4: whether the stacked per-update metric is kept in memory at 610 updates on
   27m_vs_30m and smacv2_20_units.
4. No re-run of `--hook-validate`, `--cpu-smoke` or `--quick` is needed while the code under
   `experiments/b` stays as it is at `bbba934`.

## Required fixes

1. Before the freeze, rewrite the restart and abort sentences of the "Stopping rule" (registration
   175-179) so they state the code's rule exactly. A crash, restarted with the same seed at most
   twice and then scored 0: a `RuntimeError` or `ArithmeticError` whose text does not match the
   resource patterns, NaN final parameters, an inconsistent hook count, or a NaN evaluation win
   rate. An aborted batch, with no row written and the run repeated on resume: an error whose text
   matches `resource_exhausted`, `out of memory`, `oom`, `device lost`, `cuda_error`, `cuda error`
   or `failed to allocate`; a `MemoryError`; a missing scenario; a backend that is not the GPU; an
   `ImportError`; any other exception type; a stop by the operator. Add one sentence saying that a
   device fault whose message is outside that list is therefore scored as a crash, and that every
   row with flag `crash` is listed in the report with its method, scenario, seed and its restart-log
   entry. This is text only: no code change, no evidence re-run. The alternative, changing the code
   so that any exception raised by a run aborts the batch, is the stricter rule but voids the hook
   and pilot evidence (CPU evidence and the GPU pilot would be re-run).
2. Commit this report in the freeze commit or earlier. Until then the three gated modes refuse.

## Grade

MOVED. The pass confirms the 16 fixes and the freeze path, and it changes the registered text before
the freeze: the definition of a crash and of an aborted batch, which decides which runs score 0.

## Addendum 2026-12-04: re-check after the stricter abort rule

Scope: the uncommitted change on branch `b0-prefreeze-adversary` (two `.py` files, the registration
and the tests) that replaces required fix 1 above with its stricter alternative. Read only: the
`git diff` of the four files, the changed functions in full, and `rg` over `experiments/b`. Nothing
was run, no probe script included, so every statement below is from reading. The 16 new or changed
tests were read by name only. Line numbers are those of the changed files in the worktree.

This addendum supersedes two statements above: "no code change and no evidence re-run" (verdict and
required fix 1) and open check 4. Both evidence gates are now void, see E below.

### Verdict for the change

PASS_WITH_FIXES. The code does what the rule says, and I found no exception path that can still
produce a zero row. Four sentences of the registration do not yet state the code's rule; all four are
text edits in the span that is still open.

### A. Does the code do exactly this

- Any exception a run raises aborts, with no row: `run_with_restarts` (harness 456-467) has two
  handlers and both raise. `except Exception` (462-463) logs one ABORT line with the traceback
  (`_abort`, 429-441; `abort_line`, logic 774-777) and raises `EnvironmentAbort`. The old fallback
  that built a zero row after three exceptions is deleted. `append_row` is reached only when
  `run_with_restarts` returns (harness 759, 774). CONFIRMED.
- Precondition: `EnvironmentAbort` is raised in three places only, all before training: harness 350,
  358 and 227 (`backend_info`, called only at 351). It is logged as one PRECONDITION line
  (417-426; logic 780-785) and re-raised. `_ABORT_RE` (logic 771) needs the prefix `ABORT `, so the
  line is never counted. CONFIRMED.
- A returned row flagged nan or crash still restarts, same seed, at most twice in one start, and the
  last attempt's row is kept with `restarts` 2 and a score of 0 (harness 464-467; flags set at
  372-373 and 379-385). CONFIRMED.
- Three aborts: `abort_limit_problems` (logic 800-816) is called at every `--full` start (harness
  712) and refuses at a count of 3 or more. CONFIRMED.
- Nothing else changed in behaviour that I could find: the logic diff is additive apart from
  docstrings and `abort_kind` (a label), and the pilot now catches the wrapped exception (harness
  571, 621) where it caught `ImportError` directly. One new side effect: a failed pilot or M0 run
  now also writes an ABORT line to the restart log, with a pilot key, so it is never counted.

### B. Attempts to break it

| Attack | Result |
|---|---|
| An exception that still yields a zero row | Not found. `run_one` has one `try` (354-358) and it raises. Flags come only from numeric checks on a run that returned. |
| A run silently skipped or dropped | Not found. An abort writes no row, so the run is not in `done` (harness 752) and is repeated. A final nan or crash row is in `done`, as registered. |
| A partial row or truncated file from an abort | Not from an abort: it is raised before `append_row`. A write error inside `append_row` can still cut a record; the registered byte check handles that (logic `results_file_check`). |
| Two ABORT lines from one start | Not found. The first exception ends `full_batch`; the M0 loop breaks (harness 628). |
| A resume that resets the count | Not by the harness: the log is only ever opened for append (harness 402) and read whole at each start (407-408, 712). Deleting or editing the untracked log resets it; that is a process rule, not enforced. |
| A log line the regex misses | Not found. The ABORT line starts its own line (the timestamped prefix ends in a newline, harness 436-437), the error text is collapsed to one line with `str.split` (logic 776-777), and `seed=(-?\d+)` accepts the control seed -1. |
| Control versus planned run | Distinct: a control is `random`, seed -1, key 20000 + index (`_run_ident`, harness 411-414); no planned run shares any of the three. Pilot and M0 keys are outside both plans. |
| Operator stop counted | `KeyboardInterrupt` is not an `Exception`, so neither handler sees it: no line, no count (a test of that name exists, tests 1074-1083). A kill by PID raises nothing. One case is NOT settled by reading, see D. |

Two things the attacks did turn up, both fail closed (no row):

- A count can be missed. If the restart log cannot be written (`_log_restart`, harness 400-404),
  the write error replaces the abort: traceback, no ABORT line, no count.
- The check at harness 354-358 turns any exception raised inside it into a precondition, whatever
  it is. In practice that block is a dictionary lookup after the trainer has already imported
  jaxmarl (353), so I could not name a real error it would mislabel.

### C. Registration against the new code: mismatches

Agree: "Primary metric" (160-163), "Crashes" apart from M2 (182-187), "Aborts" apart from M3
(189-204), the count and what is excluded from it (209-213, 215-216), K1 (296-299), the pilot and
M0 sentences (250-252, 256-259), the `--full` refusal list (341-342), the console flags (177-178).

- M1 (the one that matters). Registration 213-215: the three-abort case "is settled by a dated
  amendment ... before any further run". The code has no way to be told that it was settled: logic
  800-816 with harness 712 refuses for as long as the three ABORT lines are in
  `_evidence/b0_restart_log.txt`. So after the amendment the only ways to start again are to edit
  or move the log by hand, or to change code, which voids the evidence and needs a new freeze. The
  text names neither, and it does not say what the amendment may decide. "The harness never scores
  such a run 0 and never skips it" (214-215) binds the harness only: a hand-written crash row would
  pass `validate_row` and `summarise`. The discretion the stricter rule removed from the code comes
  back at the amendment unless the text closes it.
- M2. Registration 184: "at most twice". The cap is per start: the attempt counter begins at 0 on
  every start (harness 456). A run with one or two logged failed attempts that is then aborted or
  stopped gets three fresh attempts on resume, and its row's `restarts` counts the last start only.
- M3. Registration 189-193 says any exception raised by a run exits "with a message naming the run
  and the exception" and is logged in one of two ways. An exception raised after the run returned,
  while its sidecar or row is written (harness 759 and 774 into 470-480 and 483-488, the invalid-row
  `ValueError` at 488 included), is not caught at 737: the batch ends with a traceback, no ABORT or
  PRECONDITION line, no count, and the run is repeated on resume without limit. The same holds for
  `SystemExit`. No row is written, so it fails closed, but the text does not describe it.
- M4. Registration 249-250, the reason for M0: "a crash that hit one method only would bias D". A
  memory failure is no longer a crash and is never scored. What it costs now is one of a run's
  three starts and, at three, a stopped batch.

### D. Does the registered analysis still work

Yes. K1 counts rows whose flag is not ok (logic 496, 545), and such rows now come only from a run
that returned; nothing in `summarise`, `decide`, `validate_row`, `k2_control_problem` or the C4
summary reads how a crash arose. The 2s3z control stop (harness 763-767) still applies to a control
that returns flag crash three times. One improvement falls out: a control that raises is now
repeated on resume, where before three exceptions wrote a crash row that could not be repeated.
The zero-row bias shown in section 3.1 above is closed for exceptions. It remains, as registered,
for a fault that corrupts numbers without raising (NaN parameters after three attempts).

Not settled by reading: Ctrl-C. Both trainers call a Python callback on every update through
`jax.experimental.io_callback` (ippo 450, mappo 612). If an interrupt lands while that callback
runs and jax hands it back as a runtime error, harness 462 would count an operator stop as an
abort, against registration 206-207. I do not know that jax does this. A stop by PID with the
default terminate signal raises nothing and is safe either way.

### E. Evidence

- Void as gates: `_evidence/b0_hook_validation.txt` (commit `bbba934`) and `_evidence/b0_pilot.txt`
  (commit `c96c182`). Stale but not gated: `b0_cpu_smoke.txt` and `b0_quick.txt` (both `bbba934`);
  only freeze step 2 asks for them again.
- The harness refuses in both states. While the change is uncommitted: `--pilot` at harness 558 and
  `--hook-validate` at 267 through the dirty-tree check, `--full` at 707. Once committed:
  `same_code` (525-528) fails for `bbba934` because `.py` files under `experiments/b` differ, so
  `hook_gate_problems` (531-536) stops `--pilot` and `freeze_problems` (698-699) stops `--full`;
  and a new hook file alone is not enough for `--full`, which also checks the pilot's commit (708).
  A new pilot moves the old file to `b0_pilot_prev_1.txt` (539-551).
- The registration no longer cites the old evidence as current: 361-372 call it void, step 3 is
  unticked (380-382), and the attempt 2 entry says "void for the freeze" (400-401). Nothing in the
  hashed span quotes a pilot number.
- Still citing it as current, outside the registration and unchanged in this worktree: `TODO.md`
  125-128 and 172-174, `PHASE_STATE.md` 64, 69-70 and 90-91, `experiments/README.md` 23.

### Required fixes (all text, in the open span of the registration)

1. Lines 213-216: say what the amendment may decide and the logged manual step that lets `--full`
   start again (for example: the cause is fixed outside `experiments/b` code, the restart log is
   moved to `_evidence/b0_restart_log_prev_<n>.txt` and named in the amendment, the run is repeated
   with its registered seed); say that a cause needing a code change ends the batch and needs a new
   freeze; say whether an amendment may ever write a row by hand (the strict reading is no).
2. Line 184: "at most twice per start", plus one sentence that a run interrupted by an abort or a
   stop begins again at attempt 0 on resume and that the restart log keeps every attempt.
3. Lines 189-193: add the third case, an error while a finished run's sidecar or row is written:
   no complete row, a traceback, no log line, not counted, the run repeated on resume.
4. Lines 249-250: replace "a crash that hit one method only would bias D" with the present reason
   (a memory failure aborts the batch and uses one of the run's three starts).

Also, not in the registration: bring `TODO.md`, `PHASE_STATE.md` and `experiments/README.md` (lines
in E) in line with the void evidence in the same commit.

### Needs a run to settle

- `--hook-validate`, `--cpu-smoke` and `--quick` on CPU in the WSL venv, then the GPU pilot, all at
  the commit that holds this change.
- The changed tests: I did not run them.
- Ctrl-C during training (D): one interrupt during a CPU smoke run would show whether it surfaces
  as `KeyboardInterrupt`. Until then, stop the batch by PID.
- N4 above now costs more: an out-of-memory error on the first 27m_vs_30m run would use one of that
  run's three starts. Worth knowing before the batch, or run `--full` with headroom above the probed
  fraction.

### Grade for the change

MOVED. The stricter rule is implemented as described and closes the zero-row path this report found;
the re-check changes the registered text in four places, one of which (the amendment with no exit)
decides how a blocked batch may continue.
