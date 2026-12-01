# TODO

Open work only. Check items off, then on a compaction pass rotate checked items verbatim into
`TODO_ARCHIVE.md` under `## Compaction <date>`. Headings cite LEARNINGS numbers.

## Setup (blocked on Owen)

- [ ] Install StarCraft II (Battle.net, free Starter Edition) and set `SC2PATH` if non-default
  ([SETUP.md](SETUP.md)).
- [ ] Download the ladder map pack into `<SC2>/Maps` and confirm `run_local.py` finds a map.
- [ ] First smoke game: `scripts/run_local.py --difficulty veryeasy`; only when Owen says go.
- [ ] Later: WSL 2 for the headless Linux SC2 build and JAX/SMAX (Owen not ready, 2026-11-30;
  see [SETUP.md](SETUP.md#6-headless-linux-later)).

## Candidate frames (not registered)

- [ ] **A1: macro bot vs built-in difficulties.** Win rate of `ProtossMacroBot` against each built-in
  race and difficulty on a fixed map pool. Needs a prior-art sweep and a pre-registration first.
- [ ] **A2: attack-threshold sweep.** Does the army supply threshold change win rate beyond noise?
  Multiple-comparison correction across thresholds.
- [ ] **B1: first learned policy.** Choose the interface (python-sc2 raw API vs a gym wrapper) after the
  sweep of prior art.

## Open: literature

- [x] Fill [docs/prior-art.md](docs/prior-art.md) (Nature paper, AlphaStar presentation, MARL book,
  Zeta process). AlphaStar claims verified against the author manuscript 2026-11-30.
- [x] Research pipeline ported from synapse ([research/README.md](research/README.md)).
- [x] Ran `alphastar-league` through all rounds: [55 checked claims](docs/research/alphastar-league.md).
- [x] Semantic Scholar key in `.env` (2026-12-01); both questions re-fetched with it and new
  sources added to the claims.
- [ ] Huang et al. 2023 (opponent-aware league) and Li 2025 (SMAC meta-analysis) are cached as
  abstracts only. No arXiv copy of either (checked 2026-12-01); both are open access as PDFs:
  Huang, NeurIPS 2023, DOI 10.52202/075280-2060, papers.neurips.cc; Li and Liu, Algorithms
  18(10):653, DOI 10.3390/a18100653, mdpi.com. Needs Owen's OK to download, then
  `add <slug> pdf:<path> --as doi:<doi>` and a claims round.
- [x] Ran `smac-testbeds`: [54 checked claims](docs/research/smac-testbeds.md) on SMAC, SMACv2 and SMAX.
- [x] First sweep note: [existing code and materials](notes/sweeps/existing_work_2026-11-30.md).
- [ ] Decide on ares-sc2 (MIT, but requires GPL-3.0 cython-extensions-sc2) before any bot upload.

## Standing lanes

- [ ] Gate green after every change (`uv run python tools/run_all_checks.py`).
- [ ] Re-check the pinned `burnysc2` version and SC2 game version before each evaluation batch.
