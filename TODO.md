# TODO

Open work only. Check items off, then on a compaction pass rotate checked items verbatim into
`TODO_ARCHIVE.md` under `## Compaction <date>`. Headings cite LEARNINGS numbers.

## Setup (blocked on Owen)

- [ ] Install StarCraft II (Battle.net, free Starter Edition) and set `SC2PATH` if non-default
  ([SETUP.md](SETUP.md)).
- [ ] Download the ladder map pack into `<SC2>/Maps` and confirm `run_local.py` finds a map.
- [ ] First smoke game: `scripts/run_local.py --difficulty veryeasy`; only when Owen says go.
- [x] WSL 2 installed 2026-12-01 (Ubuntu 26.04, GPU visible, capped at 16 threads and 32 GB).
- [x] Inside WSL: repo cloned, uv, JAX 0.12.1 with CUDA and JaxMARL 0.2.0 in `~/venvs/marl`; SMAX
  smoke test passes on the GPU ([scripts/smax_smoke.py](scripts/smax_smoke.py)).
- [x] Headless Linux SC2 build 4.9.2 installed in WSL at `~/StarCraftII` on 2026-12-01 (see
  [SETUP.md](SETUP.md#6-headless-linux-later)).
- [x] First smoke game on the Linux build, 2026-12-01: the revised bot beat VeryEasy Terran on
  Simple64 at 367 game seconds
  ([evidence](experiments/a/_evidence/smoke_linux_4.9.2_2026-12-01.txt)). Seen in it, not acted on:
  gas floats at about 500 from the fourth minute, so six gas workers are more than three gateways
  use. That is a candidate for A2, not a change before the A1 freeze.
- [x] Decide (Owen) where A1 runs: the Linux build 4.9.2 in WSL (Owen, 2026-12-03); amendment in
  the registration.
- [x] AcropolisLE added to the Linux build from the Ladder 2019 Season 2 pack, 2026-12-03; a smoke
  game on it passed ([evidence](experiments/a/_evidence/smoke_linux_4.9.2_acropolis_2026-12-03.txt)).
- [x] Fallback replay data on disk, 2026-12-01: Blizzard's 3.16.1 Pack 1 (64,396 replays) with
  the 3.16.1 Linux build, at `~/StarCraftII-3.16.1` in WSL
  (see [SETUP.md](SETUP.md#6-headless-linux-later)).
- [x] Replay playback test and parsing sweep, 2026-12-01
  ([sweep and addendum](notes/sweeps/replay_parsing_2026-12-01.md)): one 3.16.1 replay stepped
  through the raw protocol gives every observation and the player's actions as unit commands, at
  about 30 times real time; python-sc2's observer does not work on 3.16.1; the pack is indexed by
  MMR without the game (28,672 replays with both players at or above 3500, 6,420 at or above 4500).
- [ ] Imitation track, before any training: a candidate frame that names the replay subset (MMR
  floor, races, minimum length), the held-out split by replay hash, what the policy decides (the
  B1 attack-timing decision first, or more), and the baseline it must beat. The replay-to-data
  step is written to that frame, not before it.
- [ ] Try PySC2 against the 3.16.1 build on Python 3.12 (five replays), as the sweep's first
  choice; the raw-protocol probe is the fallback that already works.
- [x] Blizzard replay API trial, 2026-12-01
  ([addendum](notes/sweeps/replay_data_2026-12-01.md)): the key in `.env` works, version 4.9.2
  lists 107 packs with data (34.24 GB), one pack of 10,000 replays was downloaded, indexed and
  one replay played back on the 4.9.2 build.
- [x] All 107 version 4.9.2 packs downloaded, unpacked and indexed, 2026-12-02
  ([evidence](notes/sweeps/_evidence/replay_index_4.9.2_full_2026-12-02.txt)): 928,214 replays
  (67.5 GB) in `~/replays/4.9.2/replays`, index at `~/replays/4.9.2/index.csv` in WSL, untracked.
  Every 4.9.2 replay in the AlphaStar Unplugged lists is on disk (169,757 train, 2,254 test), so
  the held-out split is the published one. Both MMRs at or above 4500: 46,488 replays.
- [ ] Look at the 7 replays whose metadata does not parse.
- [ ] The 689 version 4.9.1 and 2,523 version 4.9.3 replays in the 4.9.2 packs need other Linux
  builds to play back; decide whether they are worth it (they are 0.3 percent of the replays).

## Target: Grandmaster strength (Owen, 2026-12-01)

The long-term target is a bot of Grandmaster strength. The Battle.net ladder is not open to us, so
the target is reached through a staircase of proxies we can measure, each step its own
pre-registered frame. A step counts only when its frame is banked in LEARNINGS.

- [x] **Step 1: the baseline.** A1 with the revised bot gives L* against built-in levels 1 to 7.
  Done 2026-12-03: L* = 4 (MediumHard), LEARNINGS #1. Levels 6 and 7 won 6/50 and 5/50.
- [ ] **Step 2: level 7** (VeryHard, the strongest non-cheating built-in AI), on both A1 maps.
- [ ] **Step 3: level 10** (CheatInsane). Published hybrids (scripted macro, learned decisions)
  have done it ([sc2-full-game-builtin](docs/research/sc2-full-game-builtin.md)).
- [ ] **Step 4: the top tier of the AI Arena ladder.** Any submission is Owen's decision.
- [ ] **Step 5: a human-referenced check.** From
  [gm-reduced-compute](docs/research/gm-reduced-compute.md): no agent below AlphaStar's compute has
  an official rank; all three such papers used invited Master, Grandmaster or professional players,
  on one race and one map, with checkpoints of 39 to 57 training days on GPU clusters (SCC's
  first Grandmaster-tier win at day 39). No source reports training to Grandmaster level on one
  machine, though match play needed only one GPU. Ladder bots have played humans in exhibitions
  (ProBots against Holyhit, 2022), but no source maps ladder Elo to human rank. So this step
  would be invited-player matches, designed when step 4 is reached.
- [ ] Re-run `fetch` for `gm-reduced-compute` when the arXiv API answers again (HTTP 403 on every
  request on 2026-12-01); its eight arXiv seeds returned nothing, and the papers cited were already
  in the cache or came through OpenAlex and Semantic Scholar.

## Frame: A1-baseline (registered 2026-12-03, at the A1 freeze)

- Question: how far up the built-in levels (1 to 7) does the scripted macro bot, version 4, win
  against Terran on Simple64 and AcropolisLE? Primary quantity L*, as defined in
  [a1_macro_vs_builtin](experiments/a/a1_macro_vs_builtin.md).
- Experiments: A1 only.
- Exits:
  - E1. The A1 batch is done and its adversary pass returns PASS or PASS_WITH_FIXES (fixes
    applied): bank L* (H1 or H0) in LEARNINGS; the frame closes.
  - E2. A kill criterion of A1 fires (K1 crash rate above 5 per cent, K2 recording controls, K3
    wins resting on one exploit): bank the kill as the result; the frame closes.
  - E3. The harness fails beyond its 3 logged restarts: the frame closes unbanked; fix, then
    register a successor frame for any rerun.
- Tripwire: three consecutive UNMOVED adversary grades within this frame trigger a frame audit.
- Expiry: 2026-12-17. With no exit by then the frame closes and Owen decides what follows.
- [x] D0, then the batch (`--full`), then the adversary pass, then E1, E2 or E3. Closed
  2026-12-03 by E1: L* = 4, banked as LEARNINGS #1.
- [ ] Optional, exploratory and post hoc (adversary fix 6): audit level 4 wins on AcropolisLE and
  level 4 losses on Simple64 frame by frame; only 1 of 35 level 4 wins was audited.

## Frame: B0-calibration (registered 2026-12-04, at the B0 freeze; CLOSED 2026-12-05, E4, unbanked)

- Question: on all 14 SMAX scenarios against the heuristic enemy, at 10 million environment steps
  and with each method's JaxMARL reference config unchanged, does MAPPO reach a different final
  win rate from IPPO? It also decides whether our SMAX pipeline is fit to judge a new method and
  which reference trainer later SMAX work starts from, as defined in
  [b0_smax_ippo_vs_mappo](experiments/b/b0_smax_ippo_vs_mappo.md) ("What the result decides").
- Experiments: B0 only.
- Exits:
  - E1. The B0 batch is done and its adversary pass returns PASS or PASS_WITH_FIXES (fixes
    applied): bank the result in LEARNINGS as "What the result decides" and "Null result plan"
    set out; the frame closes.
  - E2. A kill criterion of B0 fires (K1 crash rate above 5 per cent, K2 neither method beats
    the random policy on 2s3z): bank the kill, the pipeline failure and its cause; the frame
    closes.
  - E3. The batch cannot finish under this freeze: a planned run that has aborted on three
    separate starts gets an amendment choosing option (b) of the pre-registration (a changed
    registered treatment, which is a code change under `experiments/b`), or code under
    `experiments/b` has to change for any other reason. The frame closes unbanked; fix, then
    register a successor frame for any rerun. Three aborts alone do not close the frame: an
    amendment under option (a) (cause outside the run and fixed, restart log archived) resumes
    the same batch under this freeze.
  - E4. Owen says no-go on the GPU batch: the frame closes unbanked.
- Tripwire: three consecutive UNMOVED adversary grades within this frame trigger a frame audit.
- Expiry: 2026-12-18. With no exit by then the frame closes and Owen decides what follows.
- [x] Closed 2026-12-05 under E4: Owen said no-go on the rest of the batch after the GPU load
  broke up his live audio (NVIDIA driver DPCs, see the batch log and "Closure" in the
  pre-registration). 45 rows written (14 C1, 31 of 280 runs), not analysed; nothing banked.
  The frameless-window guard applies again.

## Frame: B0-calibration-2 (registered 2026-12-08, successor to B0-calibration)

- Question, experiments, exits E1 to E4 and tripwire: as in B0-calibration above, at the same
  freeze (`e26fa8d`). It exists because Owen chose to restart the GPU batch; the amendment is in
  [b0_smax_ippo_vs_mappo](experiments/b/b0_smax_ippo_vs_mappo.md) ("Amendment 2026-12-08").
- Expiry: 2026-12-22. With no exit by then the frame closes and Owen decides what follows.
- [x] The remaining 225 runs (`--full`), in GPU windows Owen states. Piece 3 (2026-12-08) wrote 24.
  Not run: closed below.
- [x] Closed 2026-12-08 under E4: Owen said no-go on the rest of the batch after a review of what
  the result would be used for (see "Closure (2026-12-08)" in the pre-registration). 69 rows
  written (14 C1, 55 of 280 runs, all IPPO), not analysed; nothing banked. The frameless-window
  guard applies again.

## Candidate frames (not registered)

- [x] **A1: macro bot vs built-in difficulties.** Banked as LEARNINGS #1 (2026-12-03).
  [a1_macro_vs_builtin](experiments/a/a1_macro_vs_builtin.md) (Terran levels 1 to 7, Simple64 and
  AcropolisLE, 50 games per level). Done: draft, harness, pre-run adversary pass with fixes,
  re-check (PASS_WITH_FIXES), its four blocking fixes. Runs on the Linux build 4.9.2 (Owen, 2026-12-03),
  both maps installed. Pre-freeze adversary pass waived (Owen, 2026-12-03). FROZEN 2026-12-03;
  now under the A1-baseline frame above.
  Bot revised 2026-12-01 before any game (the scaffold bot mined no gas, so it could not make
  Stalkers, and it attacked one unit at a time): assimilators and wave attacks added, recorded in
  the registration under "Bots under test". The revision has had no adversary pass; it has played
  one smoke game (a win, see Setup above).
- [ ] **Bot version 5 toward level 7.** [Development plan](notes/plans/bot_v5_toward_level7_2026-12-03.md).
  - [x] Merge the economy changes and verify the Probe cap and Warpgate behavior in the
    [development log](notes/plans/bot_v5_devgames.md). The merged economy won four of six
    development games across both A1 maps, with both losses at VeryHard.
  - [x] Test base defense, a 25% wave retreat rule, and a one-Assimilator opening on development
    seeds. Keep these changes and the 30-ready-supply launch threshold after the 44-supply trial.
  - [x] Test Forge +1 after the natural. Both schedules lost on both development seeds and the
    upgrade was unavailable for the first engagements.
  - [ ] Review the later VeryHard fights for opportunities to improve combat control or add tech.
    Test the next change on development seeds across both maps.
  - [ ] Check in replays whether base defense pins the army (PR 14 review, unconfirmed). Any
    armed non-worker within 18 of a Nexus recalls a deployed wave and holds every unit at home
    while it stays visible. That includes air units, and a cloaked Banshee with no detection
    could hold the army indefinitely. Seed 643 opens with a Banshee.
  - [ ] Check whether defenders engage threats on the far side of a Nexus (PR 14 review,
    unconfirmed). They attack-move to the rally point 6 behind the Nexus, not to the threat.
    Game 20 lost the natural 1:25 earlier with defense on, which is one game.
  - [ ] Draft candidate A3 with paired v4 and v5 games on fresh seeds at levels 5 to 7. Report
    paired win-rate differences per level. Decide how A2 fits before registration. Measure a new
    L* in a separate consecutive-level ladder evaluation for the frozen v5 bot.
- [ ] **A2: attack-threshold sweep.** On development seeds only, at the lowest level A1 fails:
  which fixed army-supply threshold wins most? A fixed grid of thresholds named in advance,
  multiple-comparison correction across them. Output: one tuned threshold, frozen. Exit: no
  threshold beats 30 beyond noise (a result: the default stands).
- [x] **B0: SMAX calibration.** Registered as a frame (2026-12-04).
  [b0_smax_ippo_vs_mappo](experiments/b/b0_smax_ippo_vs_mappo.md) (JaxMARL reference IPPO vs MAPPO,
  all 14 SMAX scenarios, 10 seeds). Done: draft, vendored trainers, harness, hook validation, pre-run
  adversary pass with fixes, re-check (PASS_WITH_FIXES), its eight blocking fixes, CPU evidence
  at `bbba934`, pilot passed 2026-12-03 (attempt 2), the short pre-freeze adversary pass
  ([report](experiments/b/_b0_smax_ippo_vs_mappo_preRun_prefreeze_adversary.md), PASS_WITH_FIXES)
  and the abort-rule change it led to (2026-12-04). That change touched code under
  `experiments/b`, so the evidence was voided. The hook-validation, CPU-smoke and quick outputs were
  regenerated at `3d56770` on 2026-12-04, and the GPU pilot passed at `26eb6b1` the same day
  (attempt 3). Frozen 2026-12-04 at `e26fa8d`; registered as the B0-calibration frame above.
  - [x] Regenerate the B0 pilot evidence at the commit that holds the abort-rule change. The CPU
    checks (`--hook-validate`, `--cpu-smoke`, `--quick`) are done at `3d56770`; the GPU pilot
    passed at `26eb6b1` (2026-12-04, attempt 3, batch estimate 26.6 h).
- [ ] **B1: does learning when to attack beat the best fixed threshold?** Candidate: the macro
  bot with the attack decision learned; everything else (production, unit control) identical to
  the baseline. Baseline: the same bot with the A2 threshold. Both frozen before evaluation.
  Evaluation: fresh seeds, the A2 level, the two A1 maps plus one map that neither A2 nor
  training touched, reported separately so the transfer result is visible. Primary: paired
  difference in win rate with an interval. Before the freeze, the registration must state the
  smallest gain worth the added complexity and how games are paired (same seed, map and
  opponent for both bots). Kill: the interval rules out that gain. Needs A1 (the level) and A2
  (the baseline) first, and a prior-art sweep on learned attack timing. Interface and prior art:
  [docs/prior-art.md](docs/prior-art.md#b1-summary-interface-and-first-learned-policy-2026-12-01).

## Design decisions from review (2026-12-01)

Drafts and the decision on each:
[notes/reviews/design_proposals_2026-12-01.md](notes/reviews/design_proposals_2026-12-01.md).

- [x] **A1 per-map reporting** (approved): in the registration and the harness.
- [x] **B0 decision rule** (revised, then applied): in the registration and the summary. If the
  pipeline is not fit (K1 or K2 fired, or a method is not above the random floor on 2s3z), no
  trainer is chosen at all. If it is fit: the sign of D picks the trainer for a meaningful
  difference, and IPPO is the fallback for a practically equivalent or uncertain result.
- [x] **A2 and B1 direction** (approved): the two candidate frames above are reworded.
- [x] **B0 batch go or no-go (Owen):** go for piece 1 (2026-12-04); no-go on the rest (2026-12-05), frame closed under E4.

## Adversary re-check (2026-12-01): blocking fixes applied

Both PASS_WITH_FIXES, grade MOVED; reports
[A1](experiments/a/_a1_macro_vs_builtin_preRun_recheck_adversary.md) and
[B0](experiments/b/_b0_smax_ippo_vs_mappo_preRun_recheck_adversary.md). All twelve blocking
fixes are applied (2026-12-01). The fixes have not had an adversary pass of their own. Lines
marked "design call" are choices made in the main loop, for Owen to overrule.

- [x] **A1-1:** `--full --restart` needs `--reason`, logs the wins, losses, ties, undecided and
  crashes of every discarded row, and is capped. Design call: at most 3 restarts per batch, then
  a dated amendment.
- [x] **A1-2:** every row of a partial file is validated. Design call: a torn last row is a game
  that did not finish; it is dropped, its stage replayed, and `torn_rows=1` logged.
- [x] **A1-3:** the frozen game version (the base build folder name) is enforced at preflight.
  Design call: every game's ping build must equal the one D0 recorded, or the batch aborts.
- [x] **A1-4:** wording reconciled. D0 now compares both start positions (code changed). Design
  call: no wall-clock watchdog; "timeout" means an error python-sc2 raises, and a hung game is a
  harness failure. Median game length and wins within 15 minutes are now computed. The C3 audit
  table has a tracked home and a one-line rubric.
- [x] **B0-R1:** `--hook-validate`, `--cpu-smoke` and `--quick` re-run in the WSL venv on CPU at
  commit `bbba934` (after the review fixes below); each evidence file names its commit. Re-run them if code under
  `experiments/b` changes before the pilot (the gate refuses otherwise). Regenerated at
  `3d56770` on 2026-12-04; the pilot passed at `26eb6b1` the same day.
- [x] **B0-R2:** hook validation is a gate: `--pilot` and `--full` refuse without a passing file
  recorded at the same code.
- [x] **B0-R3:** a run that ends in NaN or with an inconsistent hook count is restarted, up to
  twice, as registered; a NaN win rate fails the hook check.
- [x] **B0-R4:** the pilot evidence is checked for content (the planned runs, GPU backend, one
  driver, the frozen driver and wall-clock, a real date).
- [x] **B0-R5:** rows are validated at every start of `--full` and in `summarise`.
- [x] **B0-R6:** wording: the null plan needs a fit pipeline, K1 is judged after the batch, the
  margin's endpoints are stated, resume means the same freeze commit. Design call: the
  failure-to-learn reading of "below 50 per cent" applies only to the eight mirror scenarios
  (taking smacv2 as symmetric in expectation is our reading, not sourced).
- [x] **B0-R7:** a GPU resource error aborts the batch and never becomes a row. Design call: the
  pilot gains a memory probe M0 (both methods on 27m_vs_30m and smacv2_20_units, two updates at
  the registered sizes, the full 1,024 evaluation episodes).
- [x] **B0-R8:** design call: performance profiles are removed from the registration. The C4
  summary is computed from the sidecar files and saved with the summary in
  `_evidence/b0_summary.json`.
- [x] A review of pull request 4 reproduced eleven defects in these fixes (two of them would
  have cost a whole B0 batch: a finished batch could not write its summary, and a truncated
  results file passed validation). All eleven are fixed with regression tests. Design calls
  made there: a results file with an incomplete last record is refused and repaired by hand as
  a logged step; `--full` needs at least the memory fraction the M0 probe passed at; every
  pilot attempt is kept under a `prev` name; a fresh A1 batch rotates the earlier batch's
  restart log.
- [x] A second review of pull request 4 found five more defects in those fixes (a write cut
  between CR and LF, an unreadable stale sidecar stopping the summary, an unplanned game
  accepted when it also failed the ping rule, a Versions folder the launcher cannot resolve,
  pilot evidence lost on a missing dependency). All five are fixed; each regression test was
  run against the old code and failed there.
- [ ] Non-blocking items from both reports (A1 5 to 10, B0 R9 to R12) are open; see the reports.
- [x] A short adversary pass on the B0 fixes before the B0 freeze (its batch is over 8 hours).
  Waived for A1 by Owen on 2026-12-03 under the new freeze rule in [CLAUDE.md](CLAUDE.md).
  Done for B0 on 2026-12-04, PASS_WITH_FIXES, with an addendum on the stricter abort rule:
  [report](experiments/b/_b0_smax_ippo_vs_mappo_preRun_prefreeze_adversary.md).

## Open: harness review (2026-12-01)

From [notes/reviews/harness_review_2026-12-01.md](notes/reviews/harness_review_2026-12-01.md);
ids H1 to H14 are defined there, and its last section records what was fixed and how. Both
registrations are drafts, so none of this needed an amendment.

- [x] **H1 (blocks the B0 freeze):** pilot writes `C3_repeat`, the freeze gate parses only `C3`.
- [x] **H2:** B0 K2 in code (more than half of 14 scenarios) differs from the registration (2s3z).
- [x] **H3:** A1 `--full` did not read the determinism file. Now it must record two finished games
  at the freeze code; a D0 that differs is still accepted, as the registration says.
- [x] **H4:** neither freeze gate detects an edit to the registration text after the freeze.
- [x] **H5:** entailment verdict not tied to the claim text; `render` trusts a stored `verified`.
- [x] **H6:** cache not pinned to a tracked manifest (13 of 31 cited docs differ from the run
  record, 2 are absent from it); arXiv PDFs fetched without a version.
- [x] **H7:** `tiers_allowed` not enforced; `sc2-full-game-builtin` renders 3 grey claims.
- [x] **H8:** surveyor agent has no Bash, so it cannot run the research pipeline.
- [x] **H9:** no mechanical check for gate 11 (LEARNINGS needs an adversary PASS) or for
  hand-edited rendered pages.
- [x] **H10 (Owen):** the frameless-window guard in [OPERATIONS.md](OPERATIONS.md) allows only
  standing lanes while no frame is registered, yet four literature questions and two harnesses
  were built in that window. Decide which setup work is allowed before an experiment is
  registered: register a setup frame, or reword the guard to allow sweeps and drafting. Decided
  2026-12-03: the guard is reworded in [OPERATIONS.md](OPERATIONS.md) to allow setup work and
  development-seed runs; evaluation games and banking still need a frozen registration.
- [x] **H11 to H14:** A1 restart path (`--full --restart`), B0 environment hash recomputed at
  `--full`, B0 `restarts` and `head_commit` columns, B0 C3 comparison must have run.
- [x] B0 `--quick` re-run in the WSL venv (CPU only) after the H13 and H14 edits, 2026-12-01: all
  checks passed, output identical to the tracked `b0_quick.txt`.

## Open: literature

- [x] Fill [docs/prior-art.md](docs/prior-art.md) (Nature paper, AlphaStar presentation, MARL book,
  Zeta process). AlphaStar claims verified against the author manuscript 2026-11-30.
- [x] Research pipeline ported from synapse ([research/README.md](research/README.md)).
- [x] Ran `alphastar-league` through all rounds: [83 checked claims](docs/research/alphastar-league.md).
- [x] Semantic Scholar key in `.env` (2026-12-01); both questions re-fetched with it and new
  sources added to the claims.
- [x] Full text of Huang et al. 2023 (NeurIPS, opponent-aware league) and Li and Liu 2025
  (Algorithms, SMAC meta-analysis) cached from their open-access PDFs (Owen's OK, 2026-12-01) and
  run through a claims round. Their tables are mostly too garbled in the text layer to quote; the
  gaps are in each page's open questions.
- [x] Ran `smac-testbeds`: [92 checked claims](docs/research/smac-testbeds.md) on SMAC, SMACv2, SMAX,
  SMAClite, MAPPO on SMAC, SMAC+, HLSMAC and StarCraft+.
- [x] Ran `sc2-full-game-builtin`: [48 checked claims](docs/research/sc2-full-game-builtin.md) on
  SC2LE, TStarBots, Pang 2018, Liu 2022, TStarBot-X and SCC against the built-in AI.
- [x] Ran `marl-evaluation`: [35 checked claims](docs/research/marl-evaluation.md) from Agarwal 2021,
  Gorsane 2022 and Singh 2023.
- [x] AlphaStar Nature supplementary pseudocode and architecture text appended to the Nature doc
  with `supp:` (Owen's OK, 2026-12-01); 17 pseudocode claims on matchmaking, checkpoints and losses.
  The replays in the supplement were not kept.
- [x] python-sc2 README cached as a grey source (pinned commit); 3 "reported by" claims.
- [x] First sweep note: [existing code and materials](notes/sweeps/existing_work_2026-11-30.md).
- [ ] Decide on ares-sc2 (MIT, but requires GPL-3.0 cython-extensions-sc2) before any bot upload.

## Standing lanes

- [ ] Gate green after every change (`uv run python tools/run_all_checks.py`).
- [ ] Re-check the pinned `burnysc2` version and SC2 game version before each evaluation batch.
