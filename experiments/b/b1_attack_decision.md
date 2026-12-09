# B1: attack_decision. PRE-REGISTRATION (DRAFT, NOT FROZEN)

Frozen on: YYYY-MM-DD   Commit at freeze: <hash>   (edit only before the first evaluation game)

Registration sha256: <64 hex>

Status: DRAFT of 2026-12-08. Nothing is built and no game is played for it. Values in angle
brackets are not chosen yet; each open choice is listed under "Open before the freeze". This draft
replaces the idea of a multi-agent trainer for the first learned policy: "when to attack" is one
decision by one policy, trained in the real game on the CPU (B0 closed unbanked on 2026-12-08).

## Question

With production, unit control and every other rule identical, does a learned attack decision win
more games against the Terran built-in AI at level <L> than the best fixed army-supply threshold?

## Hypothesis

- H1: the learned policy's win rate is at least 0.10 above the baseline's on the evaluation games
  of the two training maps (paired difference, lower bound of the 95 percent interval above 0 and
  point estimate at least 0.10).
- H0: the paired difference is 0.

## Bots under test

- Candidate: scripted Protoss bot v5 at <commit>, with the `attack` decision point (below) answered
  by the learned policy <policy file, sha256>.
- Baseline: the same commit, with `attack` answered by the fixed threshold that A2 selects
  (<threshold>; today's rule is 30 waiting army supply). It is the strongest scripted baseline:
  the same bot with its best tuned rule.

### Decision-point interface (built before the freeze, changes no behaviour)

A decision point is a named choice the bot makes by a fixed rule today. The interface makes each
one answerable by a policy object, with the current rule as the default policy.

- `bots/decisions.py` (new): `Policy.decide(name, features, options) -> option`.
  `ScriptedPolicy` holds today's rules. The bot calls `self.policy.decide(...)` where it now calls
  the rule.
- First decision point, `attack`: options `hold` and `send`. It replaces
  `helpers.should_attack(supply, ATTACK_SUPPLY)` in `ProtossV5.attack`. It is asked at most once
  per game second while fresh army units wait at the rally point; `send` sends every waiting unit,
  as now.
- Features, version 1, all read at decision time: game time; waiting army supply; army supply
  already out in waves; workers; ready bases; minerals; gas; supply left; waves sent so far; army
  value lost and killed so far; whether Warpgate and each upgrade are done; the largest enemy army
  supply seen at once so far; enemy structures seen. The last two need a small memory of what was
  seen, which the bot does not keep today. Adding it must not change what the bot does.
- Every decision is written to the game summary as `{t, name, features, option}`, so each game
  also yields data for later imitation or analysis.
- Later decision points, not part of B1, each a switch or threshold today: expand, Gateway count,
  gas, unit choice, tech and upgrades, chrono target, and a retreat rule (the bot has none).

### Learned policy and training

- Policy class: a linear rule on the standardised features, `send` when `w . x + b > 0`. It
  contains every fixed threshold on waiting army supply, so the baseline is one point of it.
- Training: the cross-entropy method on win rate in the real game. Population <16>, <G> games per
  candidate on training seeds, the best quarter refits the sampling distribution, at most <15>
  rounds and at most <5,000> training games in all, fixed before training starts. Games run
  through the development batch runner with Python's generator pinned, so a game replays from its
  seed. CPU only.
- The policy that plays the evaluation is the mean of the last round's distribution, chosen before
  any evaluation game. No evaluation game informs training or selection.

## Opponent pool

Terran built-in AI, level <L>, AIBuild RandomBuild, for training and for the primary evaluation.
<L> is the lowest level the frozen v5 bot fails by the A1 rule (expected 6 or 7). Secondary,
reported apart and never pooled with the primary: Zerg and Protoss at level <L>, which training
does not see. No opponent is added or removed after the first evaluation game.

## Map pool

- Training maps: AcropolisLE and Simple64 (the A1 maps, versions as recorded in A1).
- Held-out map: <one installed ladder map that neither A2 nor training has touched>, named at the
  freeze. Start positions are set by the seed.

## Game count and seeds

- Evaluation: <100> seeds per map on 3 maps; both bots play every seed, so 300 pairs and 600
  games against the primary opponent (about 7 hours one at a time at 40 s a game), plus <50> pairs
  per secondary race on AcropolisLE.
- Evaluation seeds: <20000 to 20099>, used once. Training seeds: <10000 to 19999>. Development
  seeds stay below 10000 and exclude A1's 1000 to 1349. The three ranges are disjoint.
- Game version 4.9.2 (Base74741), burnysc2 7.3.0, game time limit 30 minutes; all re-checked at
  the freeze.

## Primary metric

Paired difference in win rate, candidate minus baseline, over the 200 evaluation pairs on the two
training maps, with a 95 percent paired bootstrap interval that resamples seeds. A draw, crash or
timeout is a loss. Higher is better. The held-out map (100 pairs) and each secondary race are
reported separately with the same interval. Expected precision, an estimate to redo at the freeze:
if 30 percent of pairs are discordant, the half-width on 200 pairs is about 0.08.

## Stopping rule

Fixed N, no interim looks. Training stops at its registered budget, not when the training win rate
looks good. Stop early only for a harness failure; a restart replays the full batch.

## Controls

- C1. With `ScriptedPolicy`, the refactored bot plays 20 pinned seeds identically to the commit
  before the refactor (same result, length and 30-second samples). Shows the interface alone
  changes nothing.
- C2. The policy class with weights set to the fixed threshold plays 20 pinned seeds identically
  to the baseline. Shows any difference comes from the learned weights.
- C3. A policy that never sends wins no game at level <L>. Shows the decision matters.
- C4. Replay audit of 10 random candidate wins for a single exploit, with the win-condition mix.

## Multiple-testing accounting

One primary comparison: the one selected policy against the baseline, on evaluation seeds touched
once. Every training configuration tried before the freeze (feature sets, population sizes, the
A2 grid) is counted and listed in the post-freeze record. The held-out map and the secondary races
are secondary and labelled so.

## Kill criteria (any one ends the experiment)

- K1. The upper bound of the primary interval is below 0.10: the learned decision is not worth
  its complexity at this level.
- K2. On the held-out map the upper bound of the interval is below 0: the policy is fitted to the
  training maps.
- K3. Crashes and timeouts above 5 percent of evaluation games in either arm.
- K4. C1, C2 or C3 fails, or C4 finds most audited wins resting on one exploit.

## Null result plan

If H0 stands, bank the interval and the minimum detectable difference at this N as a LEARNINGS
entry: a linear attack rule on these features does not beat the tuned threshold at level <L>. A
larger follow-up is justified only by a point estimate above 0.05 with an interval too wide to
decide; a different policy class or feature set is a new registration, not a rerun.

## Modes

`--quick` runs offline checks with no game (policy class, feature extraction on recorded samples,
interval code on synthetic pairs). `--train` runs the registered training budget on training seeds.
`--full` plays the registered evaluation once and writes the per-game results file.

## Open before the freeze

1. A frozen v5 base commit, and its level <L> from an A1-style ladder.
2. A2 run on development seeds: the fixed threshold the baseline uses.
3. A prior-art sweep on learned attack timing (assume known until shown otherwise).
4. The smallest gain worth the complexity (0.10 above is a placeholder; Owen's choice).
5. The training budget and whether training games may run several at once (Owen's say-so; the
   evaluation is over 7 hours, close to the 8-hour line for a pre-freeze adversary pass).
6. The held-out map, installed on the Linux build before the freeze.
7. The interface and C1 merged first, as their own change.

## Post-freeze record

Dated amendments, status and results go below this heading. Everything above it, from the first
section heading, is covered by the registration hash and is not edited after the freeze.
