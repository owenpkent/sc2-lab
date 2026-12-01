# Prior art

Each claim below cites its source. "Local" sources are files kept off git
(`*.pdf` and `*.pptx` are gitignored).

Tags follow [CLAUDE.md](../CLAUDE.md#citation-discipline). Everything here is
`[SECONDARY]` so far: the Nature reference comes from search results, and the
local sections from a subagent's text extraction. Upgrade a claim to
`[VERIFIED-AT-SOURCE]` only after reading the primary text.

## Nature paper

Vinyals, O., Babuschkin, I., et al. (2019). "Grandmaster level in StarCraft II
using multi-agent reinforcement learning." *Nature* 575, 350-354. Published
online 30 October 2019. DOI 10.1038/s41586-019-1724-z. `[SECONDARY]`

- Paper: https://www.nature.com/articles/s41586-019-1724-z
- Free read-only full text (Springer Nature share link, as linked from
  DeepMind's blog): https://rdcu.be/bVI7G
- DeepMind summary: https://deepmind.google/discover/blog/alphastar-grandmaster-level-in-starcraft-ii-using-multi-agent-reinforcement-learning/

Headline: Grandmaster for all three races, rated above 99.8% of ranked
Battle.net players, under human-like constraints on APM, camera and latency.
Full text not yet read at source; the details below come from the two local
sources that summarize it.

## AlphaStar presentation (local pptx)

A 67-slide deck, "AlphaStar
and League Training". No author metadata. Probably the deck for lecture 23 of
the playlist below.

- **Constraints** (slides 33-37): camera view, about 110 ms network latency
  plus 370 ms observation delay, at most 22 non-duplicate actions per 5 s.
  The APM ablation puts that cap on a performance plateau.
- **Architecture** (38-43): entity and spatial encoders, a scatter connection
  onto the minimap, a deep LSTM core, autoregressive action heads (type,
  delay, queue, selected units, target, location). 139M weights in training,
  55M at inference. The critic sees more state than the actor.
- **Strategy statistic z**: the first 20 buildings and units plus cumulative
  stats from a human replay. The policy is conditioned on z, and z is zeroed
  10% of the time.
- **Supervised stage** (45): 971k replays from the top 22% of the ladder, one
  policy per race, KL loss to human actions.
- **RL stage** (46-50): actor-critic, reward of -1/0/+1 at game end, no
  discounting, off-policy. The value function uses TD(lambda) and sees
  opponent observations. The policy uses V-trace plus UPGO. KL to the
  supervised policy throughout. Pseudo-rewards for matching z (edit distance
  on build order, Hamming distance on stats) are on 25% of the time.
- **League** (51-62): prioritized fictitious self-play (PFSP) plus Nash
  weighting of the metagame, to avoid rock-paper-scissors cycles.

  | Role | Opponents | Snapshot | Reset to supervised |
  |---|---|---|---|
  | Main agents | 35% self-play, 50% PFSP | 2B steps | Never |
  | League exploiters | 100% PFSP | 2B steps or 70% win rate | 25% per snapshot |
  | Main exploiters | 50% main agents, 50% PFSP over main agents | 4B steps or 70% win rate | Always |

  The ablation gives the best result and lowest exploitability with all three
  roles.
- **Results**: final snapshots after 44 days of training rated above 99.8% of
  humans. Supervised-only agents rated above 84%.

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
  common-reward MARL. Likely the cheaper first testbed.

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
