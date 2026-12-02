# Adversary report: B0 (pre-freeze re-check of the fixes)

## Role

Falsify only. Nothing was fixed, tuned or rescued. No pilot and no training run has happened; this
tests the harness and the draft registration before the pilot and the freeze. The GPU, WSL, the
network and StarCraft II were not touched. `--full`, `--pilot`, `--cpu-smoke`, `--hook-validate` and
`--quick` were not run (the last needs a WSL-only library).

## Sources verified first-hand

Opened 2026-12-01:

- `CLAUDE.md` (gates 1 to 11), `experiments/b/b0_smax_ippo_vs_mappo.md` (264 lines),
  `experiments/b/b0_logic.py` (721 lines), `experiments/b/b0_smax_ippo_vs_mappo.py` (665 lines),
  `tests/test_b0_logic.py` (715 lines), `experiments/b/_b0_smax_ippo_vs_mappo_preRun_adversary.md`
- `experiments/b/vendor/jaxmarl_3f4f3d3/README.md`, both `.orig.yaml`, and `diff` of each trainer
  against its `.orig.py`; the upstream `_env_step` bodies and `SMAXWorldStateWrapper`
  (`mappo_rnn_smax.py` lines 26-78)
- `experiments/b/_evidence/b0_quick.txt`, `b0_cpu_smoke.txt`, `b0_hook_validation.txt`
- `notes/reviews/harness_review_2026-12-01.md` (headings and fix tables only, treated as claims)
- Cached sources (`pipeline/research/run.py show <doc_id> --find ...`): arxiv:2311.10090,
  arxiv:2103.01955, arxiv:2108.13264, arxiv:2209.10485, arxiv:2011.09533, arxiv:2312.08463;
  `docs/research/smac-testbeds.md`, `docs/research/marl-evaluation.md`
- Ran: `--registration-hash` (printed `4ad569c0...3d06`), `--env-hash` on Windows (printed
  `acbab397...13c6`; this is not the WSL value and means nothing for the freeze);
  `uv run pytest -q tests/test_b0_logic.py -p no:cacheprovider` (67 passed); three scratch scripts in the
  session scratchpad (statistics, gate attacks, resume attacks), none in the repo. Git state read only
  (`git log`, `git diff --stat`, `sha256sum`, `git check-ignore`).

## Overall verdict

PASS_WITH_FIXES

The statistics, the run plan, the key separation and the trainer edits all held under attack, and 8 of
the 10 earlier fixes are applied. But the pilot gate checks structure, not content (a fake pilot file
passes), the registered "hook validation before P0" is not done by `--pilot` and is not seen by the
freeze gate, the CPU smoke evidence predates the current hook, NaN runs are not restarted although the
registration says they are, and `summarise` accepts rows that `validate_row` rejects. None of these
changes a number the harness computes today; all are fixable in a few lines before the pilot or the
freeze.

## Status of the 10 pre-run fixes

