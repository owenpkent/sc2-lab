# B0: smax_ippo_vs_mappo. PRE-REGISTRATION (DRAFT, NOT FROZEN)

Status: PLANNED. Drafted 2026-12-01. A calibration experiment for track B: it checks that our SMAX
pipeline trains, evaluates and reports learned policies to the registered standard before any new
method is tried. Not frozen: fill every placeholder under "Frozen values", set the title to
`(FROZEN YYYY-MM-DD)` and commit before the first evaluation-seed training run. Afterwards, dated
amendments only.

## Frozen values

- Commit at freeze: TBD-AT-FREEZE
- JaxMARL baselines source: github.com/FLAIROx/JaxMARL at commit
  3f4f3d3fc5de08cf179b6dae7db68d40abe85b5f (`baselines/IPPO/ippo_rnn_smax.py` with
  `config/ippo_rnn_smax.yaml`; `baselines/MAPPO/mappo_rnn_smax.py` with
  `config/mappo_homogenous_rnn_smax.yaml`)
- Python packages (WSL venv `~/venvs/marl`): jax and jaxlib 0.12.1, jaxmarl 0.2.0, flax 0.12.12;
  plus rliable, distrax, hydra-core, omegaconf, wandb, and pandas pinned at 2.3.3 (rliable's
  dependency arch does not import on pandas 3); full `uv pip freeze` hash TBD-AT-FREEZE
- GPU and driver: NVIDIA GeForce RTX 5090, driver 621.14 (WSL 2); confirmed TBD-AT-FREEZE
- Pilot wall-clock per run (from P0): TBD-AT-FREEZE

## Question

On all 14 SMAX scenarios against the heuristic enemy, at 10 million environment steps and with each
method's JaxMARL reference config unchanged, does MAPPO reach a different final win rate from IPPO?

This compares the two reference configurations as shipped, not the algorithms in isolation: the
configs differ in learning rate (0.004 vs 0.002), clip epsilon (0.05 vs 0.2) and entropy coefficient
(0.01 vs 0.0). The report says so in its first line.

Prior expectation (assume known): on SMAC, Yu et al. 2021 report that IPPO and MAPPO both reach
strong performance on most maps and at least match QMIX
([smac-testbeds](../../docs/research/smac-testbeds.md)). Rutherford et al. 2023 state that SMAX and
SMAC are different environments with different opponent policies and dynamics, so SMAC results do
not transfer by default. A null result here is the expected outcome and is useful as a calibration.

## Hypothesis

Primary quantity: the average probability of improvement P(MAPPO > IPPO) across the 14 scenarios
(Agarwal et al. 2021), with a 95 per cent stratified bootstrap interval over runs within scenario
([marl-evaluation](../../docs/research/marl-evaluation.md)).

- H1 (two-sided): the interval excludes 0.5. Above 0.5 favours MAPPO, below favours IPPO.
- H0: the interval contains 0.5.

## Methods under test

- IPPO: `ippo_rnn_smax.py` with `ippo_rnn_smax.yaml`, every hyperparameter as in the source commit
  except `MAP_NAME`, `SEED`, `NUM_SEEDS` and the evaluation hook below.
- MAPPO: `mappo_rnn_smax.py` with `mappo_homogenous_rnn_smax.yaml`, the same rule.
- Both: `TOTAL_TIMESTEPS` 1e7, `NUM_ENVS` 128, `NUM_STEPS` 128, env `HeuristicEnemySMAX` with
  `see_enemy_actions: True`, `walls_cause_death: True`, `attack_mode: closest`, WandB disabled.
  The last training-time win rate is written to the results file (`train_win_rate_last`) for
  reference only; it is not the result.
- Baseline control: a policy choosing uniformly among each agent's available actions (C1). Configurations tried: 2 (no tuning, before or
  after).

The two trainer files are vendored into `experiments/b/vendor/jaxmarl_3f4f3d3/` with their licence
(Apache-2.0) and the source commit noted; both log the same `returned_won_episode` metric; the only edits are the evaluation hook and parameter saving, shown as a
diff in the dossier.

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
  30000 and up. The ranges never overlap.
- Final evaluation (gate 6): after training, each run's final parameters play 1024 episodes against
  the heuristic enemy with the run's evaluation key, sampling actions from the policy as in training.
  The evaluation set is touched once. A run's score is its share of episodes won
  (`returned_won_episode`). Training-time win rates are logged but are not the result.
