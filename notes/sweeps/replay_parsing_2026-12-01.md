# Sweep: tools that turn SC2 replays into training data, 2026-12-01

**Question.** Which existing tools turn StarCraft II replays into imitation-learning data (per-step
observation plus the human's action), what does each produce and need, and which is the practical choice
for (a) game version 3.16.1 and (b) 4.9.2?

**Method.** Primary text only: raw files fetched with `curl` from raw.githubusercontent.com, plus the
GitHub REST API for licence (`spdx_id`), `pushed_at`, latest release and last commit date. Nothing was
downloaded except small text files into the scratchpad, nothing installed, no game launched. No WebFetch
or WebSearch was used, so no summary was relied on. Fetched 2026-12-01. Tags: `[VERIFIED-AT-SOURCE]` read in
the primary file this session; `[SINGLE-SOURCE]` one file only, not cross-checked or not run; `[NOT FOUND]`
not located. Nothing here was executed, so "works" means "the source says so", never "tested".

## Table

| Item | Source link | Licence | What it produces | Game versions | Needs | Last activity | Tag |
|---|---|---|---|---|---|---|---|
| PySC2 replay playback (`RequestStartReplay` via `controller.start_replay`; `bin/replay_actions.py`, `bin/replay_info.py`) | [repo](https://github.com/google-deepmind/pysc2), [replay_actions.py](https://github.com/google-deepmind/pysc2/blob/master/pysc2/bin/replay_actions.py), [replay_info.py](https://github.com/google-deepmind/pysc2/blob/master/pysc2/bin/replay_info.py) | Apache-2.0 | `replay_actions.py` dumps action-usage stats over a replay directory (`step_mul` default 8, `parallel` default 1); it keeps only 2-player games, >= 1000 loops, APM >= 10 and MMR >= 1000 (`valid_replay`). `replay_info.py` prints per-replay filename, version, length, result, race, APM per player. Feature-layer and raw observations are available to your own code through the standard environment; docs say feature layers can replay "exactly the same visuals that the human saw" | `lib.VERSIONS` in `pysc2/run_configs/lib.py` lists 3.13.0 up to 5.0.9; contains `3.16.1` (build 55958), `4.9.2` (74741), `4.9.3`, `4.10.0` to `4.10.4`. `platforms.py` refuses binaries older than 3.16.1 ("don't support the api") | A game binary whose build matches the replay (docs: "Replays are version dependent"); `SC2PATH` or default install dir; `run_configs` picks the version from the replay via `get_replay_version` | Latest release v4.0 (2022-07-13); last commit on master 2023-04-19; `pushed_at` 2024-07-23 | [VERIFIED-AT-SOURCE] |
| PySC2 `env/converter` (C++ extension, `converter.py`, `proto/converter.proto`) | [converter.py](https://github.com/google-deepmind/pysc2/blob/master/pysc2/env/converter/converter.py), [converter.proto](https://github.com/google-deepmind/pysc2/blob/master/pysc2/env/converter/proto/converter.proto) | Apache-2.0 | `convert_observation` / `convert_action` give flat dict of tensors; "visual" (spatial features, human-like actions) or "raw" (numeric unit data, unit-targeted actions) interface; settings include `supervised` (the human action is passed in and shown in the observation), `mmr` (ignored in a replay, the replay's MMR is used), `add_opponent_features` (privileged, training only), `minimap`, `num_action_types`, `num_unit_types`. `RecordedEpisode` proto holds game_info plus a list of observations | Not stated in these files. Whether it works on 3.16.1: [NOT FOUND] | A matching binary, `dm_env`, `dm_env_rpc`, compiled native extension | same repo as above | [VERIFIED-AT-SOURCE] (interface), [NOT FOUND] (3.16.1 support) |
| AlphaStar Unplugged converter (`alphastar/unplugged/data/generate_partitions.py`, `generate_dataset.py`, `alphastar_supervised_converter_settings.pbtxt`) | [data README](https://github.com/google-deepmind/alphastar/blob/main/alphastar/unplugged/data/README.md), [generate_dataset.py](https://github.com/google-deepmind/alphastar/blob/main/alphastar/unplugged/data/generate_dataset.py) | Apache-2.0 | One `.tfrecord` per replay and player (`{replay_hash}_{player_id}`, both players 1 and 2 converted) holding "tensor observations for every frame on which the player acted". README: tfrecords are "100s of times larger" than the replays, "hundreds of TB" for the full set; full conversion "many months" on one machine; script is serial, no distributed pipeline provided | Dataset versions 4.8.2, 4.8.3, 4.8.4, 4.8.6, 4.9.0, 4.9.1, 4.9.2. Nothing about 3.16.1 | Binary version must match the replays; one Python environment per version (or `SC2PATH` per run); pip wheel of PySC2 with the converter or a Bazel build; replay-packs download via Blizzard API | Repo `pushed_at` 2022-09-08 | [VERIFIED-AT-SOURCE] |
| python-sc2 / burnysc2 replay support (`run_replay`, `ObserverAI`, `examples/watch_replay.py`) | [main.py](https://github.com/BurnySc2/python-sc2/blob/develop/sc2/main.py), [observer_ai.py](https://github.com/BurnySc2/python-sc2/blob/develop/sc2/observer_ai.py), [watch_replay.py](https://github.com/BurnySc2/python-sc2/blob/develop/examples/watch_replay.py) | MIT | `run_replay(ai, replay_path, realtime=False, observed_id=0)` opens the replay with `InterfaceOptions(raw=True, score=True, show_cloaked=True, raw_affects_selection=True, raw_crop_to_playable_area=False)` and calls `on_step` each step (`client.game_step = 1`). `GameState.actions` returns "successful actions since last frame" as `ActionRawUnitCommand`, `ActionRawToggleAutocast`, `ActionRawCameraMove` dataclasses. Whether those are only the observed player's: [NOT FOUND] in the source text | `observer_ai.py` header: "very experimental and probably not up to date and needs to be refurbished". Reads `BaseBuild` and `DataVersion` from the replay metadata and starts the matching `Versions/Base<build>` binary via `SC2Process(base_build, data_hash)`. No stated lower version limit found. On Linux the replay must sit in `~/Documents/StarCraft II/Replays` or it raises `FileNotFoundError`; path must be absolute | burnysc2 7.3.0 (`pyproject.toml`); last commit 2026-11-05; GitHub latest release not returned | [VERIFIED-AT-SOURCE] (code), [NOT FOUND] (own-vs-opponent actions, old-version limits) |
| DI-star (`distar/agent/default/replay_decoder.py`, `distar.bin.sl_train`, `replay_actor`) | [README](https://github.com/opendilab/DI-star/blob/main/README.md), [replay_decoder.py](https://github.com/opendilab/DI-star/blob/main/distar/agent/default/replay_decoder.py) | Apache-2.0 | Decodes replay per player index (`observed_player_id`), reads `mmr`, `race`, `result`, `map_name`, `game_steps` from `replay_info`, runs observations through its own filter to align actions with unit tags; feeds supervised training directly (no persisted dataset format stated in the README) | Own vendored `distar/pysc2` whose `VERSIONS` includes 3.16.1, 4.9.2, 4.10.0. README: trained on 4.8.2 to 4.9.3, evaluated on 4.10.0. Picks the binary per replay from env vars `SC2PATH<major>_<minor>_<patch>`, restarts the process when the version changes; unknown version falls back to `latest` | StarCraft II client (Linux build ok), PyTorch (README recommends 1.7.1), vendored pysc2 | `pushed_at` 2025-03-13 | [VERIFIED-AT-SOURCE] |
| mini-AlphaStar (`transform_replay_data.py`, `run.py`) | [README.MD](https://github.com/liuruoze/mini-AlphaStar/blob/main/README.MD), [transform_replay_data.py](https://github.com/liuruoze/mini-AlphaStar/blob/main/alphastarmini/core/sl/transform_replay_data.py), [doc/REPLAY.MD](https://github.com/liuruoze/mini-AlphaStar/blob/main/doc/REPLAY.MD) | Apache-2.0 | Feature-layer plus raw features through stock PySC2 (`RAW_FUNCTIONS`, `observed_player` flag 1 or 2, `step_mul` default 1) saved as torch tensors, pickle or numpy (`save_type` 0, 1, 2). Script flag `replay_version` default `"3.16.1"` with the comment that Blizzard's replays are all 3.16.1 | 3.16.1 default; REPLAY.MD: packs only for 3.16.1, 4.0+ via the replay API | Stock PySC2 plus a matching binary | Last commit 2026-11-23 | [VERIFIED-AT-SOURCE] |
| MSC (`parse_replay/`, `extract_features/`, `parsed_replays/Stat`, `train_val_test/`) | [README](https://github.com/wuhuikai/MSC), [EasyWay.md](https://github.com/wuhuikai/MSC/blob/master/instructions/EasyWay.md) | No LICENSE file in the repo root listing and no `spdx_id`: [NOT FOUND] | Global features: per replay a sparse (T, M) matrix (reward, ground-truth action, cumulative score, player info, alerts, upgrades, friendly and enemy unit info). Spatial: (T, 13, 64, 64) tensor plus (T, 26) matrix; last layer is unit_type ("cheat layer", replays only) | Targets 3.16.1: README tells you to unzip the 3.16.1 Linux build and Pack 1 (Pack 2 "currently not used"). Pinned `PySC2 == 1.0`, `s2clientprotocol == 1.1`, `numpy == 1.13.0`, `protobuf == 3.4.0` | Old pinned Python stack; replay lists filtered by hand. Published already parsed: global features (Google Drive link, size [NOT FOUND]), train/val/test split lists and `Stat` files in the repo. Spatial features "NOT available", must be regenerated | `pushed_at` 2022-08-15 | [VERIFIED-AT-SOURCE] (README), [NOT FOUND] (licence, Drive size) |
| s2protocol (Blizzard) | [README](https://github.com/Blizzard/s2protocol), [protocol55958.py](https://github.com/Blizzard/s2protocol/blob/master/s2protocol/versions/protocol55958.py) | MIT | Python decoder, no game needed. Decodes replay header, game details, replay init data, game events, message events, tracker events. README: "does not expose game balance information or provide any kind of high level analysis". `protocol55958.py` (3.16.1) contains the init-data field `m_scaledRating` per player. Tracker events include unit born, init, done, died, `SPlayerStatsEvent`; `SUnitPositionsEvent` lists only units that dealt or took damage, at most 256 per event | README: all retail versions. Version files exist for 55958 (3.16.1), 74741 (4.9.2), 75025, 75689 and later | Python, `mpyq` | `pushed_at` 2026-11-20 | [VERIFIED-AT-SOURCE] |
| sc2reader | [README](https://github.com/GraylinKim/sc2reader/blob/master/README.rst) | MIT | Replay details (map, length, version), players (race, team, result, bnet url), chat, unit selection and hotkey events, unfiltered unit commands, camera moves, unit creation/death times and positions, resource and spending stats; load levels 0 to 4 control how much is parsed. README: unit metadata "IS NOT currently versioned" and is accurate only for the latest builds | Not stated for 3.16.1 or 4.9.2 | Python | Last release tag `legacy` (2017-09-07); `pushed_at` 2021-07-03 | [VERIFIED-AT-SOURCE] (README), [NOT FOUND] (MMR field, not read in `resources.py`) |
| zephyrus-sc2-parser | [README](https://github.com/ZephyrBlu/zephyrus-sc2-parser/blob/master/README.md) | MIT | Per-tick player state (units, buildings, supply, resource rates and spending, upgrades), summary with `mmr`, `apm`, supply blocks, resources collected and lost. "Only 1v1 games are currently supported" | Not stated | Python; aborts a replay without MMR unless `local=True` | `pushed_at` 2023-05-22 | [SINGLE-SOURCE] |

## What this means

- **3.16.1, first choice: stock PySC2 playback (as mini-AlphaStar's `transform_replay_data.py` and MSC do)
  with our own thin transform script.** Reason: `3.16.1` is in `lib.VERSIONS`, 3.16.1 is the oldest build
  PySC2's `platforms.py` accepts, and both mini-AlphaStar (default `replay_version="3.16.1"`) and MSC target exactly
  Pack 1. MSC itself is a pinned 2017 stack (`PySC2 == 1.0`, `numpy == 1.13.0`) and is better read as a spec
  of features than run. Whether the PySC2 `converter` extension runs on 3.16.1 is `[NOT FOUND]`, so it is a
  test to run, not an assumption.
- **4.9.2, first choice: AlphaStar Unplugged converter (`generate_dataset.py`, `supervised` mode)**, since its
  dataset versions include 4.9.2, it emits one tfrecord per replay and player with the human action shown in
  the observation, and the `debug` set exists only for 4.9.2 (but its 8 replays are all in the
  held-out `test` list, so smoke tests use `train` replays; see the replay-data sweep). Fallback and cross-check: DI-star's
  `replay_decoder.py` (its vendored pysc2 lists 4.9.2 and decodes per observed player).
- **python-sc2 is the weakest route for imitation data.** `ObserverAI` is flagged "very experimental", and
  `GameState.actions` is exposed but we could not confirm from source whose actions it holds. It does let us reuse our own
  bot code on a raw observation, so it is worth one 5-replay probe, not a pipeline. Linux needs the replay under
  `~/Documents/StarCraft II/Replays`.
- **What we must write ourselves.** (1) A replay-to-sample script for 3.16.1: per observed player, step the
  replay, keep (observation, the human's action) pairs, write shards (tfrecord, npz or pickle). (2) The
  action-space map from the human action to our python-sc2 bot API (macro-level targets), since PySC2
  actions are screen-click based and python-sc2 acts on units. (3) A held-out split by replay hash. (4) The
  conversion-time and size budget: AlphaStar's own README says tfrecords run 100s of times larger and
  months per full set on one machine, so we subsample.
- **Cheap engine-free pass** (s2protocol on the 3.16.1 pack, protocol 55958 present): header and
  details give map, build, players, races, result; `m_scaledRating` in init data is the MMR field in that
  protocol; game events give the command stream with timing (the human actions without observations). That lets us
  filter the 64,396 replays by MMR, race matchup, result and length before any playback, and rank them for a small
  first conversion. `player_mmr` and `player_apm` are also available later from `replay_info` once the game
  is running (what `replay_actions.py` filters on: 1v1, >= 1000 loops, APM >= 10, MMR >= 1000).
- **What an engine-free pass cannot give.** Complete per-step observations: every unit's position
  and state at each step, and the map state. Tracker unit-position events are periodic and list
  only units that have inflicted or taken damage, at most 256 per event (s2protocol README); unit metadata in sc2reader is unversioned. So complete
  per-step observations need playback with the matching binary. Corrected 2026-12-02 (review of
  pull request 5): some spatial data is in the replay without playback. In protocol 55958 the game
  events include `SCameraUpdateEvent` with an `m_target` point, and the tracker's `SUnitBornEvent`,
  `SUnitInitEvent` and `SUnitDiedEvent` carry `m_x` and `m_y`, so camera movement and construction
  and death locations can be read engine-free `[VERIFIED-AT-SOURCE]` (s2protocol
  `protocol55958.py` and README at commit `45b18b8`; not yet tried on a replay).
- **Version discipline.** Pack 1 plays on the 3.16.1 build only, 4.9.2 data on the 4.9.2 build only. Both are
  in WSL; set `SC2PATH` per run (DI-star's per-version env var pattern is a working model).

## Gaps

- Not run: nothing here was executed. Whether PySC2's `converter` (C++ extension, wheels) installs on Python 3.12
  and processes a 3.16.1 replay: `[NOT FOUND]`. Needs a 5-replay trial, Owen's go-ahead for launching the game.
- Whether python-sc2's `GameState.actions` holds only the observed player's actions: `[NOT FOUND]`.
- MSC repo licence and Google Drive file size: `[NOT FOUND]`. Whether MSC's parse scripts run on current
  Python: unlikely (pins from 2017), untested.
- Whether MMR (`m_scaledRating`) is populated in Pack 1 replays (the field exists in the 3.16.1 protocol, values not
  inspected): `[NOT FOUND]`. Needs one s2protocol decode of a pack replay.
- sc2reader MMR exposure and its 3.16.1 / 4.9.2 coverage: `[NOT FOUND]`. zephyrus: single README read only.
- AlphaStar converter per-replay time and size on this machine: `[NOT FOUND]`, no measurement.
- Observation format of the PySC2 converter on 3.16.1 versus 4.9.2 (raw interface availability on old builds):
  `[NOT FOUND]`.

## Addendum (2026-12-01): what we ran afterwards

Two checks, both with evidence in [_evidence/](_evidence/replay_playback_3.16.1_2026-12-01.txt).

- **Playback works on the 3.16.1 build under WSL 2.** (Wording corrected 2026-12-02, review of
  pull request 5: the probe counted raw actions and did not count unit commands on their own; the
  printed ability counts cannot bound the split here, so how many of the 3,151 are unit commands is
  not known.) One pack replay (Protoss 5,402 MMR against
  Zerg 5,564, Mech Depot LE) was stepped from start to result through the raw protocol: 20,856 game
  loops, 2,608 observations at 8 loops per step, 3,151 raw actions of the observed player (57
  distinct unit-command abilities among them), in 31 seconds (about 670 loops per second, 30 times
  real time, one core). The result matched the replay's metadata. So the raw interface is available
  on this build and gives the human's actions as raw actions, unit commands among them, which closes two of the gaps above
  for 3.16.1 (one replay, one observed player).
- **python-sc2's observer does not work on 3.16.1.** `run_replay` needs a metadata key these
  replays lack, its Linux path rule sends the game a name it cannot open, and `ObserverAI` fails on
  this build's map grids. Its process launcher (`SC2Process`) is fine. For 3.16.1, use PySC2 or
  the raw protocol, not `ObserverAI`.
- **MMR is filled in, and the pack is indexed**
  ([summary](_evidence/replay_index_3.16.1_2026-12-01.txt)). The metadata file inside each replay
  carries race, MMR, APM, result, map and duration, readable with mpyq alone. Of 64,395 readable
  two-player replays, 50,360 have an MMR for both players (14,035 do not). Both players at or
  above 3500: 28,672. At or above 4000: 14,871. 4500: 6,420. 5000: 2,488. 5500: 855. 6000: 283.
  Player MMR: median 3672, mean 3749, 99th percentile 5904. Games with a Protoss player and both
  MMRs known: 23,199, of which 2,939 have both players at or above 4500. A tenth of the replays
  last 63 metadata seconds or less, so a length filter is needed too. Six replays are version
  3.16.0.
- Still open: PySC2 on Python 3.12 against this build, the per-replay size of converted data,
  and the action map from raw unit commands to whatever the learned part of our bot decides.

## Confabulation catches

Zero. No WebFetch or WebSearch summary was used; every statement above comes from raw file text or
GitHub API JSON read this session. Two claims in the draft instructions were checked and held: MSC does publish
parsed global features, and PySC2 `lib.VERSIONS` does contain both 3.16.1 and 4.9.2.