| # | Fix | Status | Evidence and attempt to defeat |
|---|---|---|---|
| 1 | Hook known-positive and P0 fail-closed | PARTLY | `hook_validate` (b0.py 557-598) and `_evidence/b0_hook_validation.txt` (hook wins 42 = state wins 42, 1024 episodes, 3m, commit f92a1ca; trainers unchanged since, same sha256). P0 check at b0.py 445-448 sets `flag=hook_mismatch`, which `pilot_problems` (b0_logic.py 641-643) refuses. Defeated in three ways: (a) `--pilot` never runs hook validation and the freeze gate never reads that file, although registration lines 224-225 say `--pilot` is "hook validation, P0 and C3"; (b) the validation uses `policy_fn`, so the trained-network branch (`network.apply(params...)`) is not exercised and both trainers print identical numbers; (c) `hook_problem(0.5, float('nan'))` returned `None` (I ran it), so a NaN training win rate passes the check, as does 0.0 vs 0.0. |
| 2 | Win, loss, draw, timeout counts, columns | APPLIED | Hook returns the counts (trainer diff), `RESULT_COLUMNS` b0_logic.py 63-70, `validate_row` 279-289 checks sums and win_rate = wins / episodes; registration 137-140 states win = reward reaches 1.0, draws and timeouts non-wins. Tried: counts off by one, crash row with counts; all rejected in `test_validate_row`. Weakness: `summarise` never calls `validate_row` (see check 4). |
| 3 | C4 replaced by something implementable | APPLIED | Sidecars for 3m, 5m_vs_6m, 27m_vs_30m (b0_logic.py 58, 693-708; b0.py 378-388); K3 restated as unmeasured (registration 210-211); the boundary proxy is labelled a proxy (195-196). No code turns the sidecars into the registered "mix of wins by margin" report (see check 2). |
| 4 | No per-run win rate on the console | APPLIED | b0.py 521 and 537 print index and flag only; summary printed once after the loop (538). C1-first order is in registration 166. Pilot prints win rates (b0.py 450-458); the pilot is not analysis. |
| 5 | Harden the freeze gate | PARTLY | Edited trainers pinned (`EDITED_SHA256`, b0_logic.py 51-54; `test_pinned_trainer_hashes_catch_any_edit`), format-checked frozen values (466-472), results from another freeze commit refused (588-591), git ancestry and clean tree (556-585). Defeated: a pilot file of four identical `P0 flag=ok commit=<hex>` lines plus `C3 flag=ok commit=<hex> repeats=exactly` returned `[]` from `freeze_problems` (my gate.py), with no method, seed, scenario, key, backend or win rate. `confirmed 2026-99-99` and `wall-clock 0` also passed. |
| 6 | Fail closed on environment errors | APPLIED | `EnvironmentAbort(Exception)` (b0.py 169-172) is not a `RuntimeError`; `run_with_restarts` catches only `(RuntimeError, ArithmeticError)` (358); backend asserted gpu (205-208); `mem_fraction`, optax, distrax, numpy, trainer and config hashes are columns (b0_logic.py 66-69). Residual: `jax.errors.JaxRuntimeError` (OOM, device lost) is a `RuntimeError`, so a resource failure becomes a crash row scoring 0 (finding R7). Whether `jax.default_backend()` returns the string `gpu` on jax 0.12.1 is unverified here; if it returns `cuda` the pilot aborts at its first run (fails closed). |
| 7 | Effect size, margin, equivalence reading | APPLIED | `mean_difference`, `boot_mean_difference`, `effect_reading` (b0_logic.py 201-226) match registration 59-71; 2-point/42 per cent statement at registration 62-65 traces to the earlier report line 106. Boundaries tested in check 3. |
| 8 | Confounds, de Witt, Rutherford qualifier, gate 6 wording | APPLIED | Registration 33-51 (hyperparameters, critic and optimiser, JaxMARL's MAPPO not Yu's, heterogeneous scenarios, 9,994,240 steps, shared seeds, `PRNGKey(seed)`, de Witt, "some similarity"), 133-136 (in-distribution). Not disclosed: the bootstrap treats paired same-seed runs as independent (conservative). |
| 9 | CI tolerance and K2 | APPLIED | `CI_TOL = 0.003` (b0.py 56). The old evidence (b0_quick.txt) shows maximum interval difference 0.0022, so headroom is 0.0008; that evidence is from commit 2e38739 and is not re-run at HEAD. K2 is now 2s3z only and the registration calls C1 a floor check (183-185); no scripted baseline (see gate 8). |
| 10 | Wall-clock estimate and resume rule | APPLIED | `batch_estimate` (b0_logic.py 659-667), ESTIMATE line (b0.py 473-476), registration 97-98 and 169-171, `resume_problems`. The estimate is 2s3z only and says so. |

Count: 8 applied, 2 partly, 0 not applied.

## Registration against code

Matches, checked line by line: scenarios and order (b0_logic.py 16-20 against registration 119-121);
seeds 0-9, pilot 100/101, eval keys 10000 + index (verified 10000..10279, tested), C1 keys 20000 + index,
pilot keys 30000+; 1,024 episodes (27); bootstrap reps 10,000, seed 7, percentile 2.5 and 97.5 (28-30,
183-185); H1 "interval excludes 0.5" is `not (lo <= 0.5 <= hi)` (summarise 396); margin 0.05; the three
readings; `decide` and "What the result decides" (pipeline fit = K1 and K2 clear and both means above
the 2s3z floor, trainer by sign of D only on a meaningful difference, IPPO otherwise, none if not fit);
K1 > 5 per cent (> 14 of 280); K2 on 2s3z at or below floor; stop after C1 when the 2s3z control measured
nothing, fresh run and resume (b0.py 524-528, tested with a mocked batch); stopping and resume order;
frozen-value regexes against the draft's wording (all four fields found, `TBD-AT-FREEZE` x5); the hash
span (first `## ` to `## Post-freeze record`); result columns (registration 236-240 against
`RESULT_COLUMNS`, plus an extra `episodes` column).

