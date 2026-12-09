# B0: smax_ippo_vs_mappo. PRE-REGISTRATION (FROZEN 2026-12-04)

Status: FROZEN 2026-12-04, at commit `e26fa8d`. Drafted 2026-12-01; revised 2026-12-01 after the pre-run adversary pass
([_b0_smax_ippo_vs_mappo_preRun_adversary.md](_b0_smax_ippo_vs_mappo_preRun_adversary.md)); revised 2026-12-04 after the pre-freeze adversary pass
([_b0_smax_ippo_vs_mappo_preRun_prefreeze_adversary.md](_b0_smax_ippo_vs_mappo_preRun_prefreeze_adversary.md)):
the crash and abort rule was tightened. A calibration experiment for track B: it checks that our SMAX
pipeline trains, evaluates and reports learned policies to the registered standard before any new
method is tried. Frozen before any evaluation-seed training run: changes from here on are dated
amendments under "Post-freeze record" only. The batch (`--full`) runs only after Owen's go-ahead
on the GPU.

Registration sha256: f00f8b295fef8e9642a2b65dd3f20eeaaf088e6ac2c883b17af5992a6757d3c5

## Frozen values

- Commit at freeze: e26fa8de0ca0e32c4ad80b535210bf4742ce2921
- JaxMARL baselines source: github.com/FLAIROx/JaxMARL at commit
  3f4f3d3fc5de08cf179b6dae7db68d40abe85b5f (`baselines/IPPO/ippo_rnn_smax.py` with
  `config/ippo_rnn_smax.yaml`; `baselines/MAPPO/mappo_rnn_smax.py` with
  `config/mappo_homogenous_rnn_smax.yaml`)
- Python packages (WSL venv `~/venvs/marl`): jax and jaxlib 0.12.1, jaxmarl 0.2.0, flax 0.12.12;
  plus rliable, distrax, hydra-core, omegaconf, wandb, and pandas pinned at 2.3.3 (rliable's
  dependency arch does not import on pandas 3); environment hash (printed by `--env-hash`: sha256
  of the sorted `name==version` list of every installed distribution) 6b7cf9e6ccc41cbf3bc36e26943d76e902783ae8b29c34233ef38470edd96a59
- GPU and driver: NVIDIA GeForce RTX 5090, driver 621.14 (WSL 2); confirmed 2026-12-04
- Pilot wall-clock per run (from P0): 341.2s

## Question

On all 14 SMAX scenarios against the heuristic enemy, at a budget of 10 million environment steps and
with each method's JaxMARL reference config unchanged, does MAPPO reach a different final win rate
from IPPO? Inference is over these 14 scenarios and this enemy only.

This compares the two JaxMARL reference implementations as shipped, not the algorithms in isolation.
Known differences, all disclosed in the report's first paragraph:

- Hyperparameters: learning rate 0.004 vs 0.002, clip epsilon 0.05 vs 0.2, entropy coefficient 0.01
  vs 0.0.
- Critic: IPPO's critic sees each agent's observation; MAPPO's critic sees a world state with agent
  ids, and MAPPO has a separate critic optimiser.
- JaxMARL's MAPPO is its own implementation and is not the Yu et al. 2021 code.
- Some scenarios mix unit types (heterogeneous) while MAPPO's config is the "homogenous" one.
- Budget: with 128 environments x 128 steps per update, 1e7 rounds down to 610 updates, i.e.
  9,994,240 steps per run.
- Seeds: both methods use the same training seeds 0 to 9, and our harness seeds each run with
  `PRNGKey(seed)` directly in place of the upstream `main()` path that vmaps over split keys.

Prior evidence (assume known), from [smac-testbeds](../../docs/research/smac-testbeds.md): on SMAC,
Yu et al. 2021 report that IPPO and MAPPO both reach strong performance on most maps and at least
match QMIX, while de Witt et al. 2020 report that IPPO substantially outperforms MAPPO on a variety of
hard SMAC maps. Rutherford et al. 2023 state that SMAX and SMAC are different environments with
different opponent policies and dynamics (our research page records only "some similarity" between
them as measured), so neither SMAC result transfers by default. We expect no large difference.

## Hypothesis

Primary quantity: the average probability of improvement P(MAPPO > IPPO) across the 14 scenarios
(Agarwal et al. 2021), with a 95 per cent stratified bootstrap interval over runs within scenario
([marl-evaluation](../../docs/research/marl-evaluation.md)).

- H1 (two-sided): the interval excludes 0.5. Above 0.5 favours MAPPO, below favours IPPO.
- H0: the interval contains 0.5.

Effect size, registered with the test because the test alone is too sensitive to be read as
importance: the adversary pass found that at this design a 2 point shift in win rate already rejects
H0 about 42 per cent of the time. So every result is also read through D, the mean over scenarios of
(MAPPO mean win rate minus IPPO mean win rate), with a 95 per cent stratified bootstrap interval.
Our own practical margin (not taken from a source) is 0.05, i.e. 5 points of win rate:

