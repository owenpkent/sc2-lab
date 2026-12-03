# <ID>: <slug>. PRE-REGISTRATION (DRAFT, NOT FROZEN)

Frozen on: YYYY-MM-DD   Commit at freeze: <hash>   (edit only before the first evaluation game)

Registration sha256: <64 hex>

Freeze sequence: fill the frozen values, run the harness `--registration-hash` flag, paste the printed
hash on the line above, change the title's suffix to `(FROZEN YYYY-MM-DD)` (for example
`# A1: macro_vs_builtin. PRE-REGISTRATION (FROZEN 2026-12-10)`, the form the harnesses check),
register the experiment's frame in TODO.md unless it belongs to an open frame, and commit, all in
one commit. A pre-freeze adversary pass is needed only when the evaluation is expected to take more
than about 8 hours of compute. The hash covers everything from the first `## ` heading down to
`## Post-freeze record`; the harness `--full` refuses if that text changes afterwards.

## Question

<One sentence, falsifiable.>

## Hypothesis

- H1: <Directional, quantitative claim, e.g. bot B beats bot A by at least 10 points of win rate.>
- H0: <What "nothing there" looks like, stated numerically, e.g. win-rate difference is 0.>

## Bots under test

- Candidate: <name, commit hash>
- Baseline: <name, commit hash; the strongest scripted baseline, not only a weak built-in>

## Opponent pool

<Every opponent, fixed in advance: built-in race + difficulty + AIBuild, or bot name + commit.
Games per opponent. No opponent is added or removed after the first game.>

## Map pool

<Every map with version, fixed in advance. Games per map. Starting positions alternate or are
randomized by seed; state which.>

## Game count and seeds

- Total games: <N> (per opponent x map cell: <n>).
- Evaluation seeds: <range>. Training or development seeds: <disjoint range>.
- Game version, python-sc2 version, game time limit: <values>.

## Primary metric

Win rate = wins / games, with a 95 percent confidence interval: <Wilson for one bot, paired bootstrap
or difference-of-proportions interval for A/B>. Draws count as <half a win | a loss>. A crash, timeout
or disconnect counts as a loss: <yes | state otherwise>. Sign convention: <higher is better>.

## Stopping rule

Fixed N, no interim looks. <Or: sequential design with registered alpha spending, with the rule.>
Stop early only for a harness failure (not for a result); a restart replays the full pre-registered batch.

## Controls

<Self-play near 50 percent, a do-nothing bot loses, a shuffled-label check on the analysis, a replay
audit of a random sample of wins for exploits. State what each shows if H0 is true.>

## Multiple-testing accounting

Configurations tried: <N> (bots x builds x thresholds x opponents). Correction: <Bonferroni, Holm,
or a registered primary comparison with the rest labeled secondary>.

## Kill criteria (any one ends the experiment)

- K1. <e.g. lower bound of the win-rate difference interval is at or below 0>
- K2. <e.g. effect not present on held-out maps or opponents>
- K3. <e.g. crash rate above 5 percent, result not interpretable>

## Null result plan

<What is written and banked if H0 stands: the interval, the power or minimum detectable effect at this N,
and a LEARNINGS entry stating the null as a coordinate. A null is reported with the same prominence as a
win. State what would justify a larger follow-up and what would not.>

## Modes

`--quick` runs offline checks with no game (helpers, interval code, harness on synthetic results).
`--full` plays the registered batch once and writes the per-game results file.

## Post-freeze record

Dated amendments, status and results go below this heading. Everything above it, from the first
section heading, is covered by the registration hash and is not edited after the freeze.
