# Design proposals, 2026-12-01

**Status: decided and applied (2026-12-01).** The drafts below are kept as written. Owen's
decisions, from his review of pull request 2:

| Proposal | Decision | What was applied |
|---|---|---|
| P1, A1 per-map reporting | Approved | The paragraph is in the A1 registration under "Primary metric", with intervals to three decimals as asked. The harness prints the table after L* (`per_map_table`, `format_per_map`), with tests for the 25 and 7 case. |
| P2, B0 decision rule | Revised | The review showed a valid result where MAPPO has an 80 per cent probability of improvement and a mean win rate 13 points lower than IPPO's, so "the better method" was ambiguous. As revised: the trainer is chosen by the sign of D for a meaningful difference, only when the pipeline is fit; IPPO stays the default otherwise; a disagreement with PoI is reported in the first paragraph. The section is in the B0 registration as "What the result decides", and `summarise` returns the decision. The 280-run batch still waits on the pilot estimate and Owen's go. |
| P3, A2 and B1 direction | Approved | The A2 and B1 lines in TODO are reworded. B1 must state the smallest worthwhile gain and how games are paired before it freezes, and reports the unseen map separately. |

Not adopted: the alternative under P1 (each map must pass alone) and the smaller B0 under P2.

## The drafts as proposed

Three changes suggested by a review of the research design, drafted for Owen to approve, change or
drop. Nothing here is applied: the registrations, the harnesses and TODO are as they were. Both
registrations are still drafts, so an approved change is an ordinary edit before the freeze, not
an amendment. Each proposal gives the reason, the exact text to add, the code it needs, and what
it does not do. Statements marked "our reading" are judgment, not sourced.

## P1. A1: show the per-map split beside every pooled level

**Why.** L* pools both maps. A level passes at 32 wins of 50, and 25 of 25 on Simple64 with 7 of
25 on AcropolisLE is 32 of 50. The pooled Wilson interval for that level is 0.50 to 0.76; the
per-map intervals are 0.87 to 1.00 and 0.14 to 0.48 (`bots.helpers.wilson_interval`). The headline
would say "passes" while the bot loses most games on the ladder map, which is the map the
registration added to catch exactly this. Per-map win rate is already registered as secondary,
but the harness prints only L* and the K1 status, so today the split is visible only to someone
who opens the CSV.

**Recommended (reporting only, primary metric unchanged).** Add to "Primary metric", after the
"Secondary" sentence:

```text
The per-map split is reported beside every pooled level: wins and games per map with a Wilson
interval each. A level whose two per-map intervals do not overlap is flagged "map-dependent",
and L* is then reported with that flag on every level it rests on. The flag is descriptive: it
changes no pass or fail and no kill criterion. A flagged level is where losses are looked at
first before any change to the bot.
```

Code: one pure function in the A1 harness that builds the per-level, per-map table from the rows,
printed after L* at the end of `--full`; unit tests on synthetic rows, including the 25 and 7
case. About 30 lines. No change to seeds, counts, L* or the early stop.

**Alternative, not recommended.** Require each map to pass on its own (18 of 25 per map, the
first count whose Wilson lower bound is above 0.5). This changes the primary metric and halves
the games behind each pass decision, so the power figures in the registration would all need
redoing. Our reading: the flag gets the same warning without weakening the test.

## P2. B0: say what each outcome changes before spending the GPU time

**Why.** B0 is 280 training runs plus 14 controls. The registration says how a result will be
read (meaningful difference, practically equivalent, small or uncertain) but not what any reading
changes. It also compares two reference configs on unit combat only; the full-game bot's
production and attack timing are outside it. Without a stated consequence, a clean B0 result
could change nothing, and the registered null plan already says a null is banked as a baseline.

**Recommended.** Add a section after "Hypothesis":

