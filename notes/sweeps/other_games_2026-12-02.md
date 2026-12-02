# Other games sweep, 2026-12-02

Goal: find games besides StarCraft II that fit this lab's loop (scripted bots first, then learned
policies judged by win rate against a fixed opponent pool, with an outward ladder target), and say
which are worth a side track.

Method: every repo row was read with `gh api repos/<owner>/<repo>` (license, last push, stars,
archived flag), plus a README, file or commit read on 2026-12-02. `gh repo view --json
licenseInfo` returned no license for every repo, including MIT ones, so it was not used. Paper rows
were checked in the arXiv API (title, date, and the abstract where a claim is drawn from it). Web
pages were read with WebFetch, and load-bearing page claims got a second fetch or a primary read
(raw JSON, a directory listing, or the page's own script). Nothing was cloned and no PDF was
downloaded. HEAD requests only for dataset links.

Tags: `[VERIFIED-AT-SOURCE]` read at the primary source; `[SINGLE-SOURCE]` one WebFetch summary
with no second read; `[SECONDARY]` a pointer from someone else's page; `[NOT FOUND]` looked for
and not found. A paper row tagged `[VERIFIED-AT-SOURCE]` means title, date and abstract only; no
paper body went through the research pipeline, so no paper claim here is a rendered claim.

Watch grades: NEW-LOAD-BEARING (changes a plan), CANDIDATE (worth a small test), KNOWN-TO-REPO,
ADJACENT-WATCH, OFF-TARGET. Before this sweep the repo mentioned only SMAX (experiment b0) and the
Gym-µRTS paper (a reading-list row in `research/runs/gm-reduced-compute/reading-list.md`). Brood War
appears only as an out-of-scope note in `docs/research/`.

## 1. StarCraft: Brood War via BWAPI

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [bwapi/bwapi](https://github.com/bwapi/bwapi) | LGPL-3.0 | 2026-06-10 (last commit 2026-05-08) | 1.7k | C++ bot API. Latest release v4.4.0 on 2019-03-12. Quick start needs Visual Studio 2017, Brood War patched to 1.16.1 and Chaoslauncher. | Windows, the 1.16.1 game | [VERIFIED-AT-SOURCE] |
| [basil-ladder/sc-docker](https://github.com/basil-ladder/sc-docker) | MIT | 2026-11-19 | 26 | Brood War in Wine in Docker for bot play on Linux. README: "StarCraft 1.16.1 game from ICCUP", BWAPI 3.7.4 to 4.4.0, bwheadless v0.1, Ubuntu xenial base. | Docker, Wine | [VERIFIED-AT-SOURCE] |
| [basil-ladder/basil](https://github.com/basil-ladder/basil) | None | 2026-12-02 (commit 2026-12-01 "Export the last 7 days of games as 12h blocks") | 7 | Code of the BASIL ladder. Actively maintained. | n/a, read only | [VERIFIED-AT-SOURCE] |
| BASIL ladder, https://www.basil-ladder.net/ | site | n/a | n/a | "A Starcraft Broodwar AI bot ladder. Runs 24/7." Rules page: Brood War 1.16.1, one Ryzen 7 1700X core, "No time limit per frame", bots on SSCAIT take part automatically, "All replays can be downloaded by everyone." | n/a | [SINGLE-SOURCE] (rules page) |
| BASIL data server, https://data.basil-ladder.net/ | site | `stats/` dated 2026-12-02 | n/a | About 160 per-bot replay folders. PurpleWave's folder holds `.rep` files dated 2026-08-01 to 2026-11-25. | none | [VERIFIED-AT-SOURCE] (directory listing) |
| SSCAIT, https://sscaitournament.com/ | site | n/a | n/a | Tournaments stopped: "games/tournaments are no longer played and old replays are no longer available". Last tournament listed SSCAIT 2021/22. Bot registration and updates still work and feed BASIL. | n/a | [SINGLE-SOURCE] |
| AIIDE and CoG StarCraft AI competitions, https://davechurchill.ca/starcraft/results/ | site | AIIDE 2026 results updated 2026-10-24; CoG 2026 updated 2026-08-29 | n/a | AIIDE 2011 to 2026 and CoG 2026, each with Bots, Replays and Results links. AIIDE 2026: 15 bots, 10 maps, 14 on BWAPI 4.4.0 and one on 4.2.0, about 110 games per pair; the page offers "Bot Submissions (Including Source Code)". CoG 2026: 10 bots, 6 maps. | none to read | [VERIFIED-AT-SOURCE] (results JSON and notes.txt) |
| [TorchCraft/StarData](https://github.com/TorchCraft/StarData) | BSD (README), archived | 2021-08-30 | 576 | 65,646 human replays, 365 GB of dumped frames. The original-replay tarball (5.3 GB) still answers HTTP 200. | TorchCraft 1.3/1.4 to read dumps | [VERIFIED-AT-SOURCE] |
| [TorchCraft/TorchCraftAI](https://github.com/TorchCraft/TorchCraftAI) | MIT, archived | 2021-08-31 | 656 | Facebook's RL platform and CherryPi bot. Archived. | Linux, Windows or OSX | [VERIFIED-AT-SOURCE] |
| [OpenBW/openbw](https://github.com/OpenBW/openbw) | None | 2026-08-13 | 276 | Open-source Brood War engine reimplementation. Whether it runs without Blizzard data files was not checked. | unknown | [VERIFIED-AT-SOURCE] (repo only) |

Papers: TorchCraft (1611.00625, 2016-11-01); STARDATA (1708.02139, 2017-08-07); Multi-platform
Brood War in Docker (1801.02193, 2018-01-07); Episodic Exploration for Deep Deterministic
Policies, StarCraft micromanagement (1609.02993, 2016-09-10). All `[VERIFIED-AT-SOURCE]` (title,
date).

Notes. The fixed opponent pool is real and versioned per year: each AIIDE year publishes bot
folders with source, and AIIDE 2026 notes.txt shows the organizer disqualifying a near-clone of
Stardust, so per-bot licences differ and must be read bot by bot `[VERIFIED-AT-SOURCE]`. The
platform is the cost: Windows or Wine, a 2019 BWAPI, bots in C++ or Java, and a 1.16.1 game copy
that sc-docker takes from ICCup. The licence status of that copy was not checked `[NOT FOUND]`.

## 2. microRTS, Gym-µRTS and MicroRTS-Py

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [Farama-Foundation/MicroRTS](https://github.com/Farama-Foundation/MicroRTS) (santiontanon/microrts redirects here) | GPL-3.0 | 2025-08-11 | 369 | Java engine with scripted rushes (WorkerRush, LightRush, HeavyRush, RangedRush and defenses) and search AIs (minimax, MCTS, portfolio, puppet). README: "Aug 11, 2025: This project has been deprecated due to a lack of wide spread community use". | Java | [VERIFIED-AT-SOURCE] |
| [Farama-Foundation/MicroRTS-Py](https://github.com/Farama-Foundation/MicroRTS-Py) (formerly Gym-µRTS) | MIT | 2025-08-11; last release v0.6.1 on 2023-12-12 | 296 | Vectorized RL env, PPO GridNet scripts, a TrueSkill `league.db`. Same deprecation line. `microrts_ai.py` wraps frozen bots: coacAI, mayari, rojo, izanagi, tiamat, droplet, mixedBot, guidedRojoA3N, naiveMCTSAI, the rushes. | Python 3.8+, Poetry, Java 8+ | [VERIFIED-AT-SOURCE] |
| microRTS competition, https://sites.google.com/site/micrortsaicompetition | site | 2025 edition at IEEE CoG; 2026 "MicroRTS LLM Game AI Competition" at IJCNN (WCCI), deadline 2026-04-30 | n/a | Results pages 2017 to 2025. 2025 rules: 100 ms per game cycle, 16x16 public maps plus hidden maps, round robin, and source code must be public to enter. | n/a | [VERIFIED-AT-SOURCE] (two pages fetched, consistent) |
| [drchangliu/MicroRTS](https://github.com/drchangliu/MicroRTS) | GPL-3.0 (fork) | 2026-09-25 | 0 | Fork hosting the 2026 LLM-agent competition document and submit page. | Java | [VERIFIED-AT-SOURCE] (repo only) |

Papers: Gym-µRTS (2105.13807, 2021-05-21): best agent beats every past-competition bot tested on a
single map after about 60 hours on one GPU and three vCPUs. A Competition Winning Deep RL Agent in
microRTS (2402.08112, 2024-02-12): RAISocketAI, first DRL winner, after five mostly scripted
winners. Both `[VERIFIED-AT-SOURCE]` (abstract). Throughput: the Gym-µRTS paper gives no
steps-per-second figure; its Table III lists 300,000,000 time steps and the text says 63 hours,
about 1,300 training steps a second including learning (derived) `[SINGLE-SOURCE]` (arXiv HTML).

Notes. Best fixed pool of the eight: a decade of competition winners, frozen in one jar, already
callable from Python. The catch is maintenance: both repos are officially deprecated, so any
install break is ours to fix. GPL-3.0 engine: run it as a separate process, do not vendor it into
this MIT repo. No live ladder; the yearly competition is the outward target.

## 3. Pokémon Showdown via poke-env

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [hsahovic/poke-env](https://github.com/hsahovic/poke-env) | MIT | 2026-11-30; release 0.17.0 on 2026-11-15 | 545 | Python client for scripted, self-play and RL bots. Baselines: RandomPlayer, MaxBasePowerPlayer, SimpleHeuristicsPlayer. README recommends a local server run with `--no-security`. | Python 3.10+, Node | [VERIFIED-AT-SOURCE] |
| [smogon/pokemon-showdown](https://github.com/smogon/pokemon-showdown) | MIT | 2026-12-02 | 6.1k | The server and simulator. `./pokemon-showdown simulate-battle` runs a battle over stdin and stdout with no server. | Node | [VERIFIED-AT-SOURCE] |
| [UT-Austin-RPL/metamon](https://github.com/UT-Austin-RPL/metamon) | MIT | 2026-07-23 | 151 | 5M+ trajectories reconstructed from human battles, 20M+ self-play, "40+ baseline policies" with every checkpoint on Hugging Face, `BattleAgainstBaseline` and `QueueOnLocalLadder` envs. README says ratings reach the 90 to 99th percentile against humans. | GPU, amago | [VERIFIED-AT-SOURCE] |
| [pkmn/engine](https://github.com/pkmn/engine) | MIT | 2026-11-21 | 379 | Zig engine, "more than 1000x faster" than the patched Showdown simulator for supported formats. Status WIP: stage 1 (Gen I and II) in progress. | Zig master | [VERIFIED-AT-SOURCE] |
| Public replays, https://replay.pokemonshowdown.com/search.json | site | newest upload 2026-12-02 | n/a | JSON search of public replays with ratings (gen9ou query returned live results). | none | [VERIFIED-AT-SOURCE] |
| Bot policy, https://www.smogon.com/forums/threads/3789528/ | forum | 2026-10-09 to 2026-10-20 | n/a | "Initial policy on bots": a bot registry "is mandatory", "Running a bot without this is a bannable offense", playing bots is opt-in, and (2026-10-20) "battles against bots will not affect the ratings of humans". | n/a | [VERIFIED-AT-SOURCE] (two fetches, consistent quotes) |
| PokeAgent leaderboard, https://battling.pokeagentchallenge.com/ | site | n/a | n/a | Live bot leaderboard named in the PokeAgent paper and the metamon README. Returned HTTP 530 on 2026-12-02. | n/a | [SINGLE-SOURCE] |

Papers: Human-Level Competitive Pokémon via Scalable Offline RL with Transformers (2504.04395,
2025-04-06): agents trained on reconstructed replays reach the top 10% of active players
anonymously. PokéChamp (2503.04094, 2025-03-06): LLM minimax agent, projected 1300 to 1500 Elo
on the ladder, 3M-game dataset. The PokeAgent Challenge (2603.15563, 2026-03-16): NeurIPS 2025,
20M+ battle trajectories, 100+ teams, now a living benchmark. All `[VERIFIED-AT-SOURCE]`
(abstract).

Notes. Strongest on data, ladder and fixed opponents at once, all MIT. Simulator speed for
Showdown itself is not stated anywhere read `[NOT FOUND]`; the pkmn/engine claim is relative and
covers old generations only. Transfer to SC2 is the weakest of the strategy games: turn-based,
team building, heavy stochasticity. What transfers is the evaluation method (fixed checkpoint
pool, live rating, a large human dataset).

## 4. Rocket League via RLGym, RocketSim and RLBot

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [RLGym/rlgym](https://github.com/RLGym/rlgym) | Apache-2.0 | 2026-05-16 | 259 | Gym-style API; `rlgym[rl-sim]` installs only the RocketSim packages. | Python | [VERIFIED-AT-SOURCE] |
| [ZealanL/RocketSim](https://github.com/ZealanL/RocketSim) | MIT | 2026-12-01 | 214 | Standalone C++ physics sim. README: one thread with two cars simulates "around 20 minutes of game time every second". Install step needs arena collision meshes dumped from the game with RLArenaCollisionDumper. | the game once, for meshes | [VERIFIED-AT-SOURCE] |
| [RLBot/core](https://github.com/RLBot/core) and [RLBot/python-interface](https://github.com/RLBot/python-interface) | MIT | 2026-12-02 | 19, 6 | RLBot v5 server and Python client. `Bridge.dll` is closed source under an agreement with Psyonix. Linux via Proton (Steam) or Legendary and Heroic (Epic); macOS dropped. | the game | [VERIFIED-AT-SOURCE] |
| [RLBot/botpack](https://github.com/RLBot/botpack) | NOASSERTION (README: MIT unless a submodule says otherwise) | 2026-12-01; release r-59 on 2026-12-01 | 6 | Versioned pack of community bots as submodules. Rules: open source, a version in the agent id, and a skill cap ("must not be in the top 100 ... if your bot is equal to Galactus or better, it's too good"). | the game | [VERIFIED-AT-SOURCE] |
| RLBot tournaments | wiki | n/a | n/a | Community guidelines: organizers run tournaments and ranked events, ranked games on braacket.com, a fork rule. No standing automated ladder found. | n/a | [VERIFIED-AT-SOURCE] (wiki files) |

Papers: On the Verge of Solving Rocket League using Deep RL and Sim-to-sim Transfer (2205.05061,
2022-05-10); Lucy-SKG (2305.15801, 2023-05-25). Both `[VERIFIED-AT-SOURCE]` (title, date; abstract
for the first).

Notes. Throughput is excellent in RocketSim, and the botpack is a versioned opponent pool, but its
top bots are capped out by rule, so the pool is deliberately weak. The real game is needed for
any final evaluation, and there is no 24/7 ladder. Continuous control of one car transfers little
to SC2 macro.

## 5. Kaggle: Lux AI seasons 1 to 3, Halite, Kore

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [Lux-AI-Challenge/Lux-Design-S1](https://github.com/Lux-AI-Challenge/Lux-Design-S1) (Lux-Design-2021 redirects here) | Apache-2.0 | 2022-07-15 | 904 | Season 1 engine; ran on Kaggle until 2021-12-06. CLI runs local leaderboards. | Node | [VERIFIED-AT-SOURCE] |
| [Lux-AI-Challenge/Lux-Design-S2](https://github.com/Lux-AI-Challenge/Lux-Design-S2) | Apache-2.0 | 2024-01-25 | 398 | Season 2 (NeurIPS 2023, to 2023-11-17). README lists a JAX env and a "dataset of past episodes of game play from hundreds of human-written agents". | Python, JAX optional | [VERIFIED-AT-SOURCE] |
| [Lux-AI-Challenge/Lux-Design-S3](https://github.com/Lux-AI-Challenge/Lux-Design-S3) | Apache-2.0 | 2025-02-05 | 354 | Season 3 (NeurIPS 2024): partial observability, best of 5 on one randomized map. JAX env, GPU optional. | Python 3.11, JAX | [VERIFIED-AT-SOURCE] |
| [Kaggle/kaggle-environments](https://github.com/Kaggle/kaggle-environments) | Apache-2.0 | 2026-11-23 | 459 | One harness holding `lux_ai_2021`, `lux_ai_s2`, `lux_ai_s3`, `halite`, `kore_fleets` and others. | Python | [VERIFIED-AT-SOURCE] |
| Published top agents | per repo | n/a | n/a | S1: IsaiahPressman/Kaggle_Lux_AI_2021 (MIT, Toad Brigade write-up, 107 stars). S2: ryandy/Lux-S2-public and Lux-S2-neurips-public ("1st place solution", Apache-2.0). S3: andreyd41/lux3-bot ("3rd Place", Apache-2.0). Kore: qihuazhong/kore-2022 (4th place, no license). | varies | [VERIFIED-AT-SOURCE] (repo metadata and description only) |
| [HaliteChallenge/Halite-III](https://github.com/HaliteChallenge/Halite-III) (also Halite, Halite-II) | MIT | 2026-11-05 (only dependency bumps, 2026-10-05) | 203 | Two Sigma engines and starter kits. halite.io now redirects to twosigma.com. | C++ engine | [VERIFIED-AT-SOURCE] |

Paper: Centralized control for multi-agent RL in a complex Real-Time-Strategy game (2304.13004,
2023-04-25), on Lux AI season 2. `[VERIFIED-AT-SOURCE]` (abstract). A Lux season 2 NeurIPS paper is
cited in the S2 README but was not checked at arXiv `[SECONDARY]`.

Notes. Open engines and published winners give a fixed pool per season, but every competition is
closed: no live ladder, and the Lux S3 1st place repo was not found `[NOT FOUND]`. Kaggle's
winner-licence rules for these competitions were not read `[NOT FOUND]`; treat each agent's own
repo licence as binding.

## 6. MIT Battlecode

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [battlecode/battlecode26](https://github.com/battlecode/battlecode26) | None | 2026-10-20 | 7 | Dev repo: Java engine, specs, client, example bots, `./gradlew headless`. | Java | [VERIFIED-AT-SOURCE] |
| [battlecode/battlecode26-scaffold](https://github.com/battlecode/battlecode26-scaffold) and lecture player | AGPL-3.0 | 2026-01-24 | 15 | Competitor scaffold and the reference bot coded in lectures. | Java or Python | [VERIFIED-AT-SOURCE] |
| Python crossplay docs (`engine/src/crossplay_python/python_docs.md`) | in repo | v1.2.2 | n/a | Python bots allowed in 2026, but only `battlecode26`, `random`, `math`, `enum` and local files may be imported, because bytecode counting needs it. | n/a | [VERIFIED-AT-SOURCE] |
| [battlecode/galaxy](https://github.com/battlecode/galaxy) | MIT | 2026-11-07 | 14 | Competition site backend; code has ranked scrimmage fields. | n/a | [VERIFIED-AT-SOURCE] (code search) |
| https://battlecode.org/ | site | n/a | n/a | Battlecode 2027: registration opens 2026-12-01, starts 2027-01-04, finals 2027-01-31. "Anyone is welcome", but only student teams are eligible beyond the Sprint Tournaments. | n/a | [VERIFIED-AT-SOURCE] (two fetches, consistent) |

Papers: none found in an arXiv abstract search for "Battlecode" `[NOT FOUND]`.

Notes. The game changes every year (separate battlecode24, 25, 26 repos), so bots and results do
not carry over and there is no fixed pool across seasons. Engine repos carry no license file. The
import whitelist rules out a neural policy in Python. Low fit.

## 7. Generals.io

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [strakam/generals-bots](https://github.com/strakam/generals-bots) | MIT (LICENSE file; GitHub says NOASSERTION) | 2026-10-10; last release v2.5.0 on 2024-12-31 | 133 | JAX simulator, "10M+ steps/second", Gymnasium and PettingZoo compatible, RandomAgent and ExpanderAgent, `generals.remote.autopilot` to deploy. README: 10,000 ranked 2026 games replay with boards identical to generals.io's engine. | JAX | [VERIFIED-AT-SOURCE] |
| Bot API, https://dev.generals.io/api | site | n/a | n/a | socket.io API to `botws.generals.io`, bot name tag "[Bot]". FAQ: "Can bots play on other servers? Nope. Bots are only allowed to play on the Bot server." Replays page: "over 200,000 real game replays" in a downloadable archive, `.gioreplay` JSON. | none | [VERIFIED-AT-SOURCE] (strings read from the site's own script) |
| Bot server, https://bot.generals.io/ | site | answers HTTP 200 | n/a | Server where humans and bots play, with replays at `bot.generals.io/replays/<id>`. | n/a | [VERIFIED-AT-SOURCE] |

Papers: Artificial Generals Intelligence (2507.06825, 2025-07-09): env plus a reference agent in
the top 0.003% of the 1v1 human leaderboard after 36 hours on one H100. Superhuman AI for
Generals.io Using Self-Play RL (2606.23348, 2026-06-22): plain policy-gradient self-play, seven
days on four GPUs, first in all ten weekly standings on "the public 1v1 ladder", and a JAX
simulator over 40M frames a second on one GPU. Both `[VERIFIED-AT-SOURCE]` (abstract).

Notes. Throughput, data and a bot ladder are all here; the simulator is MIT (see the licence
correction below). Prior art is already at superhuman
level as of June 2026, so a learned Generals bot is a reproduction, not a finding. Open
discrepancy: the site FAQ confines bots to the bot server, while 2606.23348 reports standings on
"the public 1v1 ladder"; which ladder that is was not resolved (the paper body was not read).

Licence correction (2026-12-02, review of pull request 5): the MIT licence in the table covers the
`generals-bots` software only (LICENSE, "Copyright (c) 2024, Matej Straka", at `954927f`). The 200k
replays come from the game's operator, and no licence grant for that archive or the bot server was
found, so their terms are unverified until the distributor states them. The simulator author's
separate curated replay dataset on Hugging Face (`strakammm/generals_io_replays`, 18,803 replays)
is tagged `license: apache-2.0` in its dataset card. `[VERIFIED-AT-SOURCE]`

## 8. SMAX in JaxMARL

| Item | Lic | Push | Stars | What it gives us | Needs | Tag |
|---|---|---|---|---|---|---|
| [bold-lab-ai/JaxMARL](https://github.com/bold-lab-ai/JaxMARL) | Apache-2.0 | 2026-11-30; release v0.2.0 on 2026-09-10 | 883 | Active. SMAX scenarios 2s3z, 3s5z, 5m_vs_6m, 10m_vs_11m, 27m_vs_30m, 3s5z_vs_3s6z, 3s_vs_5z, 6h_vs_8z and `smacv2_5/10/20_units`. Fixed opponent is `HeuristicEnemySMAX` (`heuristic_enemy.py`); self-play reward mode exists. Ticks 8 times per agent step. | JAX, GPU | [VERIFIED-AT-SOURCE] |

Paper: JaxMARL (2311.10090, 2023-11-16) calls SMAX "a JAX-based approximate reimplementation" of
SMAC that removes the SC2 engine; SMAC (1902.04043) and SMACv2 (2212.07489) are the real-engine
references. `[VERIFIED-AT-SOURCE]` (abstract). The repo README calls it a "simplified version".

Notes. KNOWN-TO-REPO: experiment `b0_smax_ippo_vs_mappo` already uses a vendored copy. No ladder,
no human data, one heuristic opponent family. Its role is a cheap micro testbed, not a new track.

## Fit rating

Scale: H good, M usable with work, L poor. Transfer means value carried back to SC2 work.

| Game | Fixed opponents | Throughput | Ladder | Data | Licence and terms | Transfer to SC2 |
|---|---|---|---|---|---|---|
| Brood War | H: AIIDE bots with source, 2011 to 2026 | L: real game, Wine | H: BASIL 24/7, live replays | H: StarData, BASIL, AIIDE replays | L: 1.16.1 binary provenance, per-bot licences, LGPL API | H |
| microRTS | H: frozen winners in one jar | M to H | M: yearly competition, no ladder | L | M: GPL engine, MIT wrapper, deprecated | H for RTS structure |
| Pokémon Showdown | H: metamon 40+ checkpoints, heuristics | M (Node sim) | H with new registry rule | H: replays API, 5M to 20M+ trajectories | H: MIT throughout; bot registry required | L |
| Rocket League | M: versioned botpack, capped skill | H: RocketSim | L: events only | L | M: closed bridge, game needed | L |
| Lux, Halite, Kore | M: published winners per season | H: JAX for Lux S2 and S3 | L: all closed | M: Lux episodes | H: Apache or MIT engines | M |
| Battlecode | L: new game each year | M | M: in season only, students for main events | L | L: no engine licence, AGPL scaffold | L |
| Generals.io | L to M: two scripted agents; release of the papers' trained agents not checked | H: 10M+ steps a second | H: bot server | H: 200k replays | M: simulator MIT, archive terms unverified | M |
| SMAX | M: one heuristic enemy | H | L | L | H: Apache-2.0 | M: micro only |

## Recommendation ranking

1. microRTS: cheapest real RTS with the best frozen pool, already callable from Python; accept
   that we maintain the install ourselves.
2. Generals.io: fast sim, live bot server and 200k replays (simulator MIT, archive terms
   unverified); strong prior art means it is
   a harness and method test, not a novelty claim.
3. Pokémon Showdown: best data and opponent pool and a live ladder with a written bot policy;
   low SC2 transfer.
4. Brood War: highest transfer and a live 24/7 ladder, but it repeats SC2's platform cost on
   older, Windows-bound tooling with an unclear binary source.
5. SMAX: keep as the existing micro testbed; not a new track.
6. Lux AI: good engines and published winners, no live target.
7. Rocket League: fast sim, weak capped pool, no ladder, little transfer.
8. Battlecode: yearly reset, student-only main events, no neural Python bots.

## Watch items

| Item | Grade | Why |
|---|---|---|
| microRTS and MicroRTS-Py deprecated 2025-08-11 | NEW-LOAD-BEARING | Any microRTS plan must pin versions and own fixes. |
| 2606.23348 superhuman Generals.io self-play | NEW-LOAD-BEARING | Kills novelty for a learned Generals bot. |
| Showdown bot registry, October 2026 | NEW-LOAD-BEARING | An outward Pokémon bot must register first or risk a ban. |
| MicroRTS-Py frozen bot pool (`microrts_ai.py`) | CANDIDATE | A fixed pool of named winners at zero cost. |
| generals-bots plus bot.generals.io | CANDIDATE | Fast sim with a live outward ladder. |
| metamon baselines | CANDIDATE | Versioned checkpoint pool for a Pokémon pre-registration. |
| BASIL ladder and AIIDE 2026 bot folders | CANDIDATE | Only live 24/7 RTS bot ladder found besides AI Arena. |
| SMAX, Gym-µRTS paper | KNOWN-TO-REPO | Experiment b0; reading-list row. |
| PokeAgent leaderboard, pkmn/engine, Battlecode 2027, microRTS 2026 LLM track | ADJACENT-WATCH | Live or upcoming, not on our path now. |
| Halite, Kore, Rocket League botpack | OFF-TARGET | Closed, capped, or little transfer. |

## Open slices (narrow, falsifiable)

- MicroRTS-Py install: on WSL 2 with Python 3.12 and a current JDK, `ppo_gridnet_eval.py --ai
  coacAI` either finishes one game or fails. Kill microRTS as a side track if it cannot be made to
  run in one session without patching the engine.
- microRTS pool: the registered TrueSkill order of the frozen bots in `league.db` is reproduced
  (same top three) from a fresh round robin of 20 games per pair on one 16x16 map. If not, the
  pool is not stable enough to pre-register against.
- generals-bots fidelity: the README's claim that 10,000 ranked 2026 games replay identically is
  checked on 100 eligible replays from the same kind of corpus it was made on: ranked base-game
  1v1 `.gior` replays in formats 16 and 18, kept only if they pass upstream's preparation filter
  (`replay_prep.py`, which excludes ladder event days with modifiers or map features such as
  swamps), with our board compared to the site engine's tile by tile at every tick by
  `board_diff.py`. Any board mismatch on those kills it as an evaluation sim. Corrected again
  2026-12-02 (third review of pull request 5): the published result is "10,000 base-game replays"
  of "ranked 1v1 replays of the current game (replay formats 16 and 18, 2026)", "boards identical
  to the site's engine at every in-game tick" (`paper/validation/README.md` at `954927f`); an
  event replay with modifiers is outside it. `[VERIFIED-AT-SOURCE]` Corrected 2026-12-02 (review of pull request 5): the earlier plan sampled the 200k
  archive, but the validator behind the 10,000-game figure targets "current-format generals.io
  games (.gior, format 16+) ... under today's rules" (`paper/validation/replay_recent.py` at
  commit `954927f`), while the official tools for the older archive support "Only Replay versions
  5, 6, and 7", and "The only difference between versions 5 and 6 is city regeneration"
  (vzhou842/generals.io-Replay-Utils README at `552664d`). A mismatch on old-format replays could
  be an expected rule difference, not a simulator bug. `[VERIFIED-AT-SOURCE]`
- Generals ladder rule: read 2606.23348 through the research pipeline and settle whether "the
  public 1v1 ladder" is the bot server. If it is the human ladder, the FAQ rule is out of date.
- Brood War binary: find a Blizzard statement that permits the 1.16.1 copy sc-docker uses. If none
  is found, Brood War stays read-only for this lab.

## Not found or unverified

- Licence status of the ICCup 1.16.1 Brood War copy used by sc-docker.
- Pokémon Showdown simulator throughput (battles a second) from any primary source.
- Lux AI season 3 first-place code; Kaggle winner-licence terms for Lux, Halite and Kore.
- Battlecode papers on arXiv; a Battlecode engine licence.
- Which ladder 2606.23348 used; whether OpenBW runs without Blizzard data files.
- BASIL bot count from its ranking page (the table loads by script); the count above is from the
  data server listing.
- PokeAgent leaderboard contents (site returned HTTP 530).

## Confabulation and tooling catches

- WebFetch on davechurchill.ca/starcraft read "The AIIDE Competition has finished!" as the
  competition having ended for good; the results JSON shows AIIDE 2026 (updated 2026-10-24) and
  CoG 2026. Caught by reading the raw results file.
- The WebSearch summary for microRTS 2025 said the competition "will feature only one track" and
  then named two; the competition page lists a classic and an informal track. Caught by fetching
  the page.
- Tooling, not a model error: `gh repo view --json licenseInfo` reported no license for every
  repo, including MIT and Apache ones; `gh api repos/...` was used instead.

Count: 2 confabulation catches, 1 tooling catch.
