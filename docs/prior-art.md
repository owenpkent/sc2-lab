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
standards are in [research/marl-evaluation.md](research/marl-evaluation.md).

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
