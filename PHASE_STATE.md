# PHASE_STATE

Navigation only; [experiments/LEARNINGS.md](experiments/LEARNINGS.md) is the canonical finding record.
KEEP TO ROUGHLY ONE SCREEN. Amend "Current state" in place; rotate superseded paragraphs verbatim to
`PHASE_STATE_ARCHIVE.md` (create it on first rotation).

## Current state (2026-12-05)

**First banked result (2026-12-03): LEARNINGS #1.** A1 is done: the scripted macro bot (version 4)
reaches L* = 4 (MediumHard) against the Terran built-in AI on the Linux build 4.9.2, 35/50 at level
4 [0.562, 0.809], three wins above the bar and map-dependent; levels 6 and 7 are won 6/50 and 5/50.
Frame A1-baseline closed by E1; staircase step 1 done. Next staircase step: level 7 on both maps.

**V5 regression found (2026-12-05).** Development games (not a registered evaluation) show v5 lost
its Harder wins at commit `ef123fa`: `0385fb8` wins 8 of 20 against Harder on AcropolisLE, today's
code 0 of 20 (Fisher p = 0.003), and no commit since recovers. The Nexus mineral reservation is
the main suspect, the warp-in rewrite a weaker one. Games do not replay from their seed, so every
configuration now gets 10 or more games. New switches built on branch `bot-v5-attack-paths` (attack
paths, micro, ball, caution, tech; all off by default) are untested beyond a few games. Next: rebuild
from `0385fb8` and add the later changes back one at a time ([TODO.md](TODO.md),
[development log](notes/plans/bot_v5_devgames.md)). B0 was dropped the same day (frame closed
under E4 on branch `b0-gpu-pilot`, PR 21): the GPU load broke up Owen's live audio.

**V5 in development (2026-12-03).** The economy changes merged in PR 13. The follow-up adds base
defense, wave retreat after 25% losses, and one Assimilator until the natural is ready. The
six-game merged economy check won both Hard and both Harder games and lost both VeryHard games.
Playback confirmed Gateway morphs, warp-ins, and the 44-Probe cap including queued orders. The
one-Assimilator opening improved the early hold on Simple64 VeryHard seed 642. Later tests of a
44-supply attack and Forge +1 also lost, so the follow-up keeps the 30-supply launch threshold.
See the [development log](notes/plans/bot_v5_devgames.md) and
[v5 plan](notes/plans/bot_v5_toward_level7_2026-12-03.md). A3 is still a candidate.