- Meaningful difference: H1 holds and the interval for D lies wholly outside [-0.05, 0.05].
- Practically equivalent: the interval for D lies wholly inside [-0.05, 0.05], whatever the PoI test
  says.
- Otherwise: a small or uncertain difference, reported as such.

Endpoint convention: "wholly inside [-0.05, 0.05]" includes the endpoints; "wholly outside" means
strictly beyond them. An interval that touches an endpoint from outside (a lower end of exactly
0.05, or an upper end of exactly -0.05) is therefore small or uncertain.

## What the result decides

B0 decides two things for track B and nothing about the full-game bot's macro (production,
attack timing), which SMAX does not contain.

1. Whether our SMAX pipeline is fit to judge a new method. It is if K1 and K2 stay clear and
   both methods' mean win rates on 2s3z are above the random floor. If not, no new method is
   tried on SMAX until the cause is found, and no trainer is chosen under point 2. Scenarios
   where a method's mean win rate is below 0.5 are listed beside this verdict. Rutherford et al.
   2023 state that 50 per cent is in principle always achievable against the SMAX heuristic
   (by copying it) and anything below it is a failure to learn
   ([smac-testbeds](../../docs/research/smac-testbeds.md)). That reading applies only to the
   eight scenarios where both sides field the same force: 3m, 2s3z, 25m, 3s5z, 8m and the three
   smacv2 scenarios (taking smacv2 as symmetric in expectation, which is our reading). For the
   six outnumbered scenarios (5m_vs_6m, 10m_vs_11m, 27m_vs_30m, 3s5z_vs_3s6z, 3s_vs_5z, 6h_vs_8z)
   copying the heuristic does not give 50 per cent, so the list is shown for them without that
   reading. The list is descriptive.
2. Which reference trainer later SMAX experiments start from, only once point 1 holds:
   - Meaningful difference: the method with the higher mean win rate, that is the sign of D, is
     the default baseline. The baseline is chosen on expected win rate, so D decides and the
     probability of improvement does not. The two can point in opposite directions (a method
     can win most pairings and still be worse on average); when they do, the report's first
     paragraph says so and gives both numbers.
   - Practically equivalent: IPPO is the default, as the simpler of the two (no world-state
     critic, one optimiser). No further IPPO against MAPPO comparison is run on SMAX.
   - Small or uncertain: IPPO is the default for the same reason, and the result is recorded as
     not separating the two at this design. The registered follow-up (both methods on a shared
     config) is run only if a later experiment needs the answer.

The 280-run batch is run only after Owen has seen the pilot's wall-clock estimate and accepted
it.

## Methods under test

- IPPO: `ippo_rnn_smax.py` with `ippo_rnn_smax.yaml`, every hyperparameter as in the source commit
  except `MAP_NAME`, `SEED`, `NUM_SEEDS` and the evaluation hook below.
- MAPPO: `mappo_rnn_smax.py` with `mappo_homogenous_rnn_smax.yaml`, the same rule.
- Both: `TOTAL_TIMESTEPS` 1e7, `NUM_ENVS` 128, `NUM_STEPS` 128, env `HeuristicEnemySMAX` with
  `see_enemy_actions: True`, `walls_cause_death: True`, `attack_mode: closest`, WandB disabled.
  The last training-time win rate is written to the results file (`train_win_rate_last`) for
  reference and for the P0 hook check only; it is not the result.
- Baseline control: a policy choosing uniformly among each agent's available actions (C1).
- Configurations tried: 2 (no tuning, before or after).

The two trainer files are vendored into `experiments/b/vendor/jaxmarl_3f4f3d3/` with their licence
(Apache-2.0), the source commit and the sha256 of each upstream file; both log the same
`returned_won_episode` metric. The only edits are the evaluation hook and returning the final
parameters; the edited files' sha256 are pinned in the harness, and the diff is shown in the dossier.

## Task pool

All 14 SMAX scenarios in jaxmarl 0.2.0 `MAP_NAME_TO_SCENARIO`: 3m, 2s3z, 25m, 3s5z, 8m, 5m_vs_6m,
10m_vs_11m, 27m_vs_30m, 3s5z_vs_3s6z, 3s_vs_5z, 6h_vs_8z, smacv2_5_units, smacv2_10_units,
smacv2_20_units. All are used because a chosen subset of scenarios can make an aggregate misleading
(Singh et al. 2023, citing Gorsane et al. 2022). No scenario is added or removed after the first run.
If a scenario name is missing from the installed package, the harness abstains (gate 10).

## Runs, seeds and evaluation

- Runs: 2 methods x 14 scenarios x 10 training seeds = 280 runs, 10 seeds per cell as in the
  Gorsane et al. 2022 protocol default.
