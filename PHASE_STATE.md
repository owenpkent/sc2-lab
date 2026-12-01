# PHASE_STATE

Navigation only; [experiments/LEARNINGS.md](experiments/LEARNINGS.md) is the canonical finding record.
KEEP TO ROUGHLY ONE SCREEN. Amend "Current state" in place; rotate superseded paragraphs verbatim to
`PHASE_STATE_ARCHIVE.md` (create it on first rotation).

## Current state (2026-11-30)

**Scaffold plus literature.** Process skeleton ported from quant-research, a minimal Protoss macro bot
(`bots/protoss_macro.py`), local runner, AI Arena ladder entry, tests. AlphaStar claims in
[docs/prior-art.md](docs/prior-art.md) are verified against the author manuscript. A research pipeline
adapted from Owen's synapse repo ([research/README.md](research/README.md)) makes claim-checked pages;
four questions have run through all rounds: [alphastar-league](docs/research/alphastar-league.md)
(83 claims), [smac-testbeds](docs/research/smac-testbeds.md) (92 claims),
[sc2-full-game-builtin](docs/research/sc2-full-game-builtin.md) (45 claims) and
[marl-evaluation](docs/research/marl-evaluation.md) (35 claims). They point to SMAX on the GPU as the
first MARL testbed, show full-game agents beating the built-in AI up to level 10 with scripted macro
plus learned parts, and give the reporting standard (IQM, stratified bootstrap intervals) for B1. An existing-work sweep is in
[notes/sweeps/](notes/sweeps/existing_work_2026-11-30.md). Lecture audio and transcripts are held
locally, untracked.

StarCraft II is not installed, no game has been played, LEARNINGS is empty. WSL 2 is installed
(2026-12-01; Ubuntu 26.04, RTX 5090 visible, capped at 16 threads and 32 GB). The first
frame is drafted, not frozen: [a1_macro_vs_builtin](experiments/a/a1_macro_vs_builtin.md) (macro bot
vs Terran built-in levels 1 to 7, two maps, 50 games per level). A second draft,
[b0_smax_ippo_vs_mappo](experiments/b/b0_smax_ippo_vs_mappo.md), calibrates the SMAX pipeline.

**Frameless-window guard in force.** Next decisions (Owen): install StarCraft II ([SETUP.md](SETUP.md)) and
freeze A1, or set up JAX and SMAX inside WSL for B-track MARL work. The Semantic Scholar key is in
place (`.env`, 2026-12-01).

## Last verified state

- Tests: `uv run python tools/run_all_checks.py` (2026-12-01): ruff, pytest (30 tests), style gate
  all passing.
- Last LEARNINGS: none yet (next is #1).
- Git: `main`, public at github.com/owenpkent/sc2-lab.

## Falsifiability triggers (live)

- Three consecutive UNMOVED adversary grades within one frame trigger a frame audit.
- Any held-out win rate that beats its training or development win rate by more than the noise
  interval is treated as a leak (shared seeds, shared opponents, a changed map pool) until shown otherwise.

## How to update

At session end: amend Current state, refresh Last verified state (tests, last LEARNINGS #, git), rotate
anything superseded to the archive with `## Rotated <date> (<why>, at <SHA>)`.
