# Adversary report: B0 (pre-run design and harness review)

## Role

Falsify only. Try to break the claim in the dossier; do not rescue it. No evaluation run has happened, so
this reviews the draft registration and the harness before freezing. The GPU was never used.

## Sources verified first-hand

Opened 2026-12-01:

- `CLAUDE.md` (11 gates), `experiments/TEMPLATE_adversary.md`
- `experiments/b/b0_smax_ippo_vs_mappo.md` (the draft), `b0_logic.py`, `b0_smax_ippo_vs_mappo.py`,
  `tests/test_b0_logic.py` (test names only)
- `experiments/b/vendor/jaxmarl_3f4f3d3/README.md`; `git diff --no-index` of both trainers against their
  `.orig.py`; both `.orig.yaml` files; the upstream `make_train` bodies and `SMAXWorldStateWrapper`
- `experiments/b/_evidence/b0_quick.txt`, `b0_cpu_smoke.txt`
- Installed jaxmarl 0.2.0 in the WSL venv (read only): `wrappers/baselines.py` (`SMAXLogWrapper`),
  `environments/smax/smax_env.py` (reward, `is_terminal`, `max_steps=100`); jax `_infer_scan_length`
- `docs/research/smac-testbeds.md`, `docs/research/marl-evaluation.md`
- Cached sources via `pipeline/research/run.py show`: arxiv:2311.10090, arxiv:2103.01955, arxiv:2312.08463
- Ran: `uv run pytest -q tests/test_b0_logic.py -p no:cacheprovider` (23 passed); WSL CPU `--quick` (all
  checks passed, matches `_evidence/b0_quick.txt`); `--full` and `--pilot` refuse (rc 2, no flag given);
  three throwaway numpy scripts (scratchpad, not tracked) for the gate tamper tests and the H0 and power
  simulations below.

## Overall verdict

PASS_WITH_FIXES. The trainer edits are small and the statistics are correct. But the evaluation hook has
never produced a nonzero win rate, three registered controls cannot be done with the code as written, and
the freeze gate and a no-peeking rule have holes. Do not freeze until fixes 1 to 8 are applied.

## Checks

- A1 Reproduction: N/A pre-run. At run time: recompute PoI, IQM and scenario means from
  `b0_smax_ippo_vs_mappo_results.csv` with `L.summarise`, and record the file sha256 in the dossier.
  Pre-run substitute done: `--quick` ours vs rliable. PoI 0.657857 both; IQM 0.524752 both; interval
  endpoints differ by at most 0.0022, so the code agrees with rliable. Ties count as half (a scenario of
  all ties is in the synthetic data and the points match to 1e-9). The bootstrap resamples runs within
  scenario, independently for X and Y (`b0_logic.py` lines 161-183), which is the stratified scheme.
  Weakness: `CI_TOL = 0.01` is about 17 per cent of the interval half-width (about 0.06). Observed
  differences are 0.0007 to 0.0022, so a 0.003 tolerance would still pass and catches far smaller bias.
  Finding F-A1.

- A2 Opponent and map pool: N/A pre-run (needs the csv: 14 scenarios x 10 seeds x 2 methods = 280 rows
  plus 14 C1 rows). The plan code is right (`run_plan`, 280 rows, keys 10000..10279, tested). Gaps: (i)
  `run_one` raises ValueError for an unknown scenario, but `run_with_restarts` catches every Exception,
  retries twice and then writes a crash row scoring 0, so a missing scenario or broken import becomes
  silent zeros (K1 fires later) instead of the registered abstain (gate 10, registration line 68). (ii)
  The backend is never checked or recorded: with no GPU, JAX falls back to CPU silently. Finding F-A2.

- A3 Stopping rule and game count: N/A pre-run. Design finding: `full()` prints
  `win_rate` of every run as it finishes (`b0_smax_ippo_vs_mappo.py` line 345-346), which contradicts
  "no interim looks at evaluation results" (registration line 102). Anyone watching the console sees
  results streaming. C1 also runs before the IPPO runs, which the registered order (line 102-103) does
  not mention. Finding F-A3. At run time: count rows = 280 + 14.

- A4 Seed separation and held-out integrity: key ranges are disjoint (tested, `check_key_separation`),
  and a trained run uses `PRNGKey(seed)` with seed 0..9 while evaluation uses `PRNGKey(10000+idx)`;
  `make_evaluate` splits only the evaluation key, so evaluation randomness is separate from training.
  Held-out in the gate 6 sense is only partly met: the evaluation maps and the enemy are the same as
  training (same scenario, same heuristic AI); only the random keys differ. The registration cites gate 6
  without saying this. Also the harness trains with `PRNGKey(seed)` directly, not
  `split(PRNGKey(SEED), NUM_SEEDS)` plus `vmap` as upstream `main()` does, and the README and
  registration do not list that deviation. IPPO and MAPPO runs with the same training seed share
  PRNGKey(seed) (common random numbers), so paired runs are correlated while the bootstrap treats X and Y
  as independent (conservative, not disclosed). Finding F-A4. The "touched once" rule is not enforced:
  deleting the csv and re-running `--full` re-evaluates the same keys without any refusal.