- Training seeds: 0 to 9. Pilot seeds (P0): 100 and 101. Evaluation keys: 10000 + run index, used only
  for the final evaluation. Random-policy keys (C1): 20000 + scenario index. Pilot evaluation keys:
  30000 and up. Memory-probe (M0) keys: 40000 to 40003. The ranges never overlap.
- Final evaluation: after training, each run's final parameters play 1024 episodes against the
  heuristic enemy with the run's evaluation key, sampling actions from the policy as in training. The
  evaluation set is touched once. Gate 6 is met for seeds only: the evaluation uses the same scenarios
  and the same enemy as training (in-distribution), so the result says nothing about new maps or new
  opponents.
- Outcomes per episode, from the hook: win (the env's `returned_won_episode`, which JaxMARL sets when
  the episode reward reaches 1.0), loss, draw (simultaneous elimination) or timeout. Only wins count;
  draws and timeouts are non-wins. All four counts and the mean episode length are written per run
  (gate 4).
- Runs execute one at a time (seeds of one cell may be vectorised inside one process), with
  `XLA_PYTHON_CLIENT_PREALLOCATE=false` and a GPU memory fraction given on the command line and
  recorded per run (it limits memory, not results), and only when Owen says the GPU is free; the
  harness's game modes require an explicit `--gpu-free-confirmed` flag and abort if JAX's backend is
  not the GPU.

## Primary metric

Per run: final evaluation win rate (higher is better). A run that still crashes after its restarts
(non-finite final parameters (NaN or infinity), an inconsistent hook count or a NaN evaluation
win rate, as defined under "Stopping rule") scores 0 and is reported separately. A run that raises an exception is never
scored: it aborts the batch and is repeated.

Primary: average probability of improvement P(MAPPO > IPPO) over scenarios, 95 per cent stratified
bootstrap interval (10,000 resamples, seed 7), read together with D as registered above. Secondary
(descriptive): interquartile mean of win rate per method across all runs, with stratified bootstrap
intervals; per-scenario mean win rate per method with a bootstrap interval over the 10 seeds.
Episodes within a run are not independent, so no interval is computed over
pooled episodes.

The bootstrap code is checked against the `rliable` library on synthetic data in `--quick` (points
within 1e-9, interval ends within 0.003); if the two disagree, the harness abstains.

## Stopping rule

Fixed N, no interim looks at evaluation results: the batch prints only the run index and the run's
flag (ok, crash or nan), never a win rate, until the batch ends. Order: P0 and C3 in `--pilot`;
then in `--full`, C1 first, then all IPPO runs, then all MAPPO runs, each scenario in the listed
order. No run is dropped.

Crashes. A crash is an outcome of a run that completed without raising an exception: non-finite
final parameters (NaN or infinity in any parameter; flag nan), or an evaluation whose hook count
is inconsistent or whose win rate is NaN (flag crash). A crash restarts that run with the same seed, at most twice per start; each failed
attempt is logged in `_evidence/b0_restart_log.txt`. If the last attempt fails as well, the run
is written as a row with that flag, 2 restarts and a score of 0, and is not repeated. That
score of 0 is automatic and needs no amendment. The count
of attempts is per start: a run that is aborted or stopped after one or two failed attempts has
no row, begins again at attempt 0 when the batch is resumed, and its row's `restarts` column
counts the attempts of the start that wrote the row only. The restart log keeps every attempt of
every start. Every row flagged crash or nan is listed in the report with its method, scenario,
seed and restart-log entry.

Aborts. Any exception raised by a run, whatever its type or message, aborts the batch: it writes
no row, is never restarted automatically and is never scored. The harness exits with a message
naming the run and the exception. Rows already written are kept, and the run is repeated when
the batch is resumed. Two cases are logged differently; they are told apart by where the
exception is raised and its type, never by its message text.

- Precondition. The harness's own checks of a run (its scenario is registered, the scenario
  exists in the installed package, the backend is the GPU) raise their own exception type
  when they fail. Nothing was trained or evaluated. The harness appends one `PRECONDITION` line
  to the restart log (method, scenario, seed, evaluation key, the message). It is not counted.
- Every other exception a run raises, a GPU resource error (out of memory, device lost,
  `RESOURCE_EXHAUSTED`, CUDA error), a `MemoryError` and a missing dependency included. The
  harness appends one `ABORT` line to the restart log (the freeze commit the batch runs under,
  method, scenario, seed, evaluation key, a kind label, the exception type and text, followed by
  the traceback). It is counted, see below.
  The harness's list of resource patterns only sets the kind label in the evidence
  (`resource_error`, `missing_dependency` or `abort`); it decides nothing.

