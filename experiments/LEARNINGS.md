# LEARNINGS

The canonical record of findings. One monotonic number series, **newest first**. Cite as
"LEARNINGS #N" everywhere else. Entry format:

```
### N. UPPERCASE ONE-SENTENCE FINDING (experiment or sweep id, date): scope sentence
Trigger. Artifacts (relative links). Result (win rate with interval, games, opponents, maps).
Pre-registration outcome. Adversary verdict. Grade.
Addendum (date): later corrections appended below, never edited in place.
```

Numbering starts at #1. Nothing has been banked yet.

## Experimental findings

### 1. THE SCRIPTED MACRO BOT REACHES L* = 4 (MEDIUMHARD) AGAINST THE TERRAN BUILT-IN AI, THREE WINS ABOVE THE BAR AND MAP-DEPENDENT (a1, 2026-12-03): A1 baseline: the scripted Protoss macro bot (version 4) reaches L* = 4 against the Terran built-in AI (python-sc2 level 4, MediumHard, random build) under the registered rule, on 35 of 50 games at level 4, 95 per cent Wilson [0.562, 0.809], three wins above the 32-win bar and flagged map-dependent (AcropolisLE 23/25 [0.750, 0.978], Simple64 12/25 [0.300, 0.665]); level 5 fails at 27/50 [0.404, 0.670]; a baseline against a weak scripted opponent, not a measure of playing strength.

Trigger: frame A1-baseline (TODO.md), staircase step 1. Artifacts:
[registration](a/a1_macro_vs_builtin.md) (FROZEN 2026-12-03),
[results](a/a1_macro_vs_builtin_results.csv), [summary](a/_evidence/a1_full_summary.txt),
[D0](a/_evidence/a1_determinism.txt), [C3 audit](a/_evidence/a1_c3_audit.md),
[adversary report](a/_a1_macro_vs_builtin_postRun_adversary.md).
Result: 350 evaluation games (25 per level per map, levels 1 to 7, Simple64 and AcropolisLE,
Linux build 4.9.2, Base74741, burnysc2 7.3.0, bot commit 083ff1a, seeds 1000 to 1349) plus
controls. Pooled wins with 95 per cent Wilson intervals: level 1, 50/50 [0.929, 1.000]; level 2,
47/50 [0.838, 0.979]; level 3, 44/50 [0.762, 0.944]; level 4, 35/50 [0.562, 0.809]; level 5, 27/50
[0.404, 0.670]; level 6, 6/50 [0.056, 0.238]; level 7, 5/50 [0.043, 0.214]. Outright defeats at
levels 1 through 7 were 0, 3, 5, 15, 22, 44 and 45, respectively. Crashes 0, undecided 0, ties 2
(seed 1142, level 3, AcropolisLE, 1201.4 s; seed 1240, level 5, AcropolisLE, 1195.4 s); both
ended below the registered 30-minute limit, so what ended them is not established. Wins within
15 minutes at level 4: 30/50 [0.462, 0.724], below the bar, so the level 4 pass depends on games
longer than 15 minutes. Level 4 is three wins above the bar: 31/50 would fail it.
Pre-registration outcome: H1 (L* >= 4) holds, by a narrow margin and on a map-dependent level.
K1 clear (0 crashes), K2 clear (C1 5/5 Defeat, C1b 3/3 wins). K3 did not trigger. The Terran-view
follow-up on the ten C3 wins found zero wins attributed to a single exploit and one unresolved
late rebuilding case (seed 1179, the only audited level 4 win). Even counting that case yields
1/10, below the registered majority threshold. No restarts. D0 reproducible. Gate 8 does not
apply (this is the first baseline).
Adversary verdict: PASS_WITH_FIXES. The result, defeat and tie counts, and post-freeze record
include the required corrections. Grade: UNMOVED (all 60 independent recomputations matched).