- A5 Crash, draw and timeout accounting: crashes and NaN are flagged and scored 0, restarts logged (OK;
  K1 matches the registration). Draws and timeouts are not counted: the hook returns only `win_rate` and
  the finished-episode count. Win is `reward >= 1.0` at the last step (`SMAXLogWrapper`, line
  `new_won_episode = (batch_reward >= 1.0)`), which in SMAX means the won-battle bonus. A draw (simultaneous
  deaths, Rutherford c37 in `smac-testbeds.md`), a timeout (`max_steps=100`) and a loss all score 0 and
  cannot be told apart. Gate 4 says draws are counted and reported. Finding F-A5. NaN is restarted
  zero times (it is a flag, not an exception), which is fine.

- A6 Baseline and exploit audit: the hook's win counting is the same quantity as training
  (`returned_won_episode` read at the step `done["__all__"]` first becomes true; the wrapper sets
  `returned_won_episode = prev*(1-done) + new_won*done`, so at the done step it equals `new_won`; the
  reward is team-shared so index 0 is fine; autoreset after done does not matter because only the first
  `newly` done is read; `max_loop 1000` is far above `max_steps` 100). Other trainer changes: the diff
  shows only the return line and the inserted `make_evaluate`; `train` body, config handling and the env
  wrapper stack are untouched. For MAPPO the evaluation env omits `SMAXWorldStateWrapper`, which is safe
  because that wrapper adds only a `world_state` key and the actor sees `obs` unchanged;
  `runner_state[0][0][0]` is the actor train state (checked against `train_states[0]` use upstream).
  But the hook has never been shown to count a win: all smoke rows have `win_rate 0.0` over 8 episodes
  (`_evidence/b0_cpu_smoke.txt`), so a hook that always returned 0 would pass today. Pilot P0 as
  registered only checks "produces a win rate", which is the same blind spot. Finding F-A6a. C4 (exploit
  audit) is not feasible as written: the hook returns two scalars, there is no per-episode record, no code
  path in any mode, nothing that attributes an enemy death to a wall rather than combat, and the audited
  scenario is "highest win rate", which is the easiest scenario and the least likely to show wall deaths.
  Finding F-A6b. C1 random policy (`categorical` over available actions) is correct, but SMAX random play
  wins about 0 everywhere, so K2 (both methods not above random on more than half the scenarios) is nearly
  vacuous as a pipeline check: any run with a few wins passes, and any hard scenario where both score 0
  counts against it. No scripted ally baseline exists (gate 8); Rutherford c36 says copying the heuristic
  gives a 50 per cent floor, so a heuristic-copy policy is the natural strong baseline. Finding F-A6c.
  Training win rate counts all episodes completed in a rollout; the hook counts the first episode per
  env (slightly different length mix); the pilot compares neither.

- A7 Multiple testing: one primary comparison, per-scenario results descriptive: OK. Statistics checks I
  ran on `b0_logic.boot_prob_improvement` (scratchpad scripts, 14 scenarios x 10 runs, scenario means
  U(0.05,0.95), per-scenario sd U(0.02,0.25), clipped to [0,1]): under H0 the interval excluded 0.5 in 4.0
  per cent of 400 sims (4.25 per cent with 4 floor scenarios), so the false-positive rate is about nominal
  and this part does not falsify. Power: a uniform win-rate shift of 0.02 gives mean PoI 0.559 and rejects
  42 per cent; 0.05 gives PoI 0.641 and 97 per cent; 0.10 gives 1.00. So H1 "interval excludes 0.5" fires
  for differences of a few percentage points, while the registration's prior expectation is a null. The
  configs differ by 2x learning rate, 4x clip and entropy 0.01 vs 0, so H1 is likely and mostly says "two
  config bundles differ", which the registration admits. Nothing registered says what size of PoI counts as
  meaningful (Agarwal's own note, `marl-evaluation.md` line 64: PoI ignores effect size). No equivalence
  margin, so a "null" is read from absence of significance. Also the cited coverage evidence (c3) is for
  median and IQM at N=10, not PoI. Finding F-A7. Undisclosed confounds beyond the three listed: MAPPO
  has a separate RNN critic on a world state with one-hot agent ids and its own optimiser, IPPO a shared
  actor-critic; it is the JaxMARL MAPPO, not Yu et al.'s (no value normalisation or death mask in the
  trainer I read); Yu's own limitations say their benchmarks have "homogeneous agents", while 6 of the 14
  scenarios are mixed unit types. 1e7 steps is 610 updates x 16384 = 9,994,240 steps. The prior-art
  paragraph also omits the contrary de Witt 2020 result on the same page (`smac-testbeds.md` line 207).