A third case is outside both: an error raised after a run has returned, while its sidecar file
or its row is being written (a row that fails validation included), or an error while the
restart log itself is being written. The abort handler does not catch it. The batch ends with a
traceback, no line is written to the restart log and nothing is counted. On resume the harness
goes by the results file alone: a run with no complete row is repeated with its registered
seed, with no limit on how often; a row that was written in full counts as done; a record cut
short is handled by the byte check described below.

A stop by the operator also writes no row and is repeated on resume; it writes no line in the
restart log and is not counted. That holds for a stop that raises no exception inside the run.
Stopping the batch with Ctrl-C during training may be recorded as a counted abort (unverified:
an interrupt that lands inside a trainer callback may reach the harness as an ordinary
exception), so the batch is stopped by signalling its recorded PID.

Three aborts. The harness counts the `ABORT` lines of each planned run (the 14 C1 controls and
the 280 runs) in the restart log, across starts; a start ends at its first abort, so the count is
the number of starts on which that run aborted. The count is per freeze: only `ABORT` lines that
record the current freeze commit are counted, so aborts under an earlier freeze never block a
later one, although the plan reuses method, scenario, seed and evaluation key. An `ABORT` line
with no 40-hex freeze commit, or that cannot be read, makes `--full` refuse before any run, with
a message naming the line. `PRECONDITION` lines are never counted, however
many there are. When the same run has aborted on three separate
starts, every further `--full` start refuses before any run, with a message naming the run. That
case is settled by a dated amendment under "Post-freeze record" before any further run. The
harness never scores such a run 0 and never skips it. Pilot and M0 runs are not counted (they
are not planned runs; a failed pilot is repeated before the freeze).

The amendment states the cause and does one of two things, and nothing else.

- (a) It records that the cause was outside the run and is fixed, and the run is retried with
  its registered seed. The harness reads the count from one file only,
  `_evidence/b0_restart_log.txt`, and treats a missing file as no aborts. So the restart log is
  archived by renaming it to `_evidence/b0_restart_log_<amendment date>.txt`: a manual step,
  recorded in the amendment with the new file name and committed with it before the next start.
  The next start, under the same freeze, then finds no log, counts from zero for every run, and
  begins a new log with the first event it logs. Files under `_evidence/` are outside the code check, so the rename
  does not void any evidence. The archived log is kept and tracked; the report cites restart-log
  entries from it as well.
- (b) It changes the registered treatment of that run. That is a code change under
  experiments/b, so it voids the hook-validation and pilot evidence again and the batch cannot
  continue under this freeze: the harness refuses to resume, and the evidence and the freeze are
  done again. Under the new freeze the count starts from zero by itself, because the earlier
  `ABORT` lines record the earlier freeze commit: the restart log is neither renamed nor
  edited. The harness refuses a results file from the earlier freeze, as described below.

No results row is ever written or changed by hand (the only manual edit of the results file is
removing an incomplete last record, described below). A run that has reached the three-abort
limit is scored 0 or skipped only if such an amendment changes its registered treatment under
(b). This requirement applies to that case alone: a run that returns a crash or nan flag on all
three attempts of a start is scored 0 automatically, as registered under "Crashes".

If the GPU is needed back mid-batch, the batch is stopped and later resumed from the runs already
written; the harness resumes only at the same freeze commit (the `commit` column of the rows),
with code under experiments/b unchanged since it, and refuses a results file from a different
freeze commit. On every start, a resume included, it refuses a results file with an invalid row,
a duplicate, a row that is not a planned run or whose evaluation key is not the planned one, or
a row without a commit.

Before any run is scheduled, on a fresh start and on a resume, the harness also checks the bytes
of an existing, non-empty results file: it must have exactly the registered header, every record
must have every column, and `commit` and `head_commit` must be 40 lowercase hex. A file that
does not end with a newline is a write cut short. If its last record is fully valid, the harness
appends the missing newline before any new row is written and says so on the console. If the
last record is not fully valid, `--full` refuses before any run starts: the file must not be
appended to, and the recovery is a manual, logged step (remove the incomplete last line, note it
under "Post-freeze record"), after which the run for that row is repeated with its registered
seed. `--full` must also be given a memory fraction (`--mem-fraction`) at least as large as the
one the pilot's M0 probe passed at; it refuses otherwise, before any run.

## Controls

- P0, pilot: IPPO and MAPPO on 2s3z with pilot seeds 100 and 101 at the full budget. Checks that both
  trainers run, that the evaluation hook's win rate is within 0.15 of the run's last training win
  rate and that both are finite (otherwise the pilot fails and nothing is frozen), and records
  wall-clock per run and an estimate for the whole batch. Pilot results are not part of the
  analysis and change no registered setting except the GPU memory fraction and the time estimate.
