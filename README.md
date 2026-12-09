# sc2-lab

A research lab for StarCraft II bots on [python-sc2](https://github.com/BurnySc2/python-sc2) (`burnysc2`),
run with pre-registered experiments, adversary review and a numbered findings log. The process is ported
from `quant-research`, which was ported from the original Zeta process (see [OPERATIONS.md](OPERATIONS.md)).

## Status

One result is banked: the scripted Protoss macro bot, version 4
([bots/protoss_macro.py](bots/protoss_macro.py)), reaches level 4 (MediumHard) of the Terran
built-in AI over 350 pre-registered games
([LEARNINGS #1](experiments/LEARNINGS.md)). Version 5 ([bots/protoss_v5.py](bots/protoss_v5.py)) is
in development toward level 7 and has not been evaluated. Games run on the headless Linux build
4.9.2 inside WSL; StarCraft II is not installed on Windows. SMAX (JAX) runs on the GPU inside WSL
for the B0 calibration experiment, which is not banked. [PHASE_STATE.md](PHASE_STATE.md) holds the
current state.

Included: both bots, a single-game runner ([scripts/run_local.py](scripts/run_local.py)), a batch
runner for development games ([scripts/dev_batch.py](scripts/dev_batch.py)), a replay viewer
([scripts/replay_view/](scripts/replay_view/)), a results board
([scripts/report/results_board.py](scripts/report/results_board.py)), an AI Arena entry (`run.py`,
`ladder.py`), two experiments with harnesses and adversary reports
([experiments/README.md](experiments/README.md)), and the process files ([CLAUDE.md](CLAUDE.md),
[PHASE_STATE.md](PHASE_STATE.md), [TODO.md](TODO.md),
[experiments/LEARNINGS.md](experiments/LEARNINGS.md)).

Literature questions run through a claim-checked research pipeline adapted from the author's synapse
repo ([research/README.md](research/README.md)): sources from arXiv, OpenAlex, Crossref and Semantic
Scholar are cached, every claim carries a verbatim quote that is checked mechanically, a second agent
judges whether the quote supports the claim, and the page in `docs/research/` is generated. Pages so
far: [AlphaStar league training](docs/research/alphastar-league.md) (83 claims),
[SMAC, SMACv2 and SMAX](docs/research/smac-testbeds.md) (92 claims),
[full-game agents against the built-in AI](docs/research/sc2-full-game-builtin.md) (48 claims),
[evaluation protocols for RL and MARL](docs/research/marl-evaluation.md) (35 claims),
[Grandmaster level with less compute](docs/research/gm-reduced-compute.md) (63 claims) and
[training versus execution](docs/research/training-vs-execution.md) (33 claims). Semantic Scholar needs a free
key in a gitignored `.env` (see [SETUP.md](SETUP.md)). Verified AlphaStar notes are in
[docs/prior-art.md](docs/prior-art.md), and a catalog of existing code, data and courses is in
[notes/sweeps/existing_work_2026-11-30.md](notes/sweeps/existing_work_2026-11-30.md).

## Run

```
uv sync
uv run pytest -q                         # no StarCraft II needed
uv run python tools/check_style.py       # style gate
uv run python tools/run_all_checks.py    # ruff + pytest + style + records
```

To play games, follow [SETUP.md](SETUP.md).

## License

MIT. See [LICENSE](LICENSE). StarCraft II, its maps and replays are Blizzard's and are not
redistributed here; API use falls under Blizzard's AI and Machine Learning License.
