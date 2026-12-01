# PHASE_STATE

Navigation only; [experiments/LEARNINGS.md](experiments/LEARNINGS.md) is the canonical finding record.
KEEP TO ROUGHLY ONE SCREEN. Amend "Current state" in place; rotate superseded paragraphs verbatim to
`PHASE_STATE_ARCHIVE.md` (create it on first rotation).

## Current state (2026-11-30)

**Scaffold only.** Process skeleton ported from quant-research, a minimal Protoss macro bot
(`bots/protoss_macro.py`), local runner, AI Arena ladder entry, tests. StarCraft II is not installed, no
game has been played, no frame is registered, LEARNINGS is empty.

**Frameless-window guard in force.** Next decision (Owen): install StarCraft II ([SETUP.md](SETUP.md)),
then register the first frame (a prior-art sweep, then a baseline pre-registration for the macro bot vs
built-in difficulties).

## Last verified state

- Tests: `uv run python tools/run_all_checks.py` (2026-11-30): ruff, pytest, style gate all passing.
- Last LEARNINGS: none yet (next is #1).
- Git: `main`, local only, no remote.

## Falsifiability triggers (live)

- Three consecutive UNMOVED adversary grades within one frame trigger a frame audit.
- Any held-out win rate that beats its training or development win rate by more than the noise
  interval is treated as a leak (shared seeds, shared opponents, a changed map pool) until shown otherwise.

## How to update

At session end: amend Current state, refresh Last verified state (tests, last LEARNINGS #, git), rotate
anything superseded to the archive with `## Rotated <date> (<why>, at <SHA>)`.