Where the code does something the registration does not say, or the registration promises what the code
does not do:

1. `--pilot` does not run hook validation (registration 224-225, 180-182). It is a separate mode that needs
   `JAX_PLATFORMS=cpu`, so it cannot run inside a GPU pilot. The freeze gate never reads
   `b0_hook_validation.txt`. `--hook-validate` and `--cpu-smoke` are not in the Modes list.
2. NaN parameters are flagged and never restarted (b0.py 323-324). Registration 149-150, 206-207 say a run
   that produces NaN "after its restarts" scores 0 and K1 counts NaN "after up to 2 restarts". An
   inconsistent hook count is also flagged `crash` with `restarts=0` (330-331).
3. Performance profiles (registration 156) have no code anywhere (`rg "profile"` in `experiments/b/*.py`
   found nothing). The C4 "mix of wins by margin" report (192-194) has no code either; only the sidecars
   are written. Both would be written after the data is seen.
4. "Kill criteria (any one ends the experiment)" (204): K1 is computed only after all 280 runs
   (`summarise`); nothing stops the batch when more than 14 runs have failed.
5. "Null result plan" (213-217) says to bank a null "as the calibrated SMAX baseline" with no condition on
   pipeline fit, while "What the result decides" (78-81) says nothing is chosen if the pipeline is not fit.
6. Registration 80-84 uses Rutherford's "below 50 per cent is a failure to learn". The source sentence
   (cache `[33]`, p. 16) is about copying the heuristic; in outnumbered scenarios (5m_vs_6m, 10m_vs_11m,
   27m_vs_30m, 3s_vs_5z, 6h_vs_8z, 3s5z_vs_3s6z) copying it cannot give 50 per cent. The list is
   descriptive, but its stated reading is wrong for 6 of 14 scenarios.
7. "same commit" for resume (170): the code means the same freeze commit with no non-document change under
   `experiments/b` since; `head_commit` may differ. Acceptable, but not what the text says.
8. Registration 159-160 says the harness abstains if the bootstrap disagrees with `rliable`; that happens
   only in `--quick`. `--full` does not check that `--quick` passed at this commit, and `b0_quick.txt`
   carries no commit.
9. A scenario missing from the installed package (122) aborts with a traceback from `run_one` (during C1,
   before any training run), not the registered "abstain" message. Fail-closed, wording only.
10. `restarts` and a "nan" flag appear on the console where the registration says "ok or crash".

## Statistics

Own numpy (scratchpad `stat.py`, loops, no harness functions), 4 x 3 synthetic matrix with ties:
PoI 0.302083 (own and `b0_logic.prob_improvement`), D -0.158333 (both), IQM 0.366667 (both; cut
`floor(0.25 n)` as scipy). 10 x 14 IQM 0.432388 both. Own loop bootstrap (2,000 resamples, seed 3,
runs resampled within each scenario, X and Y independently) gave PoI [0.630, 0.754] and D [0.0747, 0.139];
`boot_prob_improvement` / `boot_mean_difference` (2,000 resamples, seed 7) gave [0.627, 0.750] and
[0.0751, 0.1367]. Different seeds, so the gap is Monte Carlo noise. `_resample` indexes
`scores[idx, arange(s)]`, which is within-scenario; `_ci` is a plain percentile interval. Tie handling is
half credit (`gt + 0.5 eq`). The PoI and D bootstraps use the same seed, hence the same resamples.

Boundaries (b0_logic.py 218-226 and 333-350), all run:

- D interval [0.05, 0.2] with H1: `small_or_uncertain` (touching the margin is not "wholly outside");
  [0.0500001, 0.2]: `meaningful_difference`; [-0.2, -0.05]: `small_or_uncertain`.
- [-0.05, 0.05]: `practically_equivalent` regardless of H1 (touching counts as inside);
  [-0.05, 0.0500001] with H1 false: `small_or_uncertain`.
- D exactly 0 with `meaningful_difference` (unreachable in practice): `pipeline_fit True`,
  `default_trainer None`. PoI exactly 0.5 with D > 0: `poi_favours None`, `directions_agree False`,
  trainer IPPO for a non-meaningful reading.
