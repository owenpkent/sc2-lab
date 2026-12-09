# Setup

## 1. Install StarCraft II

1. Install the Battle.net app from Blizzard and create a free account.
2. Install StarCraft II from Battle.net. The free Starter Edition is enough for the bot API.
3. Default Windows path is `C:\Program Files (x86)\StarCraft II`. If you installed elsewhere, set the
   `SC2PATH` environment variable to the install folder (the one containing `Versions` and `Maps`):

```
setx SC2PATH "D:\Games\StarCraft II"
```

Open a new terminal afterwards. python-sc2 also finds the default path automatically.

## 2. Maps

python-sc2 looks for maps in `<SC2>/Maps`. Create the folder if missing.

- Blizzard ladder map packs: https://github.com/Blizzard/s2client-proto#map-packs (zip files, passworded
  with `iagreetotheeula`, which also means you accept the AI and Machine Learning License).
- AI Arena ladder maps: https://aiarena.net (the maps page lists the current pool).

Unzip so files sit at `<SC2>/Maps/<MapName>.SC2Map` (or in a subfolder; `maps.get("AcropolisLE")` searches
subfolders). Do not commit maps to this repo.

## 3. Python environment (uv)

```
uv sync                      # Python 3.12 venv, burnysc2, dev tools
uv run pytest -q             # tests, no StarCraft II needed
uv run ruff check .          # lint
uv run python tools/check_style.py       # style gate (no em dash, links)
uv run python tools/run_all_checks.py    # all three
```

Optional, for the research pipeline: copy `.env.example` to `.env` (gitignored) and fill in
`S2_API_KEY`, a free Semantic Scholar key. Without it, Semantic Scholar seeds mostly fail with HTTP
429. See [research/README.md](research/README.md#semantic-scholar-key).

## 4. Play a game (needs StarCraft II)

```
uv run python scripts/run_local.py --race terran --difficulty medium --map AcropolisLE
```

On this PC the game is installed only inside WSL, so run games there (section 6), not from Windows
PowerShell, where python-sc2 stops with "SC2 installation not found". From Windows, one line:

```
wsl --exec bash -lc 'cd ~/src/sc2-lab && SC2PATH=$HOME/StarCraftII SC2_WSL_DETECT=0 .venv/bin/python scripts/run_local.py --bot v5 --race terran --difficulty hard --map AcropolisLE --seed 102'
```

`--bot` picks `v4` (default, the frozen A1 bot) or `v5` (development).

Replays are saved to `replays/` (gitignored). Run one game at a time. For v5 development use
an explicit seed from 0 to 999, excluding 1 and 999. The flag seeds the game engine. Bot choices
that use Python's random generator can vary between launches. Before playing an evaluation batch,
commit its pre-registration.

### Batches of development games

[scripts/dev_batch.py](scripts/dev_batch.py) plays a plan of development games fixed before the
first one, one game at a time, and appends one row per game to `notes/devgames/<name>.csv`
(tracked): arm, commit, seed, result, game and wall-clock length, game version and burnysc2
version. An arm is a label and a git worktree, so two commits are compared by naming two
worktrees; `--args LABEL="..."` adds run_local.py arguments to one arm. The game lives in WSL and
Linux git cannot read a Windows worktree, so on this PC the runner is started from Windows with
`--wsl` and launches each game through `wsl.exe`:

```
uv run python scripts/dev_batch.py run --wsl --name <name> --arm base=<worktree> --arm new=<worktree> --seeds 2200-2219
uv run python scripts/dev_batch.py summary notes/devgames/<name>.csv --behind 6
```

- `--dry-run` prints the plan and starts nothing. An interrupted batch resumes from its file; a
  file from a different plan, or an arm whose commit changed during the batch, is refused.
- The arms alternate which one plays a seed first. A crash or a timeout (15 minutes by default)
  is recorded and counts as a loss.
- It refuses A1's evaluation seeds (1000 to 1349) and seeds 1 and 999.
- Each game gets Python's random generator and hash seed set from the game seed, also on commits
  whose run_local.py does not do it. With that, a game replays from its seed: on 2026-12-08 the
  v5 commit `c27b8bd` played seeds 2900 to 2903 three times each (Terran Harder, AcropolisLE) and
  the three games of every seed had the same result, the same length and identical 30-second
  samples ([rows](notes/devgames/seed_replay_2026-12-08.csv)). So a repeat of a seed adds nothing;
  use more seeds. A run without the pinning was not played beside it; the earlier games that
  differed on one seed (development log, games 124 to 129) had only the engine seeded.
- `summary` prints wins with Wilson intervals per arm, the paired counts on shared seeds and a sign
  test; `--base LABEL` alone compares every other arm with that one. With `--behind N` it exits 1
  when the new arm won at least N fewer games than the base.
  These are development comparisons, not corrected for the number of comparisons made, and never
  evidence for a registered claim.

## 5. AI Arena

`run.py` and `ladder.py` follow the AI Arena template: the ladder runs `python run.py --LadderServer ...`.
To submit, zip the repo contents the bot needs (`run.py`, `ladder.py`, `bots/`) with `run.py` at the zip
root, and upload on aiarena.net. Submission is Owen's decision.

## 6. Headless Linux (later)

Large-scale training needs Blizzard's headless Linux build of StarCraft II (no graphics, fast, many
copies at once) and JAX for SMAX. On this Windows PC both run inside WSL 2, installed 2026-12-01:
WSL 3.0.5, kernel 6.18, Ubuntu 26.04 LTS, the RTX 5090 visible through the Windows NVIDIA driver (no
Linux driver inside WSL). `%UserProfile%\.wslconfig` caps WSL at 16 processors and 32 GB
(`[wsl2]`, `processors=16`, `memory=32GB`); run `wsl --shutdown` after changing it. The repo is cloned inside the
distro at `~/src/sc2-lab`; uv is installed there.

