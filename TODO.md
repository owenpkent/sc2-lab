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
- [ ] Later: the headless Linux SC2 build in WSL (see [SETUP.md](SETUP.md#6-headless-linux-later)).

## Candidate frames (not registered)

- [ ] **A1: macro bot vs built-in difficulties.**
  [a1_macro_vs_builtin](experiments/a/a1_macro_vs_builtin.md) (Terran levels 1 to 7, Simple64 and
  AcropolisLE, 50 games per level). Done: draft, harness, pre-run adversary pass with fixes. To do:
  adversary re-check, install SC2 and maps, then the freeze sequence in the registration.
- [ ] **A2: attack-threshold sweep.** On development seeds only, at the lowest level A1 fails:
  which fixed army-supply threshold wins most? A fixed grid of thresholds named in advance,
  multiple-comparison correction across them. Output: one tuned threshold, frozen. Exit: no
  threshold beats 30 beyond noise (a result: the default stands).
- [ ] **B0: SMAX calibration.**
  [b0_smax_ippo_vs_mappo](experiments/b/b0_smax_ippo_vs_mappo.md) (JaxMARL reference IPPO vs MAPPO,
  all 14 SMAX scenarios, 10 seeds). Done: draft, vendored trainers, harness, hook validation, pre-run
  adversary pass with fixes. To do: adversary re-check, pilot when the GPU is free, then freeze.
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
- [ ] **B0 batch go or no-go (Owen):** after the pilot, accept or refuse its wall-clock estimate.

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
- [ ] **H10 (Owen):** the frameless-window guard in [OPERATIONS.md](OPERATIONS.md) allows only
  standing lanes while no frame is registered, yet four literature questions and two harnesses
  were built in that window. Decide which setup work is allowed before an experiment is
  registered: register a setup frame, or reword the guard to allow sweeps and drafting.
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