- Both methods exactly at the 2s3z random floor: `K2_triggered True`, `pipeline_fit False`, trainer None.

The registration does not state the endpoint convention ("wholly outside [-0.05, 0.05]"); the code's
choice is the closed-interval reading and is consistent. No finding beyond that.

## Attacks on the gates

- Freeze gate on the real registration (gate.py): after replacing the five placeholders and the title,
  `freeze_problems` returns `[]` with a fake pilot file; so `--full` can start when the registered text
  is complete, and the freeze flow in the registration works. An edit to the span without re-hashing is
  refused ("edited after the freeze"); an edit plus a re-paste of the hash passes. The hash lives in the
  file it protects and is not anchored in git (the freeze commit predates it), so a post-freeze edit with
  a new hash is invisible. The title line and the "Status:" paragraph are outside the hash (a status
  edit left the hash unchanged); this is stated in the registration and tested.
- Pilot gate: structure only (see fix 5). `pilot_problems` counts four `P0` and one `C3` line with
  `flag=ok`, a 40-hex commit and one commit; it does not check that the lines are the plan's, that
  `backend=gpu`, that the driver equals the frozen one, or that the frozen wall-clock equals the
  pilot's estimate.
- Frozen values: commit and environment hash are verified against git and the live environment
  (`full`, b0.py 501-504); the GPU confirmation date and the pilot wall-clock are format-checked only
  (harness review H12 fixed only the environment hash).
- Resume (scratchpad `resume.py`): a duplicated row raises in `score_matrix` only after the batch ends
  (`summarise`), not at resume; an extra row with seed 10 is ignored by the matrix but counted in the K1
  share; a row with `win_rate=5.0` and `evaluation_key=1` was accepted by `summarise` while
  `validate_row` returns three errors. `read_rows` and `summarise` never validate. The `commit` column is
  always the freeze commit (`commit=frozen`), so `resume_problems` only catches a file from a different
  freeze, not a different `head_commit` (allowed by design).
- K2 control stop: correct, tested with a mock (`test_full_stops_before_training_when_the_2s3z_control_failed`).
  Crash rows for C1 are in `done`, so a resume never retries them; the message says a new freeze is needed.
- `summarise` on a partial file raises `ValueError` (missing cell), so no headline from a partial batch.
  A file with 280 rows but a missing C1 2s3z row also raises, after all training; the early stop covers
  the normal path.
- Vendored files (`check_vendor`): the sha256 of all seven vendor files match their pins today
  (`sha256sum`); `.gitattributes` keeps `experiments/b/vendor/**` as `-text`, so a WSL checkout is
  byte-identical. Extra files in the vendor directory are ignored but not loaded.
- Dirty tree: `dirty_problems` does not ignore `.md` while `tree_problems` does, so an uncommitted
  adversary report under `experiments/b` (including this one) blocks `--pilot` and `--full` until
  committed. Conservative, not a hole.
- Printing and re-running: `--full` prints only index and flag (b0.py 521, 537). Nothing stops someone
  from reading the CSV between runs, and deleting the CSV makes `--full` retrain and re-evaluate the
  same evaluation keys: "touched once" (registration 132) is a process rule, not enforced.
- Pilot hook check reads `stub.win_rates[-1]`, filled by an unordered `io_callback` (trainer line 432,
  `jax.experimental.io_callback`). `block_until_ready(params)` does not guarantee the last callback has
  run, so the "last" training win rate may lag by an update. At the 0.15 tolerance this is noise, not a
  hole.

## Vendored trainers

`diff` of both edited trainers against their `.orig.py`: IPPO changes line 467-468 (adds
`"final_params": runner_state[0][0].params` to the return) and appends `make_evaluate` (lines 471-576);
MAPPO changes line 629-630 (`runner_state[0][0][0].params`, the actor) and appends `make_evaluate`
(633-738). No change to hyperparameters, network, loss, wrapper stack or the training loop. Seeding is not
in the trainers at all: the harness calls `jax.jit(make_train(cfg))(PRNGKey(seed))` (b0.py 320) instead of
upstream `main()` (`split(PRNGKey(SEED), NUM_SEEDS)` and `vmap`, trainer lines 594-596), which the
registration discloses (44). Configs are the `.orig.yaml` files; the harness overrides `MAP_NAME`, `SEED`,
`WANDB_MODE`, `NUM_SEEDS` only (b0.py 313-316). The hook samples from the policy with the availability
mask as training does, and the MAPPO evaluation env omits `SMAXWorldStateWrapper`, which adds only a
`world_state` key (lines 40-48), so actor observations are unchanged. All edits are within what the
registration discloses. Not shown: that `network.apply` on real trained parameters gives a plausible win
rate at the current hook (the only evidence, `b0_cpu_smoke.txt`, is from commit 1325452: its rows have no
count columns, so it predates the current `make_evaluate`).