SMAX (JAX) runs from a separate venv, `~/venvs/marl` (Python 3.12), outside the repo's lock:

```
uv venv --python 3.12 ~/venvs/marl
uv pip install --python ~/venvs/marl/bin/python "jax[cuda12]" jaxmarl
```

Installed 2026-12-01: jax and jaxlib 0.12.1, jaxmarl 0.2.0, flax 0.12.12. Smoke check:
`scripts/smax_smoke.py` (JAX sees `CudaDevice(id=0)`; 64 SMAX `3m` envs reset and step). When the GPU
is shared (UE5, a game), cap JAX with `XLA_PYTHON_CLIENT_PREALLOCATE=false` and
`XLA_PYTHON_CLIENT_MEM_FRACTION=0.12` (about 4 GB) and run under `nice`.

Headless Linux game, installed 2026-12-01 at `~/StarCraftII` (`SC2PATH` is exported in
`~/.bashrc`): Blizzard's Linux package 4.9.2 from the s2client-proto README, build folder
`Versions/Base74741`, 4.0 GB unpacked. Archive `SC2.4.9.2.zip`: 3,616,928,027 bytes, sha256
`b82fc65d406c733cc27dbdd000609bb1ab46d11a0e71871290878d296f9d84e9` (deleted after unpacking).
Owen agreed to Blizzard's AI and Machine Learning License, which the archive password stands for.
First game 2026-12-01 (Owen's go): the macro bot beat VeryEasy Terran on Simple64, about 8,200 game
loops in about 6 seconds of wall-clock for one game on one core, roughly 60 times real time. Notes:

- python-sc2 under WSL assumes the game is the Windows install and launches that. Set
  `SC2_WSL_DETECT=0` (exported in `~/.bashrc`) to use the Linux build.
- The game looks for maps under `maps/` and the package ships `Maps/`: a link
  `~/StarCraftII/maps -> Maps` is in place. Redo it after a fresh unpack.
- Command, from `~/src/sc2-lab`: `SC2PATH=$HOME/StarCraftII SC2_WSL_DETECT=0 uv run python
  scripts/run_local.py --race terran --difficulty veryeasy --map Simple64 --seed 1`.

- 4.9.2 was chosen because it plays back the first-choice replay data (AlphaStar Unplugged 4.9.2
  sets, see [notes/sweeps/replay_data_2026-12-01.md](notes/sweeps/replay_data_2026-12-01.md)). A
  replay needs the build of its own game version. Each build is kept in its own folder and chosen
  with `SC2PATH`, because python-sc2 launches the highest `Versions/Base<build>` it finds.
  Blizzard offers no Linux build newer than 4.10.
- Second build and first replay data, installed 2026-12-01 at `~/StarCraftII-3.16.1` (7.5 GB):
  Linux package 3.16.1 (`Versions/Base55958`; `SC2.3.16.1.zip`, 2,816,228,767 bytes, sha256
  `f6e3948e0c37a0038541b2f186205cfcc066e4e266b68ab2a8a00ef8a816cadb`) with Blizzard's replay pack
  3.16.1 Pack 1 unpacked over it (`3.16.1-Pack_1-fix.zip`, 2,606,688,129 bytes, sha256
  `05079c9202b7bcc56c36bfbded0c047a9c5f6ad3b9d0a13aae412b3a7d8801ad`): 64,396 replays in
  `Replays/`, 4.95 GB, about 77 kB each, with the pack's `Battle.net` cache beside them. Both
  archives were deleted after unpacking. One replay has been played back on this build (see
  [notes/sweeps/replay_parsing_2026-12-01.md](notes/sweeps/replay_parsing_2026-12-01.md)). Run it
  with `SC2PATH=$HOME/StarCraftII-3.16.1`. python-sc2's observer does not work on 3.16.1; give
  the game an absolute replay path through the raw protocol. `~/Documents/StarCraft II/Replays`
  is a link to this build's `Replays` folder. The replays stay inside WSL and are never tracked
  or redistributed.
- Version 4.9.2 replays come from Blizzard's replay API (steps in the s2client-proto
  `samples/replay-api` README). It needs a client id and secret from a Blizzard developer account
  (develop.battle.net, API Access, Create Client), kept as `BLIZZARD_CLIENT_ID` and
  `BLIZZARD_CLIENT_SECRET` in the gitignored `.env` at the repo root. Packs are stored in WSL
  under `~/replays/4.9.2/` (zips in `_zips`), outside the repo. List, download, unpack and index
  them with the scripts in [scripts/replay_data/](scripts/replay_data/) (each has its command in
  its header). Do not use AlphaStar Unplugged's `get_replays.sh` with this key: it prints the
  secret and passes it on the command line.
- The package ships the map packs Ladder 2017 Season 1 to Ladder 2019 Season 1 and Melee.
  Simple64 is there; AcropolisLE (A1's second map) is not. It was added on 2026-12-03 from
  Blizzard's Ladder 2019 Season 2 pack (the season of 4.9.2), unpacked with the password by
  Python's `zipfile` with `Maps/` as the extraction root (the archive already holds the
  `Ladder2019Season2/` folder; extracting into that folder nests it twice, and `maps.get` then
  does not find the map). Result: `Maps/Ladder2019Season2/AcropolisLE.SC2Map`, sha256
  `7a2788390662e907a4359ca17dd5149fef081a45ec315443d096b637694d753f`. A smoke game on it passed.
- Ubuntu had no `unzip` and `sudo` needs a password, so the archive was unpacked with an `unzip`
  binary taken from the Ubuntu package without installing it (`apt-get download unzip`, then
  `dpkg -x` into a scratch folder). The archive does not carry Unix permissions: run
  `chmod +x "$SC2PATH"/Versions/Base*/SC2_x64` after unpacking a build, with `SC2PATH` set to
  that build's folder (`~/StarCraftII` for 4.9.2, `~/StarCraftII-3.16.1` for 3.16.1).
