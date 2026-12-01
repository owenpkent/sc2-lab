# Existing work sweep, 2026-11-30

Goal: a catalog of code and materials we can reuse or learn from, so we do not rebuild what exists.

Method: every repo row was read with `gh repo view` (license, last push, stars, archived flag) and
a README or `gh api` file read on 2026-11-30. Paper rows were checked against the arXiv API (title
and date). Nothing was cloned or downloaded. Rows tagged `[SECONDARY]` come from a curated list or
a README pointer and were not opened at their own source. No repo below is archived unless stated.

Columns: Lic is the license GitHub reports. Push is the last push. Stars are as of the read.
Needs says what it takes to run: "SC2 binary" means the game client (Windows retail or Linux
headless build), "GPU" means a heavy setup. Relevance is high, medium or low.

License flags for an MIT repo: GPL code must not be linked or vendored. "None" means no license
file, so all rights are reserved and we may only read it. Blizzard downloads (Linux build, map
packs, replay packs) fall under the Blizzard AI and Machine Learning License, not MIT.

## 1. SC2 APIs and environments

| Repo | Lic | Push | Stars | What it gives us | Needs | Rel | Tag |
|---|---|---|---|---|---|---|---|
| [BurnySc2/python-sc2](https://github.com/BurnySc2/python-sc2) | MIT | 2026-11-05 | 642 | Our bot API (`burnysc2`). `examples/` has protoss, terran, zerg and competitive bots. | SC2 binary | high: already our base | [VERIFIED-AT-SOURCE] |
| [Blizzard/s2client-proto](https://github.com/Blizzard/s2client-proto) | MIT | 2026-11-20 | 4.0k | Protocol definitions, `docs/linux.md`, download index for Linux builds, map packs, replay packs. | none to read | high: ground truth for the API | [VERIFIED-AT-SOURCE] |
| [google-deepmind/pysc2](https://github.com/google-deepmind/pysc2) | Apache-2.0 | 2024-07-23 | 8.3k | RL environment, feature layers, C++ replay converters. Base of SMAC and AlphaStar Unplugged. | SC2 binary | high: the RL interface option for B1 | [VERIFIED-AT-SOURCE] |
| [DrInfy/sharpy-sc2](https://github.com/DrInfy/sharpy-sc2) | MIT | 2025-08-23 | 79 | Python bot framework on python-sc2 with a knowledge base and `dummies/` scripted bots. | SC2 binary | medium: structure ideas, low activity | [VERIFIED-AT-SOURCE] |
| [Blizzard/s2client-api](https://github.com/Blizzard/s2client-api) | MIT | 2019-12-16 | 1.7k | Official C++ client library. | SC2 binary | low: we use Python | [VERIFIED-AT-SOURCE] |
| [Blizzard/s2client-docker](https://github.com/Blizzard/s2client-docker) | None | 2017-11-05 | 57 | Old Dockerfiles for the Linux build. | Linux | low: stale and unlicensed | [VERIFIED-AT-SOURCE] |
| [cpp-sc2/docker-sc2](https://github.com/cpp-sc2/docker-sc2) | MIT | 2025-10-26 | 9 | Dockerized Linux SC2 client. | Linux, Docker | medium: model for the later WSL 2 headless setup | [VERIFIED-AT-SOURCE] |
| [ggtracker/sc2reader](https://github.com/ggtracker/sc2reader) | MIT | 2026-11-03 | 171 | Pure Python replay parser, no game needed. | none | medium: cheap replay stats | [VERIFIED-AT-SOURCE] |

Notes. The Blizzard Linux headless builds listed in the s2client-proto README run from 3.16 to
4.10, so the headless path is pinned to an old game patch. The DI-star README says patches after
4.9.3 changed behavior enough to matter. Bot APIs in other languages (rust-sc2, ocraft-s2client,
cpp-sc2, node-sc2, Sharky in C#) appear in the AI Arena curated list `[SECONDARY]`. We have no
reason to leave Python.

## 2. AlphaStar reimplementations and league training

| Repo or paper | Lic | Push | Stars | What it gives us | Needs | Rel | Tag |
|---|---|---|---|---|---|---|---|
| [google-deepmind/alphastar](https://github.com/google-deepmind/alphastar) | Apache-2.0 | 2022-09-08 | 609 | Architectures, data readers and BC scripts for AlphaStar Unplugged (`alphastar/unplugged/`). | Linux only, Python 3.9, SC2 binary, big GPU for real data | medium: reference for the learned-policy track, not runnable on our box | [VERIFIED-AT-SOURCE] |
| [opendilab/DI-star](https://github.com/opendilab/DI-star) | Apache-2.0 | 2025-03-13 | 1.4k | AlphaStar-style agent with pretrained SL and RL models and distributed league training. | SC2 4.10, GPU for real-time play, cluster to retrain | high: closest open league code and a strong sparring partner | [VERIFIED-AT-SOURCE] |
| [liuruoze/mini-AlphaStar](https://github.com/liuruoze/mini-AlphaStar) | Apache-2.0 | 2026-11-23 | 371 | Small-scale reproduction (JAIR 2022) with SL, DAgger and RL. README reports its own win rates. | SC2 binary, one GPU | high: the one clone sized for one machine, actively updated | [VERIFIED-AT-SOURCE] |
| [tencent-ailab/TLeague](https://github.com/tencent-ailab/TLeague) | MIT | 2024-12-09 | 7 | Competitive self-play distributed MARL framework (league, population). | cluster | medium: league design to read | [VERIFIED-AT-SOURCE] |
| [tencent-ailab/tleague_projpage](https://github.com/tencent-ailab/tleague_projpage) | None | 2024-12-09 | 151 | TStarBot-X resources. The arXiv abstract says code and trained parameters are public here. | big cluster | medium: read only, no license | [VERIFIED-AT-SOURCE] |
| [google-deepmind/open_spiel](https://github.com/google-deepmind/open_spiel) | Apache-2.0 | 2026-11-14 | 5.6k | `algorithms/psro_v2`, `jpsro.py`, `nash_averaging.py`. Reference PSRO and league evaluation code. | none, CPU | high: Nash averaging and PSRO for opponent-pool design | [VERIFIED-AT-SOURCE] |
| [opendilab/DI-engine](https://github.com/opendilab/DI-engine) | Apache-2.0 | 2026-11-25 | 3.6k | General RL framework under DI-star. | GPU | low: only if we adopt DI-star | [VERIFIED-AT-SOURCE] |
| arXiv 2308.03526 AlphaStar Unplugged (2023-08-07); arXiv 2012.13169 SCC (2020-12-24) | n/a | n/a | n/a | Offline RL benchmark on Blizzard replays; an efficient Grandmaster-level agent. | n/a | medium: reading. SCC code not found | [VERIFIED-AT-SOURCE] (title and date) |

Notes. Unplugged ships no pre-built dataset. Its data README says converting a full dataset
"would likely take many months" on one machine and can reach hundreds of TB, so only the `test`
or `debug` sets are plausible for us. The package says it is tested on Linux only.

## 3. MARL benchmarks and libraries

"No SC2" means the environment runs without the StarCraft II binary.

| Repo | Lic | Push | Stars | What it gives us | Needs | Rel | Tag |
|---|---|---|---|---|---|---|---|
| [bold-lab-ai/JaxMARL](https://github.com/bold-lab-ai/JaxMARL) (moved from FLAIROx/JaxMARL) | Apache-2.0 | 2026-11-30 | 882 | SMAX (vectorised SMAC-like) with 2s3z to 27m_vs_30m plus `smacv2_5/10/20_units`. Single-file IPPO, MAPPO baselines. | No SC2. JAX on GPU (README suggests CUDA 13) | high: MARL entry point, no SC2 install | [VERIFIED-AT-SOURCE] |
| [instadeepai/Mava](https://github.com/instadeepai/Mava) | Apache-2.0 | 2026-11-06 | 940 | JAX MARL baselines. README lists SMAC via JaxMARL and charts 11 SMAX tasks. | No SC2 (via SMAX). JAX | high: second source of tuned JAX baselines | [VERIFIED-AT-SOURCE] |
| [oxwhirl/smac](https://github.com/oxwhirl/smac) | MIT | 2024-02-18 | 1.4k | Original SMAC. README warns results are not comparable across SC2 versions. | SC2 binary | medium: the real-engine reference | [VERIFIED-AT-SOURCE] |
| [oxwhirl/smacv2](https://github.com/oxwhirl/smacv2) | MIT | 2024-02-15 | 334 | SMACv2, procedurally generated scenarios. | SC2 binary | medium: real-engine check of SMAX results | [VERIFIED-AT-SOURCE] |
| [uoe-agents/epymarl](https://github.com/uoe-agents/epymarl) | Apache-2.0 | 2024-09-24 | 743 | PyMARL extension with more algorithms; README has a SMACv2 and SMAClite section. | PyTorch; SC2 for SMAC | medium: PyTorch algorithm reference | [VERIFIED-AT-SOURCE] |
| [uoe-agents/smaclite](https://github.com/uoe-agents/smaclite) | None | 2024-09-13 | 50 | SMAC clone in Python without the game. | No SC2 | medium: CPU option, but unlicensed | [VERIFIED-AT-SOURCE] |
| [hijkzzz/pymarl2](https://github.com/hijkzzz/pymarl2) | Apache-2.0 | 2024-05-18 | 709 | Tuned QMIX-family code with strong SMAC results. | SC2 binary | medium: tuning tricks to port | [VERIFIED-AT-SOURCE] |
| [marlbenchmark/on-policy](https://github.com/marlbenchmark/on-policy) | MIT | 2024-07-18 | 2.1k | Official MAPPO code. | SC2 binary for SMAC | medium: reference | [VERIFIED-AT-SOURCE] |
| [facebookresearch/BenchMARL](https://github.com/facebookresearch/BenchMARL) | MIT | 2026-02-07 | 692 | Hydra-driven benchmarking on TorchRL. README examples use VMAS tasks. | PyTorch | low: SMAC support not seen in README | [VERIFIED-AT-SOURCE] |
| [Replicable-MARL/MARLlib](https://github.com/Replicable-MARL/MARLlib) | MIT | 2024-11-28 | 1.4k | Ray-based library with SMAC in its env table. | SC2 binary for SMAC | low: heavy stack, stale | [VERIFIED-AT-SOURCE] |
| [oxwhirl/pymarl](https://github.com/oxwhirl/pymarl) | Apache-2.0 | 2022-12-08 | 2.2k | Original PyMARL. | SC2 binary | low: superseded by EPyMARL | [VERIFIED-AT-SOURCE] |

Papers (titles and dates checked in the arXiv API, `[VERIFIED-AT-SOURCE]`): The StarCraft
Multi-Agent Challenge (1902.04043, 2019-02-11); SMACv2 (2212.07489, 2022-12-14); JaxMARL
(2311.10090, 2023-11-16); The Surprising Effectiveness of PPO in Cooperative, Multi-Agent Games
(2103.01955). PettingZoo (MIT, pushed 2026-11-30, 3.6k stars) is the common multi-agent API,
`[VERIFIED-AT-SOURCE]`, relevance medium.

## 4. Open-source bots and AI Arena

| Repo | Lic | Push | Stars | What it gives us | Needs | Rel | Tag |
|---|---|---|---|---|---|---|---|
| [AresSC2/ares-sc2](https://github.com/AresSC2/ares-sc2) | MIT | 2026-11-28 | 43 | Framework on python-sc2: behaviors, build runner, placement, squad helpers. Docs site is live. | SC2 binary | high: active, MIT, reads like plain python-sc2 | [VERIFIED-AT-SOURCE] |
| [AresSC2/ares-sc2-starter-bot](https://github.com/AresSC2/ares-sc2-starter-bot) | MIT | 2026-11-14 | 7 | Starter bot the ares README recommends. | SC2 binary | high: reference bot layout | [VERIFIED-AT-SOURCE] |
| [Vers-AI/versusai-sc2-bot-template](https://github.com/Vers-AI/versusai-sc2-bot-template) | MIT | 2026-06-17 | 54 | Python bot template with tutorials. | SC2 binary | medium: ladder-ready packaging | [VERIFIED-AT-SOURCE] |
| [aiarena/awesome-sc2-ai](https://github.com/aiarena/awesome-sc2-ai) | Unlicense | 2026-07-29 | 92 | Curated index of APIs, bots (Tyr, MicroMachine, Chance, oops, suvorov-bot), tools, tutorials. | none | high: start here to find more bots | [VERIFIED-AT-SOURCE] |
| [aiarena/local-play-bootstrap](https://github.com/aiarena/local-play-bootstrap) | GPL-3.0 | 2026-10-22 | 21 | Quick local setup for bot-vs-bot games on the ladder harness. | Docker, SC2 Linux | medium: run it, do not vendor it (GPL) | [VERIFIED-AT-SOURCE] |
| [aiarena/aiarena-web](https://github.com/aiarena/aiarena-web) | GPL-3.0 | 2026-11-29 | 99 | Ladder site source. | n/a | low: read only (GPL) | [VERIFIED-AT-SOURCE] |
| [raspersc2/oops](https://github.com/raspersc2/oops) | MIT | 2025-09-19 | 0 | Python bot named in the AI Arena index. | SC2 binary | medium: a real Python bot to read | [VERIFIED-AT-SOURCE] |
| [RaphaelRoyerRivard/MicroMachine](https://github.com/RaphaelRoyerRivard/MicroMachine) | MIT | 2023-12-30 | 21 | C++ bot with strong micro. | SC2 binary | low: C++, stale | [VERIFIED-AT-SOURCE] |
| [SimonPrins/TyrSc2](https://github.com/SimonPrins/TyrSc2) | MIT | 2022-12-08 | 21 | C# bot. | SC2 binary | low: other language | [VERIFIED-AT-SOURCE] |

Archived: AiArena/aiarena-client (pushed 2023-07-22) is archived, `[VERIFIED-AT-SOURCE]`.

GPL-3.0 libraries bot authors often use: cython-extensions-sc2, SC2MapAnalysis, queens-sc2
(`[VERIFIED-AT-SOURCE]`). Checked 2026-11-30: ares-sc2 is MIT but its `pyproject.toml` requires
`cython-extensions-sc2 = "^0.20.0"`, which is GPL-3.0 (`[VERIFIED-AT-SOURCE]`). Our own source can
stay MIT, but a bot zip that bundles both is a GPL-3.0 combined work. Decide before adopting ares-sc2
for anything we upload. No license: Sharky and chance-sc2.

Docs: the AI Arena getting-started wiki,
https://aiarena.net/wiki/bot-development/getting-started/ (reachable, `[SECONDARY]`, linked from
the awesome list). Ares docs: https://aressc2.github.io/ares-sc2/index.html (reachable). The
ProBots tournament link is in the awesome list `[SECONDARY]`.

## 5. Data: replays and maps

| Item | Source | License or terms | What it gives us | Needs | Rel | Tag |
|---|---|---|---|---|---|---|
| Blizzard replay packs | s2client-proto README "Replay Packs"; install by replacing the `Battle.net` and `Replays` folders | Blizzard AI and ML License | 1v1 ladder replays. The README lists 3.16.1 Pack 1 and Pack 2. | SC2 binary of a matching version | high: imitation data | [VERIFIED-AT-SOURCE] |
| AlphaStar Unplugged data tooling | `alphastar/unplugged/data/` in google-deepmind/alphastar | Apache-2.0 code | `get_replays.sh` (train, test, debug sets), partition and tfrecord conversion. No prebuilt dataset. | Linux, huge disk for full set | medium: use the `test` set only | [VERIFIED-AT-SOURCE] |
| Blizzard map packs | s2client-proto README "Map Packs": Ladder 2017 S1 to 2019 S3, Melee | Blizzard AI and ML License | Ladder map pools for the fixed evaluation pool (TODO setup item) | none | high: needed for evaluation | [VERIFIED-AT-SOURCE] |
| SMAC maps | `SMAC_Maps.zip` linked from oxwhirl/smac README | MIT repo | Micro maps for real-engine SMAC | SC2 binary | low: only for SMAC on SC2 | [VERIFIED-AT-SOURCE] |
| DI-star pretrained models | opendilab/DI-star, `distar.bin.download_model` (`sl_model`, `rl_model`) | Apache-2.0 code | Pretrained SL and RL models. | SC2 4.10, GPU | medium: baseline opponent | [VERIFIED-AT-SOURCE] |
| og-marl offline MARL datasets | [instadeepai/og-marl](https://github.com/instadeepai/og-marl), Apache-2.0, pushed 2025-11-02, 233 stars | Apache-2.0 | Offline MARL datasets with baselines. SMAC coverage not checked. | JAX or TF | low: later | [SECONDARY] |

## 6. Learning materials beyond prior-art.md

| Item | Notes | Rel | Tag |
|---|---|---|---|
| arXiv 1708.04782 "StarCraft II: A New Challenge for Reinforcement Learning" (2017-08-16) | The SC2LE and pysc2 paper. | high: baseline citation for the interface | [VERIFIED-AT-SOURCE] (title and date) |
| arXiv 2104.06890 "An Introduction of mini-AlphaStar" (2021-04-14) | Companion to the mini-AlphaStar code. | high: readable architecture walkthrough | [VERIFIED-AT-SOURCE] (title and date) |
| arXiv 2011.13729 TStarBot-X; arXiv 2012.13169 SCC | League training and efficient-training lessons. | medium | [VERIFIED-AT-SOURCE] (title, date, abstract) |
| arXiv 2011.12895 TLeague (title from the project page) | Distributed self-play framework paper. | low | [SECONDARY] |
| aiarena/awesome-sc2-ai "Tutorials" section | Sentdex video series, VersusAI articles, Brax blog, Sharky video. | medium: bot-building tutorials | [SECONDARY] |
| [SoyGema/Startcraft_pysc2_minigames](https://github.com/SoyGema/Startcraft_pysc2_minigames) | Apache-2.0, pushed 2026-05-24, 134 stars. PySC2 minigame agents. | low | [VERIFIED-AT-SOURCE] (repo only) |
| [NKAI-Decision-Team/LLM-PySC2](https://github.com/NKAI-Decision-Team/LLM-PySC2) | Apache-2.0, pushed 2025-04-24, 168 stars. LLM agents on pysc2. | low: off our path | [VERIFIED-AT-SOURCE] (repo only) |
| [inoryy/reaver](https://github.com/inoryy/reaver) | MIT, pushed 2020-11-01, 561 stars. Older modular RL for pysc2. | low: stale | [VERIFIED-AT-SOURCE] |

## Recommended starting points

- Scripted track, now: read the python-sc2 `examples/` and the ares-sc2 starter bot and docs
  before writing more of our own structure. Stay on python-sc2. Borrow ares ideas, but check its
  GPL dependency chain before adopting it.
- Scripted track, once Owen installs SC2: fetch the Blizzard map packs from the s2client-proto
  README (Blizzard terms) for the fixed map pool, and use sc2reader for cheap replay stats. Use
  the AI Arena wiki for the submission format. Submission stays Owen's decision.
- MARL track: start with JaxMARL SMAX (Apache-2.0, no SC2 binary, includes SMACv2-style
  scenarios) and its IPPO and MAPPO baselines. Cross-check against Mava's SMAX results. This needs
  WSL 2 and CUDA JAX only, so it can begin before any SC2 install.
- League and opponent pool: use OpenSpiel Nash averaging and PSRO code as the reference for
  evaluation. Read DI-star and mini-AlphaStar to see what a small league looks like.
- Later real-engine check: SMACv2 on the Linux headless build, pinned to one game version.

## Not found or unverified

- AlphaStar Unplugged has no standalone repo; its code lives in google-deepmind/alphastar.
- SCC (2012.13169): no code repository found.
- No complete public list of top AI Arena ladder bot sources was found. The awesome list is the
  best index; ladder ranks were not checked.
- Pre-built AlphaStar Unplugged datasets are not published, per its data README.
- Licenses of uoe-agents/smaclite and tleague_projpage: none reported, so treat as read only.
- Replay packs newer than the two 3.16.1 packs in the README were not enumerated; the Unplugged
  `get_replays.sh` was not opened.
- Not checked: og-marl SMAC coverage, DI-star Windows play details, whether SMAX reproduces SMAC
  dynamics (its README calls it a simplified version), BenchMARL SMAC support beyond its README.
- No MARL survey papers or courses were verified beyond what prior-art.md lists.