## Discipline gates

- Gate 3 (stopping rule): fixed N and order are coded. K1 is judged only at the end; the interim-look
  rule is console-only (see attacks).
- Gate 4 (CI, draws, crashes): Wilson is not needed (bootstrap over runs). Draws, timeouts and crashes are
  counted. Violation path: NaN not restarted (R3) and resource errors scored as 0 (R7) change what "a
  crash" means.
- Gate 5 (seeds and versions): recorded per row. Packages are covered by the environment hash;
  `PRNGKey(seed)` shared across methods is disclosed.
- Gate 6 (held-out): met for seeds only, stated (registration 133-136). Touched-once not enforced.
- Gate 7 (count tries): two configurations, one primary comparison; fine.
- Gate 8 (baselines): only a random floor. No scripted or heuristic-copy baseline; the registration
  calls it a floor check. NON-BLOCKING for a calibration experiment, but B0 cannot say "strong".
- Gate 10 (fail closed): scenario, import and backend problems abort (good). Resource `RuntimeError`s
  become zero-scored crash rows (R7).
- Gate 11: this report is the re-check; the pre-run report's fixes are 8 applied, 2 partly.

## Tests

Ran: 67 passed. Weak or missing for the gates above:

- `pilot()` with a hook mismatch is untested: `_mock_pilot` always has eval 0.5 and train 0.5, and
  `hook_mismatch` appears only in a text fixture. A NaN training win rate is untested and passes.
- `full()` is tested only with `freeze_problems`, `frozen_value`, `env_problem`, `code_problems` and
  `run_with_restarts` all mocked, so the order of the real gates is not exercised; no test asserts the
  console shows no win rate.
- No test of `effect_reading` when an interval end equals exactly 0.05 or -0.05 with H1 true.
- No test that `summarise` or `read_rows` rejects an invalid row, a duplicate, or an extra seed on resume.
- `test_draft_prereg_refuses_today` is conditional on the title and becomes vacuous after the freeze.
- `test_registered_effect_size_and_reading` ends with `reading in (two values)`, which cannot fail
  informatively.
- Pilot fixtures contain only `method`, `scenario`, `seed`, `key`, `flag`, `commit` and `repeats`, which
  is exactly why a fake pilot passes.

## Citation spot-check

Five cited claims re-read in the cached source text; confabulation catches: 0.

1. Yu et al. 2021 "strong performance in the vast majority of SMAC maps ... at least as well as QMix in
   most maps ... highly similar": found verbatim in arxiv:2103.01955 (`show --find "as well as QMix"`,
   `--find "highly similar"`). Registration 46-48 is a fair compression. (A first search for "vast
   majority" hit a different, death-mask sentence; the quoted one is in the next paragraph.)
2. de Witt et al. 2020 "IPPO substantially outperforms MAPPO on a variety of hard SMAC maps": verbatim in
   arxiv:2011.09533 (`--find "substantially outperforms"`).
3. Rutherford et al. 2023 "SMAX and SMAC are different environments ... However, we demonstrate some
   similarity": verbatim in arxiv:2311.10090 (`--find "different environments"`); registration 49-51 keeps
   the qualifier. The "50 per cent always achievable" sentence is verbatim (`--find "failure to learn"`),
   but its scope is the issue in "Registration against code" item 6.
4. Agarwal et al. 2021 PoI "how likely it is for X to outperform Y on a randomly selected task":
   verbatim in arxiv:2108.13264 (`--find "randomly selected task"`).
5. Gorsane et al. 2022 R = 10 default and Singh et al. 2023 "subset of the scenarios ... misleading
   aggregate performance (Gorsane et al. 2022)": both verbatim (arxiv:2209.10485 text with
   "Number of independent training runs, R = 10"; arxiv:2312.08463 `--find "misleading"`).

All cache commands ran. `docs/research/smac-testbeds.md` line 167 and `marl-evaluation.md` line 76 agree
with the cached text.

