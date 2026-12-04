# Prior art

Each claim below cites its source. "Local" sources are files kept off git
(`*.pdf` and `*.pptx` are gitignored).

Tags follow [CLAUDE.md](../CLAUDE.md#citation-discipline). The AlphaStar
section was checked on 2026-11-30 against the camera-ready author manuscript
(29 pages, Methods and Extended Data included, Supplementary Data not).
Page numbers are PDF pages of that manuscript, and quotes come from a text
extraction, spot-checked by a second read.

For league training, z, interface limits and the follow-up literature, see the claim-checked page
[research/alphastar-league.md](research/alphastar-league.md) (83 claims, each tied to a quote and an
independent entailment check). Full-game agents against the built-in AI and their interfaces are in
[research/sc2-full-game-builtin.md](research/sc2-full-game-builtin.md); evaluation and reporting
standards are in [research/marl-evaluation.md](research/marl-evaluation.md). When learned policies
learn and when they only act (centralized training with decentralized execution, frozen evaluation,
adapting between games) is in [research/training-vs-execution.md](research/training-vs-execution.md).

## B1 summary: interface and first learned policy (2026-12-01)

What the four claim-checked pages say about the B1 decision. Every bullet under "Sourced" is a
rendered claim on the linked page (`[VERIFIED-AT-SOURCE]`); "Our reading" is inference, not a
citation.

### Sourced

Interfaces ([sc2-full-game-builtin](research/sc2-full-game-builtin.md#interfaces)):

- PySC2 gives feature layers (screen and minimap) plus non-spatial observations, and about 300
  action functions with 13 argument types (Vinyals et al. 2017).
- The raw API gives a list of all visible units with their properties and no visual component;
  actions address units by id with no selection step (Vinyals et al. 2017).
- TStarBot-X extended an early PySC2 to expose unit attributes, game status and the tech tree (Han
  et al. 2020). AlphaStar used a camera-like interface; TStarBot-X removed the camera constraint
  ([alphastar-league](research/alphastar-league.md)).

What worked against the built-in AI ([sc2-full-game-builtin](research/sc2-full-game-builtin.md#agents-against-the-built-in-ai)):

- Flat RL from scratch could not beat even the easiest built-in AI on the full game, with outcome or
  game-score reward (Vinyals et al. 2017).
- Every agent that did beat it used macro actions or a hierarchy: TStarBots (165 hand-designed macro
  actions, Zerg vs Zerg, levels 1 to 10), Pang et al. 2018 and Liu et al. 2022 (macro actions mined
  from expert replays, Protoss vs Terran on Simple64, 93 per cent at level 7). Liu et al. 2022 then
  report 96, 97 and 94 per cent against levels 8, 9 and 10 for a 3-layer hierarchy trained against
  those cheating levels; the games, map and race behind those three numbers are not carried.
- On easy levels a single policy over macro actions is almost as good as a hierarchy; at level 7 the
  hierarchy is significantly better (Pang 2018, Liu 2022).
- Levels 8 to 10 cheat (vision, resources, both). A strong supervised model (SCC) won 0.91 to 0.97
  against level 7 but only 0.10 to 0.29 against Cheat Insane, out of 100 matches on Triton.

Compute ([sc2-full-game-builtin](research/sc2-full-game-builtin.md#compute-and-training)):

- Pang and Liu trained on one machine with 4 GPUs and 48 CPU threads; TStarBots used 3840 CPUs; the
  TStarBot-X league used 144 V100s and 13,440 cores for 57 days.

Testbeds ([smac-testbeds](research/smac-testbeds.md)):

- SMAX removes the StarCraft II engine (Rutherford 2023). SMAC needs a 3.7 GB download with SC2
  running alongside; SMAClite uses about a sixth of SMAC's memory but is slower per step in pure
  Python (Michalski 2023).
- In SMAC the built-in AI difficulty had no measurable effect on enemy behaviour in three tested
  maps (Michalski 2023), so SMAC difficulty is not an opponent-pool setting.

Evaluation ([marl-evaluation](research/marl-evaluation.md)):

- About 10 independent runs; report the interquartile mean with 95 per cent stratified bootstrap
  intervals and probability of improvement (Agarwal 2021, Gorsane 2022). A third of audited MARL
  papers reported no uncertainty at all (Gorsane 2022).

### Our reading (not sourced)

- The evidence favours a learned controller choosing among macro actions on top of scripted
  low-level behaviour, not a flat policy over raw actions. Our scripted Protoss macro bot is a
  natural action layer for that.
- Pang and Liu's setting (Protoss vs Terran, Simple64, one machine) is the closest published
  baseline we could match on this PC; their level 7 number is the bar to report against.
- Treat level 7 (Elite) as the top non-cheating opponent and levels 8 to 10 as a separate, harder
  step. Our win rates use Wilson intervals per [CLAUDE.md](../CLAUDE.md); IQM and bootstrap
  intervals apply across seeds of a learned policy.

### Gaps before B1

- python-sc2 (burnysc2): its README, cached as a grey source at a pinned commit, reports that it
  covers only the raw scripted interface and that graphics-based interfaces are not planned
  ([sc2-full-game-builtin](research/sc2-full-game-builtin.md#interfaces)). Its observation and
  action spaces in detail are still not carried.
- Game counts, maps and races behind Liu 2022's level 8 to 10 numbers are not carried.
- No source gives a games-per-opponent count for win-rate estimates against a fixed bot.

## Grandmaster target: what less compute has reached (2026-12-01)

Owen's long-term target is Grandmaster strength. Every claim below is rendered in
[gm-reduced-compute](research/gm-reduced-compute.md) (63 claims), unless marked as our reading.

### Sourced

- AlphaStar Final was rated at Grandmaster level for all three races on Battle.net, with each
  agent trained on 32 third-generation TPUs over 44 days (Vinyals 2019).
- Three later agents report human-level results with less compute, none with an official
  Battle.net rank. Their human matches are each for one race on one map (amended 2026-12-02,
  review of pull request 5: checkpoint age per result and hardware scope per figure):
  - TStarBot-X (Han 2020), Zerg versus Zerg on Kairos Junction. Its Table 5 gives the checkpoint
    of each series: 11:0 and 13:0 against two Master players at training days 47 and 49, and
    against Grandmaster players 3:0 and 4:1 at day 55 and 4:0 at day 57 (the prose reports the
    final agents after 57 days winning 7:0 and 4:1 against two Grandmasters). Hardware: 144 V100
    GPUs and 13,440 CPU cores for the whole league system, of which the authors generally assign
    32 GPUs to training the main agent. Match play: a GTX 1650 laptop for local games and one V100
    on a cloud machine for remote games. The authors say they cannot place it at an official level.
  - SCC (Wang 2020), Terran versus Terran on Triton for human matches: 3:2 against a
    GrandMaster-tier player at training day 39 and 5:0 against another at day 47, and 2:0 in each
    of two best-of-three matches against professionals; the longest training schedule is about
    58 days. Against the built-in Elite and CheatInsane bots its final agent wins 96 to 100 per
    cent as Terran against all three races on Triton, Kairos Junction and Catalyst. Its reinforcement
    learning ran only on Triton as Terran versus Terran, but the supervised model it starts from
    had seen Triton and Kairos Junction, so only Catalyst was unseen throughout training. Its
    hardware is not stated in a quotable passage.
  - Huang 2023 (Protoss versus Protoss on Kairos Junction): a win rate of no less than 50 per cent
    over 20 matches against each of three professionals after 50 days of league training, on 64
    V100 GPUs and 4600 CPU cores per agent. Match hardware is not stated.
- A large language model agent on home hardware (Ma 2024, arXiv v3): a fine-tuned Qwen1.8B needing
  4 GB of GPU memory has results of 0 of 10 against a professional (MMR 5918) and a Grandmaster
  (MMR 5001), 5 of 10 against a Gold player (MMR 2556) and 10 of 10 against a new player.
- Ladder bots and humans: the AI Arena 2025 tournament final is listed as NegativeZero 3-0 Xena
  (the top 16 ladder authors qualify), and ProBots published a 2022 replay pack of games against
  humans including Holyhit, described as a GM Protoss player. Both are grey sources and give no
  rating.
- Imitation alone: AlphaStar Supervised reached an average rating of 3,699, above 84 per cent of
  players (Vinyals 2019). Offline reinforcement learning on the same kind of data beats the
  published behaviour cloning agent 90 per cent of the time but stays far from AlphaStar Final
  (Mathieu 2023), and it has no human-referenced result.
- Han 2020 state that with orders of less computation a faithful reimplementation of AlphaStar's
  methods cannot succeed.
- The only human anchor for the built-in AI is informal: Sun 2018 cite forum discussions that put
  level 10 at Platinum to Diamond.

### Our reading (not sourced)

- No cached source reports training an agent to Grandmaster level on a single machine. Playing
  at that level needs far less: TStarBot-X played its Grandmaster games on one V100 and its Master
  games on a laptop GPU. The training figures are at different scopes: Huang states 64 V100s per
  agent; Han states 144 V100s for the whole learner and actor system, of which generally 32 train
  the main agent and the rest train exploiters or run inference; SCC states none. So they give no
  minimum, and the hardware needed to reproduce either result stays open. The earliest
  human-level checkpoint is SCC's 3:2 against a GrandMaster-tier player at day 39. One desktop GPU
  for training is outside everything published here, so this target has no recipe to reproduce.
- Ladder bots have played humans in exhibitions (ProBots against Holyhit in 2022), but no source
  relates a bot's ladder Elo to a human ladder rank, so the ladder is still a proxy of unknown
  human-equivalent strength.
- Beating level 10 is a real step but, on the informal anchor above, still far below Grandmaster.
- The staircase in [TODO.md](../TODO.md) follows from this: built-in levels, then the ladder,
  with any human-referenced check to be designed as invited-player matches, which is how all
  three reduced-compute papers did it.

## Nature paper

Vinyals, O., Babuschkin, I., et al. (2019). "Grandmaster level in StarCraft II
using multi-agent reinforcement learning." *Nature* 575, 350-354. Published
online 30 October 2019. DOI 10.1038/s41586-019-1724-z.

- Paper: https://www.nature.com/articles/s41586-019-1724-z
- Free read-only full text (Springer Nature share link, as linked from
  DeepMind's blog): https://rdcu.be/bVI7G
- DeepMind summary: https://deepmind.google/discover/blog/alphastar-grandmaster-level-in-starcraft-ii-using-multi-agent-reinforcement-learning/

### Results `[VERIFIED-AT-SOURCE]`

- Grandmaster for all three races, above 99.8% of officially ranked human
  players (p. 1). Final MMR: Protoss 6,275, Terran 6,048, Zerg 5,835 (p. 4).
- AlphaStar Mid sits in the top 0.5% and Final in about the top 0.15% (p. 8).
  Supervised-only agents rank above 84% of players, average MMR 3,699 (p. 4).
- Final agents trained for 44 days (p. 4). Evaluation: 30 games per race for
  Supervised, 60 for Mid, 30 more for Final (p. 4). The human pool was about
  90,000 players on the European server only (p. 17).

### Interface constraints `[VERIFIED-AT-SOURCE]`

- Camera view (p. 11).
- About 110 ms from frame observed to action executed. The 370 ms is the
  average wait the agent itself chooses before its next observation, not a
  fixed observation delay (p. 11; Extended Data Fig. 2, p. 24, shows 113 ms
  and 369 ms).
- At most 22 non-duplicate actions per five-second window (p. 11).
- APM ablation (Fig. 3G, p. 9): both lowering and raising the APM limit
  reduce performance (100% limit 1536 Elo, 200% 1540). The slide deck's
  "plateau" reading is not stated in the text.

### Architecture `[VERIFIED-AT-SOURCE]`

- Entity, spatial and scalar encoders, with self-attention (a transformer) over
  entities, scatter connections, a deep LSTM core and autoregressive action
  heads (pp. 2, 13; Extended Data, p. 25).
- Action arguments (Extended Data Table 2, p. 29): action type, selected units
  (a pointer network), target (one entity or one 256x256 location), queued,
  repeat, delay.
- 139 million weights in training, 55 million needed at inference (p. 13).
- The value functions also take the opponent's observations, during training
  only (p. 14).

### Strategy statistic z `[VERIFIED-AT-SOURCE]`

- z encodes the first 20 constructed buildings and units plus cumulative
  statistics. In supervised learning z is set to zero 10% of the time (p. 13).
- In RL, pseudo-rewards for following z: edit distance between sampled and
  executed build orders, and Hamming distance on cumulative statistics, each
  active with probability 25% (p. 14).

### Training `[VERIFIED-AT-SOURCE]`

- Supervised: 971,000 replays with MMR above 3500 (the top 22% of players)
  (p. 13).
- RL: reward -1 on a loss, 0 on a draw, +1 on a win, no discount (p. 14).
  Actor-critic. The policy is updated with V-trace plus UPGO (upgoing policy
  update), and values with TD(lambda) (pp. 14-15). The KL divergence to the
  supervised policy is minimized throughout (pp. 14-15).

### League `[VERIFIED-AT-SOURCE]` (p. 16)

| Role | Opponents | Snapshot added | Reset to supervised |
|---|---|---|---|
| Main agents | 35% self-play, 50% PFSP vs all past players, 15% PFSP vs forgotten main players and past main exploiters (self-play if none) | every 2x10^9 steps | never |
| League exploiters | PFSP vs the whole league | over 70% win rate vs all league players, or 2x10^9 steps | 25% chance per snapshot |
| Main exploiters | the main agents; half the time, if win probability is under 20%, PFSP with var weighting over players created by the main agents | over 70% win rate vs all three main agents, or 4x10^9 steps | always |

The 10^9 exponents were garbled in the text extraction; the deck's "2B" and
"4B" agree.

Ablation (Fig. 3A/B, p. 9): main agents alone 1540 Elo, plus main exploiters
1693, plus league exploiters 1824. The figure also plots exploitability
(relative population performance), but the text has no sentence saying all
three roles give the lowest exploitability. Verified for the Elo values only.

## AlphaStar presentation (local pptx)

A 67-slide deck, "AlphaStar and League Training", with no author metadata,
probably the deck for lecture 23 of the playlist below. It follows the paper
closely. Where the deck and the paper differ, the paper wins:

- The deck calls 370 ms an "observation delay". It is the agent's own average
  wait between observations.
- The deck says the APM cap sits on a "plateau". The paper says raising the
  cap also lowered performance.
- The deck gives league exploiters "100% PFSP", which the paper does not say,
  and leaves out the main agents' remaining 15%.
- The deck claims the lowest exploitability with all three roles. The text
  does not say so.

## MARL book (local pdf)

Albrecht, S. V., Christianos, F., Schafer, L. (2024). *Multi-Agent
Reinforcement Learning: Foundations and Modern Approaches*. MIT Press.
Free PDF from the authors at https://www.marl-book.com (book page = PDF page
minus 29).

- **9.9.3 "Grandmaster Level in StarCraft II: AlphaStar"** (pp. 298-301): the
  main treatment. Frames AlphaStar as RL plus population-based training in the
  PSRO family, and covers the league roles and the PFSP weighting f(x).
- **9.9.1-9.9.2** (pp. 292-295): PSRO background.
- **9.8** (p. 281): self-play in zero-sum games. **9.9** (p. 290): population
  training.
- **11.3.3** (about p. 327): SMAC, a smaller StarCraft II benchmark for
  common-reward MARL. Likely the cheaper first testbed; see the claim-checked
  [research/smac-testbeds.md](research/smac-testbeds.md).

## Lecture playlist

A MARL study group that follows the book chapter by chapter: 23 lectures,
about 35 hours.
https://www.youtube.com/playlist?list=PLYqXmZaxvwmzikjw-cNyZfI051ms05czB

- Lectures 16-19: AlphaZero, with a hands-on training pipeline.
- Lectures 20-22: population training (book 9.9).
- Lecture 23: AlphaStar introduction.
- Audio and transcripts are kept locally for study and are not redistributed
  here (`references/lectures/` is gitignored).

## Zeta process

This repo copies the research process from `W:\dev\zeta-function`, through
the domain port already made in `W:\dev\quant-research`: phase state,
pre-registration before any experiment, adversary and verifier roles,
numbered LEARNINGS, and a style gate. See `CLAUDE.md` and
`experiments/TEMPLATE_preregistration.md`.

The AlphaStar z statistic (above) is unrelated to Zeta. The shared name is
only a coincidence.
