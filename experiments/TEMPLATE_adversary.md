# Adversary report: <ID>

## Role

Falsify only. Try to break the claim in the dossier; do not rescue it.

## Sources verified first-hand

List every file, results file, and URL actually opened, with the date. Anything not listed was not verified.

## Overall verdict

PASS / PASS_WITH_FIXES / FAIL

## Checks

- A1 Reproduction: win rate and interval recomputed from the tracked per-game results file match the dossier; the file digest matches. Result:
- A2 Opponent and map pool: the games played match the pre-registered pools exactly; no opponent or map dropped or added; per-cell counts match. Result:
- A3 Stopping rule and game count: total games equal the registered N; no interim peeking visible in commit history or logs. Result:
- A4 Seed separation and held-out integrity: evaluation seeds disjoint from training or development; held-out set untouched until the final run (check commit history). Result:
- A5 Crash, draw and timeout accounting: counted per the registration, not dropped; crash rate reported. Result:
- A6 Baseline and exploit audit: the baseline is the strongest registered one; a sample of win replays shows no single exploit; win-condition mix reported. Result:
- A7 Multiple testing: configurations counted honestly; correction applied. Result:
- A8 Citation spot-check: at least 3 cited claims re-fetched at source; confabulation catches counted. Result:

## Required fixes

1. <fix, or "none">

## Grade

MOVED / UNMOVED (did this report change the dossier verdict or numbers?)