- A8 Citation spot-check (5 re-read at source, 0 confabulation catches):
  1. Yu et al. 2021, "IPPO and MAPPO ... strong performance in the vast majority of SMAC maps ... at least
     as well as QMix in most maps": found verbatim in the cached text of arxiv:2103.01955 (`show --find
     "vast majority"`). The registration's "on most maps and at least match QMIX" is a fair compression,
     and the source also says IPPO and MAPPO performance is "highly similar" (supports the prior).
  2. Rutherford et al. 2023 "SMAX and SMAC are different environments, as they have different opponent
     policies and dynamics": verbatim in arxiv:2311.10090 (`show --find "different environments"`). The
     same sentence continues "However, we demonstrate some similarity between them by comparing our IPPO
     and MAPPO implementations", which the registration's "SMAC results do not transfer by default"
     leaves out (omitted qualifier, not a fetch confabulation).
  3. Singh et al. 2023 "authors will often use a subset of the scenarios ... misleading aggregate
     performance (Gorsane et al. 2022)": verbatim in arxiv:2312.08463 (`show --find "misleading
     aggregate"`). Registration attribution "Singh citing Gorsane" is right.
  4. Gorsane R = 10 default: `marl-evaluation.md` line 32, rendered claim with quote c5/c6; matches.
  5. Agarwal PoI "how likely X outperforms Y on a randomly selected task" and "does not account for size
     of improvement": `marl-evaluation.md` lines 63-64, quote c13; matches. Registration "paired" wording
     is not used, good: PoI here is unpaired.
  Confabulation catches: 0.

## Required fixes

1. Validate the evaluation hook on a known positive before pilot or freeze: a unit or `--quick`-style CPU
   test that (a) on a scripted policy that wins (or a stubbed env) shows `win_rate > 0` and equals an
   independent count, and (b) makes P0 fail closed if `|eval win_rate - train_win_rate_last|` exceeds a
   registered tolerance on either pilot method. Add the check to the pilot file so the freeze gate can see it.
2. Make the hook return per-run counts of wins, losses, draws and timeouts (and mean episode length), add
   columns to the csv, and report them (gate 4, A5). Remove the claim that win means more than
   `reward >= 1.0`, and say draws are scored as non-wins.
3. Replace C4 with something implementable: record per-episode outcomes (enemy alive count, how each enemy
   unit reached zero health: damage vs wall, if the state allows) for a registered sample on a registered
   scenario set that includes at least one hard scenario and `walls_cause_death` scenarios, not "the
   highest win rate scenario". If wall attribution is infeasible, say so and drop K3 or restate it as
   unmeasured.
4. Stop printing per-run `win_rate` in `full()` (print index and flag only), or amend the registration to
   say the console log is not an interim look. Fix the order statement to include C1 first.
5. Harden the freeze gate: `edit_is_minimal` accepts any inserted line and any single replaced line (I
   inserted `config["LR"] = 0.1` and `config["GAMMA"] = 0.5` into `make_train`, and replaced the return
   with one that drops `runner_state`; both returned True), so pin the sha256 of the two edited trainers
   too (or a normalised diff hash). Require the pilot file to contain 4 P0 lines plus a C3 line, all flag
   `ok`, with the frozen commit; require `Commit at freeze` equal to `git rev-parse HEAD` with
   `experiments/b` clean; refuse if `b0_smax_ippo_vs_mappo_results.csv` exists but a registered row is
   missing from a different commit; and reject a registration whose placeholders are replaced by junk
   (I passed the gate with `x` for `TBD-AT-FREEZE` and `b0_quick.txt` as pilot evidence).
6. Fail closed on environment errors: only catch training or runtime exceptions in `run_with_restarts`;
   let a missing scenario, ImportError or a non-GPU backend abort (assert `jax.default_backend()` is `gpu`
   and record backend, device name and driver in each row). The registration says the memory fraction is
   recorded per run: add the column (`mem_fraction`) or delete the sentence. Record optax, distrax, numpy
   versions and the sha256 of the two edited trainers and configs in the pilot and results files.
7. Register effect-size reading and the null rule: a practical-significance threshold for PoI (for
   example Agarwal's 0.75 is not in our source page, so cite one you verify, or register your own) plus the
   mean win-rate difference with a bootstrap interval, an equivalence margin for the null plan, and the
   finding that a 2 point shift already rejects 42 per cent of the time at this design. State that
   inference is over these 14 scenarios only.
8. Add to the registration the undisclosed confounds (critic and world state with agent id, separate
   optimiser, JaxMARL MAPPO differs from Yu et al., heterogeneous scenarios, 9,994,240 steps, same training
   seed shared across methods, the `main()` vmap path replaced by `PRNGKey(seed)`), the contrary de Witt
   2020 evidence, Rutherford's "some similarity" qualifier, and that the evaluation is in-distribution
   (same maps and enemy), so gate 6 is met only for seeds.
9. Tighten `CI_TOL` to 0.003 in `--quick`, and make K2 meaningful: add the registered heuristic-copy or
   scripted ally baseline (or register that K2 is only a floor check and cannot kill on hard scenarios
   where both score 0).
10. Add to the pilot a wall-clock and total-run estimate, and a rule for what happens if the GPU is
    reclaimed mid-batch (resume is supported by the `done` set; say that results from different commits
    are refused).

## Grade

MOVED. This pass changes the registration (C4, K2, K3, gate 6 wording, effect-size reading, confounds) and
the harness (gate, printing, error handling, hook outputs) before any evaluation. The numbers it checked
(bootstrap against rliable, 4 per cent false positives under H0) held.