```text
## What the result decides

B0 decides two things for track B and nothing about the full-game bot's macro (production,
attack timing), which SMAX does not contain.

1. Whether our SMAX pipeline is fit to judge a new method. It is if K1 and K2 stay clear and
   the random floor is below both methods on 2s3z. If not, no new method is tried on SMAX until
   the cause is found. Scenarios where a method's mean win rate is below 0.5 are listed beside
   this verdict: Rutherford et al. 2023 state that 50 per cent is in principle always achievable
   against the SMAX heuristic and anything below it is a failure to learn
   ([smac-testbeds](../../docs/research/smac-testbeds.md)). The list is descriptive.
2. Which reference trainer later SMAX experiments start from:
   - Meaningful difference: the better method's reference config is the default baseline; the
     other is kept only as the comparison in this report.
   - Practically equivalent: IPPO is the default, as the simpler of the two (no world-state
     critic, one optimiser). No further IPPO against MAPPO comparison is run on SMAX.
   - Small or uncertain: IPPO is the default for the same reason, and the result is recorded as
     not separating the two at this design. The registered follow-up (both methods on a shared
     config) is run only if a later experiment needs the answer.

The batch is run only after Owen has seen the pilot's wall-clock estimate and accepted it.
```

Code: none. The summary already reports D and its reading (harness review H15).

**Open points for Owen.** "IPPO as the simpler default" is our reading, not a sourced claim; the
opposite default is as easy to write. Point 1 cannot compare our per-scenario win rates with
published ones: the research pages hold no sourced SMAX win rates for IPPO or MAPPO, only the 50
per cent statement used above, so a comparison with the JaxMARL paper's figures would need a
literature round first. And if neither decision matters enough to justify the GPU time, the
honest alternative is a smaller B0: the pilot plus one seed per scenario as a pure pipeline
check, with the comparison dropped. That is a different experiment and would be registered as
one.

## P3. B1: one question, tied to the A2 sweep

**Why.** TODO lists B1 as "first learned policy: choose the interface". That is a build task, not
a question with a kill criterion. The prior-art reading in
[docs/prior-art.md](../../docs/prior-art.md#b1-summary-interface-and-first-learned-policy-2026-12-01)
is that published wins against the built-in AI used macro actions or a hierarchy, which fits
learning one macro decision first. The bot has exactly one such decision that is a single number
today: `ATTACK_SUPPLY = 30` in `bots/protoss_macro.py`.

**Recommended.** Replace the A2 and B1 lines under "Candidate frames" in TODO with:

```text
- [ ] **A2: attack-threshold sweep.** On development seeds only, at the lowest level A1 fails:
  which fixed army-supply threshold wins most? Fixed grid of thresholds named in advance,
  multiple-comparison correction across them. Output: one tuned threshold, frozen. Exit: no
  threshold beats 30 beyond noise (a result: the default stands).
- [ ] **B1: does learning when to attack beat the best fixed threshold?** Candidate: the macro
  bot with the attack decision learned; everything else (production, unit control) byte-identical
  to the baseline. Baseline: the same bot with the A2 threshold. Both frozen before evaluation.
  Evaluation: fresh seeds, the A2 level, the two A1 maps plus one map neither A2 nor training
  touched. Primary: paired difference in win rate with an interval. Kill: the interval rules out
  a gain worth the added complexity (margin set at registration). Needs A1 (the level) and A2
  (the baseline) first, and a prior-art sweep on learned attack timing.
```

Code: none now. Registrations for A2 and B1 are written when A1 has produced the level.

**What this does not settle.** The interface (raw API against a gym wrapper), the learning method,
the reward, the training budget, the held-out map's name and the margin are all left for the B1
registration. The proposal only fixes the shape: one learned decision, a tuned scripted baseline,
held-out evaluation. If A1 gives L* = 7 there is no failing level to tune on, and A2 and B1 would
need a stronger opponent than the built-in AI before either can be registered.

## How to decide

Each proposal stands alone. P1 is a small reporting change and can go in before the A1 freeze. P2
changes what B0 commits to and is best settled before the pilot. P3 changes only the TODO
wording and commits to nothing until A1 has run.