## Required fixes

R1. BLOCKS PILOT. Re-run `--cpu-smoke`, `--hook-validate` (CPU, WSL) and `--quick` at the commit that
    will run the pilot, and commit the output to `_evidence/` with the commit printed in each file.
    The current smoke evidence predates the rewritten `make_evaluate`, and `b0_quick.txt` has no commit.
R2. BLOCKS FREEZE. Make the registered "hook validation before P0" real: either have `--pilot` refuse
    unless `_evidence/b0_hook_validation.txt` says `overall: PASS` at the pilot's code state, and have
    `freeze_problems` check the same, or amend Modes (registration 224-225) to say it is a separate CPU
    step the gate verifies. List `--hook-validate` and `--cpu-smoke` in Modes.
R3. BLOCKS FREEZE. Restart NaN runs and inconsistent-hook runs with the same seed up to twice and log them,
    or change registration 149-150 and 206-207 to say NaN is scored 0 without restart. Make `hook_problem`
    return a problem for a NaN win rate on either side.
R4. BLOCKS FREEZE. Make `pilot_problems` check content: the four `P0` lines equal the plan (method, seed,
    key, scenario 2s3z), `C3` equals the first P0 run, `backend=gpu`, a win-rate field present, and
    `driver` equal to the frozen driver; cross-check the frozen "Pilot wall-clock per run" against the
    ESTIMATE line, and require a real calendar date for the GPU confirmation.
R5. BLOCKS FREEZE. Call `validate_row` on every row of the results file at the start of `--full` and in
    `summarise`; reject duplicates, unknown seeds, rows whose key does not match the plan, and a missing
    `commit` column before any run starts.
R6. BLOCKS FREEZE. Registration edits (all inside the hashed span): make the Null result plan conditional
    on pipeline fit; restate K1 as "judged after the batch" (or add an early stop); say the below-0.5 list
    is a failure-to-learn reading only for scenarios where copying the heuristic can reach 50 per cent,
    and not for the six outnumbered ones; state the endpoint convention for the margin; say resume means
    the same freeze commit.
R7. BLOCKS FREEZE. Resource errors (OOM, device lost, `RESOURCE_EXHAUSTED`) must abort the batch, not
    become zero-scored crash rows; and the pilot must run, or a CPU-free memory check must cover, the
    largest scenario (27m_vs_30m, smacv2_20_units) for both methods at the chosen memory fraction, since
    MAPPO's world-state critic is larger and an asymmetric crash would bias D.
R8. BLOCKS FREEZE. Either write and pin (hash) the analysis for performance profiles and the C4 mix
    before the freeze, or delete them from the registration. Save the `summarise` output to a tracked
    file under `_evidence/` when the batch ends.
R9. NON-BLOCKING. Anchor the registration hash in git (for example record it in the freeze commit message
    or a tag and have `--full` compare the span at that commit); add a lock or marker so `--full`
    refuses to retrain after a completed batch whose CSV was deleted.
R10. NON-BLOCKING. Add the missing tests listed above (pilot hook mismatch, NaN, exact boundaries,
    row validation on resume, unmocked `full()` gate order, no win rate printed).
R11. NON-BLOCKING. Verify on the pilot that `jax.default_backend()` returns the string the check expects
    (`gpu`); if it does not, the harness aborts at the first run, which is safe. Use `jax.effects_barrier()`
    before reading the last training win rate. Commit this report before running the pilot, because an
    untracked `.md` under `experiments/b` makes `dirty_problems` refuse.
R12. NON-BLOCKING. State in the registration that the bootstrap treats same-seed IPPO and MAPPO runs as
    independent; consider a heuristic-copy baseline for gate 8 in a later experiment.

Not checked, and why: the installed jaxmarl 0.2.0 scenario list and `jax.default_backend()` behaviour
(WSL only, forbidden); a live `--quick` against `rliable` at HEAD (WSL only); the GPU path of any mode.

## Grade

MOVED. The re-check found a gate that passes fabricated pilot evidence, a registered step (hook
validation) that the code neither runs nor enforces, a NaN accounting rule the code does not follow, a
summary that accepts invalid rows, and registration wording that contradicts itself. These change the
harness and the registered text before the pilot. The numbers it checked (PoI, D, IQM, tie handling,
within-scenario resampling, boundary readings, trainer diffs, five citations) held.