**Scaffold plus literature.** Process skeleton ported from quant-research, a minimal Protoss macro bot
(`bots/protoss_macro.py`), local runner, AI Arena ladder entry, tests. AlphaStar claims in
[docs/prior-art.md](docs/prior-art.md) are verified against the author manuscript. A research pipeline
adapted from Owen's synapse repo ([research/README.md](research/README.md)) makes claim-checked pages;
five questions have run through all rounds: [alphastar-league](docs/research/alphastar-league.md)
(83 claims), [smac-testbeds](docs/research/smac-testbeds.md) (92 claims),
[sc2-full-game-builtin](docs/research/sc2-full-game-builtin.md) (48 claims),
[marl-evaluation](docs/research/marl-evaluation.md) (35 claims) and
[gm-reduced-compute](docs/research/gm-reduced-compute.md) (63 claims). The first four point to SMAX on the GPU as the
first MARL testbed, show full-game agents beating the built-in AI up to level 10 with scripted macro
plus learned parts, and give the reporting standard (IQM, stratified bootstrap intervals) for B1; the
B1 reading is summarised in [docs/prior-art.md](docs/prior-art.md#b1-summary-interface-and-first-learned-policy-2026-12-01).
An existing-work sweep is in
[notes/sweeps/](notes/sweeps/existing_work_2026-11-30.md). Lecture audio and transcripts are held
locally, untracked.

**Target: Grandmaster strength (Owen, 2026-12-01)**, approached by a staircase of measurable
proxies in [TODO.md](TODO.md): A1 baseline, level 7, level 10, the AI Arena top tier, then a
human-referenced check. The fifth page shows why: human-level results below AlphaStar's compute
exist (TStarBot-X, SCC, Huang 2023), each with human matches on one race and one map, from
checkpoints of 39 to 57 training days on a GPU cluster, and none trained on one machine
([summary](docs/prior-art.md#grandmaster-target-what-less-compute-has-reached-2026-12-01)).

StarCraft II is not installed on Windows; A1's 350 evaluation games ran on the Linux build. WSL 2 is installed
(Ubuntu 26.04, RTX 5090 visible, capped at 16 threads and 32 GB) with JAX and JaxMARL in
`~/venvs/marl`; a SMAX smoke test passes on the GPU. The headless Linux game (build 4.9.2) is
installed there at `~/StarCraftII` and has played three smoke games (the revised bot beat VeryEasy
twice on Simple64, about 60 times real time, and once on AcropolisLE, 9.4 s of wall-clock with
the game length not recorded). Blizzard's 3.16.1 replay pack (64,396 human replays) and its
game build are on disk at `~/StarCraftII-3.16.1`; one replay has been played back through the
raw protocol and the pack is indexed by MMR
([parsing sweep](notes/sweeps/replay_parsing_2026-12-01.md)). Blizzard's replay API works with
Owen's developer key: version 4.9.2 lists 107 packs with data (34 GB), a trial pack of 10,000
replays is indexed and one replay played back on the 4.9.2 build, and all 107 packs are on disk, unpacked and indexed (2026-12-02: 928,214 replays, every 4.9.2 replay of the AlphaStar Unplugged train and test lists among them); a replay-data sweep
([notes/sweeps/](notes/sweeps/replay_data_2026-12-01.md)) sizes the human replay sources.

The A1 registration and exploratory history are in
[a1_macro_vs_builtin](experiments/a/a1_macro_vs_builtin.md). Earlier phase notes are in the
[archive](PHASE_STATE_ARCHIVE.md). The open calibration work is B0.

- [b0_smax_ippo_vs_mappo](experiments/b/b0_smax_ippo_vs_mappo.md): JaxMARL reference IPPO vs MAPPO on
  all 14 SMAX scenarios, 10 seeds. Vendored trainers pinned by sha256; the eval hook is validated on
  CPU at commit `bbba934` and that is now a gate. The pilot passed on 2026-12-03 (attempt 2;
  [evidence](experiments/b/_evidence/b0_pilot.txt)): about 5 minutes per run on 2s3z, a rough
  batch estimate of 23.5 h from those runs only. The hook-validation, CPU-smoke and quick
  outputs were regenerated at `3d56770` on 2026-12-04 (after the abort-rule change); the pilot
  evidence is still void pending a GPU run. Next: the GPU pilot (Owen's go-ahead), then the freeze.

**Frameless-window guard in force** (reworded 2026-12-03: setup and development-seed runs allowed).
Next: A1 is banked (LEARNINGS #1); for B0, the GPU pilot
(CPU evidence regenerated at `3d56770`, 2026-12-04; pilot evidence still void), the freeze, and Owen's go or no-go on the B0 batch (roughly 23.5 h of GPU from 2s3z timings, shared with Unreal renders). The adversary re-check
ran on 2026-12-01 (CPU only): [A1](experiments/a/_a1_macro_vs_builtin_preRun_recheck_adversary.md) and
[B0](experiments/b/_b0_smax_ippo_vs_mappo_preRun_recheck_adversary.md) are both PASS_WITH_FIXES,
grade MOVED. All twelve blocking fixes are applied (four for A1; one blocking the B0 pilot and
seven the B0 freeze), with the design calls listed in [TODO.md](TODO.md) for Owen to overrule;
the fixes have had no adversary pass of their own, and two reviews of pull request 4 found sixteen
defects in them, all now fixed. The re-check also covered the
[harness review](notes/reviews/harness_review_2026-12-01.md) fixes: all but H10 are fixed and merged to
`main` in pull request 2 (freeze gates hash the registered text, A1 has a logged restart path, B0
checks its environment hash, pipeline verdicts are tied to their claims, a records check joined the
gate), and so are the seventeen defects three reviews of pull request 2 found in those fixes. Three
design decisions from those reviews are applied: A1 reports the per-map split beside each pooled
level, B0 registers what its result decides (the sign of D picks the trainer, only when the
pipeline is fit), and A2 and B1 are reworded as one question about attack timing. H10 is settled
(2026-12-03: the guard allows setup work and development-seed runs). Still Owen's call: the go or
no-go on the B0 batch ([TODO.md](TODO.md)).

## Last verified state

- Tests: `uv run python tools/run_all_checks.py` (2026-12-04) passed Ruff, pytest, style and
  records on `b0-prefreeze-adversary` after merging `main`. B0 `--hook-validate`, `--cpu-smoke`
  and `--quick` (WSL venv, CPU only) were regenerated and passed at commit `3d56770` on
  2026-12-04; their output is in [experiments/b/_evidence/](experiments/b/_evidence/b0_quick.txt).
  The pilot evidence is still void pending a GPU run.
- Last LEARNINGS: #1 (A1 baseline, 2026-12-03).
- Git: `main`, public at github.com/owenpkent/sc2-lab. Changes land through a branch and a pull
  request; GitHub deletes a branch when its pull request merges.

## Falsifiability triggers (live)

- Three consecutive UNMOVED adversary grades within one frame trigger a frame audit.
- Any held-out win rate that beats its training or development win rate by more than the noise
  interval is treated as a leak (shared seeds, shared opponents, a changed map pool) until shown otherwise.

## How to update

At session end: amend Current state, refresh Last verified state (tests, last LEARNINGS #, git), rotate
anything superseded to the archive with `## Rotated <date> (<why>, at <SHA>)`.