- M0, memory probe (pilot, after P0 and C3): for each method, one run on 27m_vs_30m and one on
  smacv2_20_units, the largest scenarios, with the registered config except a budget of two updates
  (`TOTAL_TIMESTEPS` = 2 x `NUM_ENVS` x `NUM_STEPS`, so the memory footprint is the full run's), at
  the memory fraction given on the command line, the registered 1,024 evaluation episodes (so the
  evaluation phase has the full run's footprint too) and an evaluation key outside every
  registered range. Each M0 line records method, scenario, flag, wall-clock, memory fraction
  and commit, and no win rate (it is not a result). Why: MAPPO's world-state critic is larger, and
  a memory failure in the batch is never scored but aborts the batch and uses one of that run's
  three starts, so the fraction is probed before the freeze.
  The pilot needs all four M0 runs to finish with
  flag ok; an exception during M0 (a resource error included) fails the pilot with a message,
  and the evidence file is still written.
  The four M0 lines must carry one memory fraction in (0, 1], all equal; `--full`
  must be given at least that fraction (more memory than was probed is covered, less is not).
  An existing pilot file is moved aside to `_evidence/b0_pilot_prev_<n>.txt` when a pilot starts,
  so every pilot attempt is kept and counted. An exception during P0 or C3 (a resource error
  included) ends the pilot with a nonzero exit:
  the lines collected so far and one `ABORT` line are written
  to the pilot file, which then fails the freeze gate.
- Hook validation (before P0): on CPU, a scripted policy that sometimes wins must give a win rate
  above 0, equal to an independent count from the final environment state
  (`_evidence/b0_hook_validation.txt`). This is a gate: `--pilot` and `--full` refuse unless that
  file has exactly one line `overall: PASS` and a 40-hex commit on its first line, and the code
  under experiments/b is unchanged between that commit and HEAD.
- C1, random policy: 1024 episodes per scenario with the uniform available-action policy, keys 20000
  plus scenario index. A method whose mean win rate on a scenario is not above the random policy's is
  flagged on that scenario. This is a floor check: on hard scenarios both methods may score 0.
- C2, `--quick`: offline checks of the seed plan, the key separation, the bootstrap and
  probability-of-improvement code (against `rliable`), the result schema and the freeze gate.
- C3, determinism: one pilot run is repeated; final parameters and evaluation win rate are compared.
  GPU reductions may not be bitwise deterministic; the report states whether runs repeat exactly or
  only approximately.
- C4, outcome audit (gate 9): for every evaluation episode on 3m, 5m_vs_6m and 27m_vs_30m, the end
  state (allies alive, enemies alive, episode length) is recorded per run. The report gives, per
  scenario and method, pooled over the 10 seeds: the outcome mix computed from the end states
  (wins, losses, draws, timeouts), the mix of wins by margin (allies left alive), and the boundary
  proxy beside the win rates (mean units dead on the boundary per episode for each side, and the
  number of wins with at least one enemy boundary death). It is computed from the sidecar files
  by the harness and saved with the summary. The results rows decide which sidecars count: those
  of rows with flag ok on these scenarios, for both methods and the random control (reported as
  its own method), each checked against its row (episode count and win count). Sidecars that are
  missing, that disagree with their row (excluded) or that no row names (stale attempts) are
  listed in the summary and never stop it. Wall deaths are unmeasured:
  SMAX keeps no cause of death (walls set health to zero in `_kill_agents_touching_walls`, then the
  usual dead-unit update runs). The sidecars record a proxy, dead units lying on the map boundary,
  which cannot tell a wall kill from a damage kill at the wall; it is reported as a proxy only.

## Multiple-testing accounting

Configurations tried: 2 methods, one config each, 14 scenarios. One primary comparison (aggregate
probability of improvement, read with D). Per-scenario results are descriptive and carry no claim of
significance.

## Kill criteria (any one ends the experiment)

- K1. More than 5 per cent of runs crash (non-finite final parameters, NaN or infinity, included)
  after up to 2 restarts with the same seed:
  result not interpretable. Restarts are logged; only final failures (rows flagged crash or nan)
  count toward K1. An aborted run has no row and is repeated, so it does not count. K1 is
  judged once, after the batch; it is not an early stop.
- K2. Neither method beats the random policy on 2s3z, the scenario both reference configs name: the
  pipeline is suspect, not the methods.
- K3. Not applicable: wall deaths are unmeasured (see C4). The report says that win rates may include
  enemies killed by walls and gives the boundary proxy beside them.

## Null result plan

If H0 stands, or D falls inside the practical margin, and the pipeline is fit as defined under
"What the result decides", bank in LEARNINGS: the PoI interval, D with its interval, the IQM per
method, the per-scenario table and the random-policy floor, as the calibrated SMAX baseline for
later B-track work. If the pipeline is not fit, what is banked is the pipeline failure and its
cause, with no baseline, whatever the PoI and D say. A null is reported with the same prominence as a difference. A
follow-up is justified only to separate algorithm from hyperparameters and critic (both methods on a
shared config), not to rescue H1.

## Modes

- `--quick`: offline checks (C2), no GPU. Its first output line names the commit.
- `--hook-validate` and `--cpu-smoke`: CPU-only (they refuse unless `JAX_PLATFORMS=cpu`). Each prints
  its commit on its first line. `--hook-validate` writes `_evidence/b0_hook_validation.txt`; it
  refuses, before running anything and leaving any existing evidence file untouched, when the
  tree under experiments/b has uncommitted changes or the vendored files fail their pinned
  hashes, so a PASS certifies the committed code. `--quick` and `--cpu-smoke` are not gates and
  still run on a dirty tree, but then print `commit <sha> (DIRTY: uncommitted changes under
  experiments/b)` instead of a bare sha.
- `--pilot`: refuses without a passing hook-validation file recorded at the same code (see
  Controls); then P0, C3 and the M0 memory probe. It exits nonzero unless its evidence would
  pass the freeze gate. The C3 evidence line records `repeats=exactly` or
  `repeats=approximately`; an exact repeat is not required, but a comparison that did not run
  (`repeats=not_compared`) fails the pilot. The pilot lines must be exactly the planned runs
  (method, scenario, seed and evaluation key), all on the GPU, with one driver.
- `--env-hash`: prints the environment hash and exits; `--full` refuses unless the live hash equals
  the frozen one.
- `--full`: C1 (rows with method `random`) and the 280 registered runs. If the 2s3z control
  measured nothing (crashed after its restarts, or not 1,024 episodes), K2 cannot be judged: the
  harness stops after C1, before any training run, on a fresh run and on a resume. Refuses unless the title is
  FROZEN, no placeholder remains and each frozen value has its registered form, the registration
  hash matches the registered text, the vendored upstream
  and edited trainer files match their pinned sha256, the pilot evidence is complete and passed, the
  hook-validation file passes at the same code, the frozen driver is the pilot's driver, the
  frozen wall-clock agrees with the pilot's estimate within one second, the GPU confirmation is a
  real date, the results file is valid, the freeze-commit check passes, no planned run has aborted
  on three separate starts, and the backend is the GPU. Writes `b0_smax_ippo_vs_mappo_results.csv`,
  one row per run: method, scenario, training seed, evaluation key, final win rate, wins, losses,
  draws, timeouts, mean episode length, crash or NaN flag, restarts, wall-clock, backend, device,
  driver, memory fraction, package versions, trainer and config hashes, the freeze commit and the
  HEAD commit that ran.
  At the end it saves the summary (the registered quantities, the kill criteria and the C4
  summary) as `_evidence/b0_summary.json`, sorted keys, and prints it.

## Post-freeze record

Everything above this heading, from the first section heading, is covered by the registration
hash and is not edited after the freeze. Below it: the freeze checklist, then dated amendments,
status and results.

### Freeze sequence

Done (2026-12-01): trainers vendored and harness written; pre-run adversary pass (PASS_WITH_FIXES),
fixes applied in this revision and the harness.

Done (2026-12-04): short pre-freeze adversary pass (PASS_WITH_FIXES,
[report](_b0_smax_ippo_vs_mappo_preRun_prefreeze_adversary.md)). It found that the registered
crash and abort rule was narrower than the code's: an exception whose text was not on the
resource pattern list would have been restarted twice and then scored 0. Owen chose the stricter
of the two fixes it offered, and the rule was tightened in the code and in "Stopping rule": any
exception raised by a run aborts the batch (no row, no automatic restart, never scored, repeated
on resume); a crash is only an outcome of a run that completed (non-finite final parameters, an
inconsistent hook count, a NaN evaluation win rate); a planned run that has aborted on three
separate starts blocks further starts until a dated amendment. This changed code under
experiments/b, so the earlier hook-validation and pilot evidence is void (hook validation, CPU
smoke and quick output at commit `bbba934`; pilot attempt 2 at commit `c96c182`): the harness
refuses `--pilot` and `--full` on it. Step 2 was redone at `3d56770` and step 3 at `26eb6b1` (see below).
A review of the pull request (2026-12-04) then changed three things before any evidence was
regenerated: the three-abort count is per freeze (each `ABORT` line records its freeze commit),
the amendment requirement is stated for the three-abort case only, and the crash definition
names non-finite parameters (NaN or infinity), which is what the code always checked.

To do, in this order:
1. [x] A short adversary re-check of the fixes (done 2026-12-01,
   [report](_b0_smax_ippo_vs_mappo_preRun_recheck_adversary.md)).
2. [x] At the final code and commit, in the WSL venv on CPU (`JAX_PLATFORMS=cpu`): run
   `--hook-validate`, `--cpu-smoke` and `--quick`; commit their output under `_evidence/` (each
   names its commit on its first line). Done at `3d56770` (2026-12-04); repeat only if code under
   `experiments/b` changes before the freeze.
3. [x] When Owen says the GPU is free: `--pilot` (refuses without the passing hook-validation file;
   P0, C3, M0); commit the evidence. Done at `26eb6b1` (2026-12-04, attempt 3); repeat only if
   code under `experiments/b` changes before the freeze.
4. [x] Fill "Frozen values" ("Commit at freeze" is HEAD at that point). In the WSL venv run
   `python experiments/b/b0_smax_ippo_vs_mappo.py --env-hash` and paste the printed environment
   hash into "Frozen values". Then run
   `uv run python experiments/b/b0_smax_ippo_vs_mappo.py --registration-hash`, paste the printed hash
   on the `Registration sha256:` header line, set the title to `(FROZEN YYYY-MM-DD)`, register the
   B0 frame in [TODO.md](../../TODO.md) (question, numbered exits, tripwire, expiry; see
   [OPERATIONS.md](../../OPERATIONS.md)), and commit all of it as one commit. Only then, after
   Owen's go-ahead on the GPU, run `--full`,
   which refuses if the registered text (from the first section heading down to "Post-freeze
   record") no longer matches that hash. Tick these steps off here; this checklist is outside the
   hash. Done 2026-12-04: frozen at commit `e26fa8d` (the pilot evidence commit; the code under
   `experiments/b` is that of `26eb6b1`), environment hash `6b7cf9e6ccc4`, pilot wall-clock 341.2 s.
   The B0 frame is registered in [TODO.md](../../TODO.md). Next: `--full`, after Owen's go-ahead
   on the GPU for about 27 hours (it can be split; the harness resumes).

### Pilot attempts

- 2026-12-02, attempt 1, aborted. The GPU was shared with another project's Unreal renders. Killed after about
  4 minutes at Owen's request. It wrote no evidence and produced no numbers. Write-up:
  [notes/incidents/gpu_contention_2026-12-02.md](../../notes/incidents/gpu_contention_2026-12-02.md).
- 2026-12-03, attempt 2, passed; void for the freeze since 2026-12-04, when the code under
  experiments/b changed (see "Freeze sequence"). Kept as a record.
  Owen's condition: the GPU idle for 30 minutes after the Unreal
  renders. A watcher required 30 minutes with no render process and GPU load at or below 25 per
  cent, then launched at 00:02:46 at commit `c96c182`. It took 27.7 minutes. P0: both methods
  won 0.997 to 1.000 of 1,024 evaluation episodes on 2s3z, 265 to 323 s per run. C3 repeated
  exactly (largest parameter difference 0). M0: all four memory probes ok at memory fraction
  0.5. Estimate for the batch: 302 s per run, 23.5 h for 280 runs and 14 C1 controls. That is a
  rough planning figure, not a bound: it applies the mean of the four 2s3z runs to all 280 runs,
  the other 13 scenarios were not timed at the full budget, and the same IPPO seed took 312 s in
  P0 and 260 s in C3. `pilot_problems` and `memory_problems` return no problems.
  Evidence (moved aside by attempt 3): [_evidence/b0_pilot_prev_1.txt](_evidence/b0_pilot_prev_1.txt).
- 2026-12-04, attempt 3, passed, at commit `26eb6b1` (the abort-rule change included). Owen said
  the GPU was free for one hour; no render, video or ComfyUI process was running, and the GPU
  sat at about 17 per cent load before the start. Limits: memory fraction 0.5, eight CPU
  threads, nice 10, a 55-minute timeout. It ran from 17:49 to 18:21 (31.7 minutes); the GPU
  peaked at about 65 per cent load, 5.9 GB in use (all processes) and 50 C. P0: both methods
  won 0.999 to 1.000 of 1,024 evaluation episodes on 2s3z, 305 to 359 s per run. C3 repeated
  exactly (largest parameter difference 0). M0: all four memory probes ok at memory fraction
  0.5. Estimate for the batch: 341 s per run, 26.6 h for 280 runs and 14 C1 controls, with the
  same caveats as attempt 2 (2s3z only; the same IPPO seed took 359 s in P0 and 302 s in C3).
  `pilot_problems` and `memory_problems` return no problems.
  Evidence: [_evidence/b0_pilot.txt](_evidence/b0_pilot.txt).

### Batch log

Each piece of the batch (`--full`) is listed here: date, window, rows written, how it ended. Win
rates are not discussed here before the batch is complete; they are in the results file.

- 2026-12-04, piece 1, at freeze commit `e26fa8d` (HEAD `809dc33`, code under `experiments/b`
  unchanged). Owen said the GPU was free for 3 hours; no render, video or ComfyUI process was
  running. Limits as in the pilot: memory fraction 0.5, eight CPU threads, nice 10, and a
  170-minute timeout that sends SIGTERM (not SIGINT, see "Stopping rule"). Ran 18:45 to 21:10.
  Stopped early by the operator (SIGTERM to the recorded PID) so the PC could shut down. Rows:
  the 14 C1 controls and 31 planned runs (IPPO on 3m, 2s3z and 25m, seeds 0 to 9, and 3s5z
  seed 0). Every row is complete, no `ABORT` line and no restart log; the 3s5z seed 1 run that
  was in progress wrote nothing and is repeated on resume. Wall-clock per run: 3m 206 s,
  2s3z 225 s, 25m 410 s (means; the first run of the batch carried about 50 s of compilation).
  GPU at most about 12 GB in use (all processes), 55 per cent load and 53 C. Remaining: 249
  planned runs; from these timings about 18 to 28 h of GPU, the upper end assuming the larger
  scenarios run at about twice the small ones.
- 2026-12-05, piece 2, at freeze commit `e26fa8d` (HEAD `5cb4ca1`, code under `experiments/b`
  unchanged). Owen said the GPU was free for 3 hours; no render, video or ComfyUI process was
  running and the GPU sat at about 5 per cent load. Four starts, each stopped by the operator
  (SIGTERM to the recorded PID) within about 15 minutes, before any run finished: no rows, no
  `ABORT` line, no restart log. Cause: the batch broke up Owen's live audio (Voicemeeter, USB
  interface on an ASIO buffer of 256 samples). Start 1 used the piece 1 limits; start 2 used four
  CPU threads at nice 19 and still broke the audio. LatencyMon during start 3 named the DPC
  routines of `nvlddmkm.sys` (highest 4.19 ms) and `dxgkrnl.sys` (3.76 ms), every other driver
  below 1 ms, so the load reaches the host through the GPU driver path and CPU limits inside WSL
  cannot help. Start 4 ran after the NVIDIA power mode was set to "Prefer maximum performance"
  and still broke the audio. Still 45 rows: the 14 C1 controls and 31 planned runs.
- 2026-12-08, piece 3, at freeze commit `e26fa8d` (HEAD `56e37f8`, code under `experiments/b`
  unchanged), under frame B0-calibration-2. Owen gave a two-hour window and said to start with
  Moonlight and Chrome video playing; no render or ComfyUI process was running. StarCraft games
  and replay extraction ran on the CPU at the same time. Limits: memory fraction 0.5, eight CPU
  threads, nice 10. Ran 11:38 to 13:35, ended by its own timeout (SIGTERM). Owen reported no audio
  problem. Rows: 24 planned runs (IPPO on 3s5z seeds 1 to 9, 8m seeds 0 to 9, 5m_vs_6m seeds 0 to 4),
  269 to 337 s each, no restart and no `ABORT` line. Now 69 rows: the 14 C1 controls and 55 planned
  runs. Remaining: 225, about 18 h at these timings.

### Closure (2026-12-05)

Owen said no-go on the rest of the GPU batch (2026-12-05): B0 is dropped so the work can go to the
scripted bot. Frame B0-calibration closes unbanked under exit E4. Nothing is banked and nothing
enters LEARNINGS. The 45 rows in the results file stay as written, at this freeze, and are not
analysed: a partial batch (IPPO on four scenarios, no MAPPO run) cannot answer the registered
question, and looking at it now would be an unregistered analysis. A rerun of B0 needs a successor
frame and, if any code or the driver changes, a new pilot and freeze; the remaining 249 runs need
about 18 to 28 h of GPU at times when no one is listening to audio on this PC.

### Amendment 2026-12-08: the batch may resume under a successor frame

Owen chose on 2026-12-08 to restart the batch in GPU windows he states, each with no audio and no
renders. The remaining 249 runs resume under frame B0-calibration-2 in
[TODO.md](../../TODO.md), at the same freeze (`e26fa8d`): the registered text, the code under
`experiments/b`, the environment and the driver (621.14) are unchanged, and the 45 rows already
written are kept, still not analysed. Nothing about the design, seeds or stopping rule changes.

### Closure (2026-12-08)

Owen said no-go on the rest of the batch (2026-12-08), after a review of what the result would be
used for. No planned experiment starts from a SMAX trainer; B1 (when to attack) is one decision
by one policy and names neither SMAX nor B0; and the registered expectation ("We expect no large
difference") leads by the decision rule to IPPO, which is the default without the batch. Frame
B0-calibration-2 closes unbanked under exit E4. Nothing is banked and nothing enters LEARNINGS.
The 69 rows in the results file (the 14 C1 controls and 55 planned runs, all IPPO) stay as
written, at this freeze, and are not analysed: a partial batch with no MAPPO run cannot answer
the registered question, and looking at it now would be an unregistered analysis. A rerun needs a
successor frame and, if any code or the driver changes, a new pilot and freeze; 225 runs remain,
about 18 h of GPU.