- Runs execute one at a time (seeds of one cell may be vectorised inside one process), with
  `XLA_PYTHON_CLIENT_PREALLOCATE=false` and a GPU memory fraction given on the command line and recorded
  per run (it limits memory, not results), and only when Owen says the GPU is free; the harness's
  game modes require an explicit `--gpu-free-confirmed` flag.

## Primary metric

Per run: final evaluation win rate (higher is better). A run that crashes or produces NaN parameters
scores 0 and is reported separately.

Primary: average probability of improvement P(MAPPO > IPPO) over scenarios, 95 per cent stratified
bootstrap interval (10,000 resamples, seed 7). Secondary (descriptive): interquartile mean of win rate
per method across all runs, with stratified bootstrap intervals; per-scenario mean win rate per
method with a bootstrap interval over the 10 seeds; performance profiles. Episodes within a run are
not independent, so no interval is computed over pooled episodes.

The bootstrap code is checked against the `rliable` library on synthetic data in `--quick`; if the two
disagree, the harness abstains.

## Stopping rule

Fixed N, no interim looks at evaluation results. Order: P0 pilot, then all IPPO runs, then all MAPPO
runs, each scenario in the listed order. A crash restarts that run with the same seed; a restart is
logged in `_evidence/`. No run is dropped.

## Controls

- P0, pilot: IPPO and MAPPO on 2s3z with pilot seeds 100 and 101 at the full budget. Checks that both
  trainers run, that the evaluation hook produces a win rate, and measures wall-clock time. Pilot
  results are not part of the analysis and do not change any registered setting except the GPU memory
  fraction and the time estimate.
- C1, random policy: 1024 episodes per scenario with a uniform random policy, evaluation keys 20000
  plus scenario index. A trained method whose mean win rate on a scenario is not above the random
  policy's is flagged on that scenario.
- C2, `--quick`: offline checks of the seed plan, the evaluation-key separation, the bootstrap and
  probability-of-improvement code (against `rliable`), and the result file schema.
- C3, determinism: one pilot run is repeated; final parameters and evaluation win rate are compared.
  GPU reductions may not be bitwise deterministic; the report states whether runs repeat exactly or
  only approximately.
- C4, exploit audit (gate 9): for the scenario with the highest win rate per method, 20 evaluation
  episodes are rendered or summarised, recording how the enemy was eliminated and whether wins depend
  on enemy units dying to walls (`walls_cause_death`) rather than combat. Report the mix.

## Multiple-testing accounting

Configurations tried: 2 methods, one config each, 14 scenarios. One primary comparison (aggregate
probability of improvement). Per-scenario results are descriptive and carry no claim of
significance.

## Kill criteria (any one ends the experiment)

- K1. More than 5 per cent of runs crash or produce NaN after up to 2 restarts with the same seed:
  result not interpretable. Restarts are logged; only final failures count toward K1.
- K2. Both methods fail to beat the random policy (C1) on more than half of the scenarios: the
  pipeline is suspect, not the methods.
- K3. The exploit audit finds that most wins on the audited scenario come from enemies dying to walls:
  win rates are not reported as combat skill on that scenario.

## Null result plan

If H0 stands, bank in LEARNINGS: the probability-of-improvement interval, the IQM per method, the
per-scenario table, and the random-policy floor, as the calibrated SMAX baseline for later B-track
work. A null is reported with the same prominence as a difference. A follow-up is justified only to
separate algorithm from hyperparameters (both methods on a shared config), not to rescue H1.

## Modes

- `--quick`: offline checks (C2), no GPU.
- `--pilot`: P0 and C3 only.
- `--full`: C1 and the 280 registered runs; refuses unless the title is FROZEN, no placeholder
  remains, the vendored trainers match the frozen source commit, and the pilot evidence exists.
  Writes `b0_smax_ippo_vs_mappo_results.csv`, one row per run: method, scenario, training seed,
  evaluation key, final win rate, episodes, crash or NaN flag, wall-clock, package versions, commit.

## Freeze sequence

1. Vendor the two trainers and write the harness (builder agent); `--quick` passing.
2. Pre-run adversary pass.
3. Run P0 and C3 (`--pilot`) when the GPU is free; commit the evidence.
4. Fill "Frozen values", set the FROZEN title, commit. Only then run `--full`.
