# TODO

Open work only. Check items off, then on a compaction pass rotate checked items verbatim into
`TODO_ARCHIVE.md` under `## Compaction <date>`. Headings cite LEARNINGS numbers.

## Setup (blocked on Owen)

- [ ] Install StarCraft II (Battle.net, free Starter Edition) and set `SC2PATH` if non-default
  ([SETUP.md](SETUP.md)).
- [ ] Download the ladder map pack into `<SC2>/Maps` and confirm `run_local.py` finds a map.
- [ ] First smoke game: `scripts/run_local.py --difficulty veryeasy`; only when Owen says go.

## Candidate frames (not registered)

- [ ] **A1: macro bot vs built-in difficulties.** Win rate of `ProtossMacroBot` against each built-in
  race and difficulty on a fixed map pool. Needs a prior-art sweep and a pre-registration first.
- [ ] **A2: attack-threshold sweep.** Does the army supply threshold change win rate beyond noise?
  Multiple-comparison correction across thresholds.
- [ ] **B1: first learned policy.** Choose the interface (python-sc2 raw API vs a gym wrapper) after the
  sweep of prior art.

## Open: literature

- [ ] Fill [docs/prior-art.md](docs/prior-art.md) (Nature paper, AlphaStar presentation, MARL book,
  Zeta process).
- [ ] First sweep note in `notes/sweeps/` (create the directory when the first sweep lands).

## Standing lanes

- [ ] Gate green after every change (`uv run python tools/run_all_checks.py`).
- [ ] Re-check the pinned `burnysc2` version and SC2 game version before each evaluation batch.
