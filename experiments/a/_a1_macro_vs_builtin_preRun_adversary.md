# Adversary report: A1 macro_vs_builtin (PRE-RUN, design and harness review)

## Role

Falsify only. No game has been played; StarCraft II is not installed. This pass reviews the draft
pre-registration and harness before freezing. Checks needing results are N/A pre-run.

## Sources verified first-hand (2026-12-01)

- CLAUDE.md (gates 1 to 11); experiments/TEMPLATE_adversary.md
- experiments/a/a1_macro_vs_builtin.md (draft pre-registration, all 136 lines)
- experiments/a/a1_macro_vs_builtin.py (harness, all lines); tests/test_a1_harness.py
- bots/protoss_macro.py (lines 9-70), bots/helpers.py `wilson_interval` (lines 29-39)
- .venv/Lib/site-packages/sc2: main.py (lines 111-237, 342-380, 480-546), maps.py, paths.py
  (`latest_executeble`), controller.py (seed and ai_build passing), units.py (`random`), player.py
- Ran: `uv run pytest -q tests/test_a1_harness.py -p no:cacheprovider` (8 passed);
  `--quick` (ok, 0 failed); `--full` (REFUSED, rc=2, nothing played).
- docs/prior-art.md lines 38-50; docs/research/sc2-full-game-builtin.md lines 72-150, 194-197;
  cached sources via `pipeline/research/run.py show arxiv:1708.04782` and `arxiv:2209.11553`.

## Overall verdict

PASS_WITH_FIXES (do not freeze until fixes 1 to 7 are applied; 8 to 11 are lower priority).

## Checks

- A1 Reproduction: N/A pre-run. Run time: recompute from tracked `a1_macro_vs_builtin_results.csv`
  (move a copy into `_evidence/`, since the repo path is untracked-by-default?) and compare
  digest. Pre-run I recomputed the Wilson numbers: half-width at 25/50 is 0.134 (the dossier says
  "about 0.14", acceptable). L* needs at least 32/50 wins (32/50 lower 0.5014; 31/50 lower 0.4815).
  Early stop needs at most 4/50 wins (4/50 upper 0.188; 5/50 upper 0.214). Registered text does not
  state either threshold; add them.
- A2 Opponent and map pool: N/A pre-run. Findings now: (a) `run_game` is called with
  `maps.get(name)`, which returns the first same-stem file in directory iteration order, while the
  hash is checked on a separately found file from `find_map_file`. Two packs with the same stem could
  hash one file and play the other. (b) Level names: the prior-art page uses TStarBot names
  (level 4 "Hard"), python-sc2 calls level 4 MediumHard and 5 Hard; the naming note covers only 6
  and 7. Run time: per-cell counts (7 levels x 2 maps x 25) from the csv.
- A3 Stopping rule and game count: logic checked, see findings F-early below. Run time: total rows
  equal 5 + 50 x levels played; commit history shows freeze before csv.
- A4 Seed separation: eval 1000-1349, C1 1350-1354, dev 0-999 are disjoint constants (test passes).
  But nothing in code or the registration records any dev-seed game, so "held-out" is vacuous but
  harmless; the real issue is reproducibility (F-seed). Run time: check no seed reuse in the csv.
- A5 Crash, draw, timeout accounting: partly broken, see F-crash.
- A6 Baseline and exploit audit: N/A pre-run. C3 samples wins "from the highest level with any
  wins", which is exactly the level most likely to have only 1 to 3 wins, so "10 wins drawn" may be
  fewer than 10; the K3 ">half" test is then on a tiny n. Run time: replays exist only for games that
  finished (no replay on crash).
- A7 Multiple testing: 1 bot x 7 x 2 stated honestly. L* is an intersection of up to L one-sided
  95 per cent tests (each at lower bound > 0.5), so the H1 claim (levels 1 to 4 all pass) is not
  inflated; H0 is not "tested". Acceptable. But the tuning history of `ATTACK_SUPPLY` and
  `MAX_GATEWAYS` is not recorded (gate 7: count your tries); say how they were chosen.
- A8 Citations: 3 re-read against cached primary text, 0 confabulation catches.
  1. Vinyals 2017: "Maximum game length was set to 30 minutes, after which a tie was declared"
     matches the cached text (arxiv:1708.04782, paragraph [23]). OK.
  2. Liu 2022 Table 2: Simple64, P vs T, 0.93 at level 7 matches (arxiv:2209.11553 [45]). OK.
  3. Liu 2022 94 to 97 per cent at levels 8 to 10: matches "0.96, 0.97, 0.94" ([79]) but those come
     from agents trained against the cheating levels, whereas prior-art.md line 43 reads as if one
     agent trained on level 7 reached them. Wording nuance, not a confabulation.
  Caveat for comparability: Liu used an 18000-step (about 15 min) limit ([29]); the registration
  uses 30 min and says Simple64 was chosen "for comparability". State the difference. Pang 2018 was
  not re-fetched (not in the pages I opened), so that citation stays unverified by me.

## Findings that can break the registered mapping or the gates

- F-return: `run_game` against a Computer returns a single `Result` (main.py 480-546, asserted
  `isinstance(result, Result)`), so `map_result` is correct. The harness never sees a list.
- F-crash (breaks gate 4 accounting): an exception in `on_start` is caught inside python-sc2
  (main.py 143-147), which logs, resigns and returns `Result.Defeat`. The harness records that as a
  loss, not a crash, so K1 under-counts bot bugs. An exception in `on_step` re-raises through
  `asyncio.run` (main.py 159-166) and is recorded as a crash (correct). Opponent resign or
  disconnect is also not distinguishable. Also, the broad `except Exception` swallows harness bugs
  (a KeyError in `play_one` itself) as "crash", which could silently convert a broken harness into
  losses; K1 would fire, but the cause is hidden. Log the traceback to a tracked file.
- F-seed: `random_seed` is passed to `create_game` (controller.py 34-35) and goes to the SC2
  engine, but (a) nothing here demonstrates it fixes the built-in AI's `RandomBuild` choice or the
  start position; (b) the bot uses Python `random` via `Units.random` and `random_or`
  (protoss_macro.py lines 42, 69; units.py 138-143) and the harness never seeds Python `random`, so
  a seed does not reproduce a game. Seeds are recorded as if they reproduce. Registered claim "the
  harness records them per game" is fine; any reproducibility claim is unsupported.
- F-C1 (control weakness): a do-nothing bot loses by being destroyed, which is what a recorder that
  always writes "loss" would also produce. K2 only detects false wins, so C1 cannot detect a
  loss-biased recorder. A tie path exists (30 min limit, `Result.Tie`) but is not a win, so C1 cannot
  win by tie; it can lose "for the wrong reason" (e.g. SC2 client crash mapped to Defeat in on_start
  path). Add a positive control (macro bot vs VeryEasy must win at least 45 of 50, or a scripted
  rush known to win) and require C1 results to be Defeat, not Tie or crash.
- F-freeze (gate 10 not fully fail-closed): `title_is_frozen` accepts any first line containing
  "FROZEN" unless it contains the exact string "NOT FROZEN". I confirmed `# A1 (NOT YET FROZEN)`,
  `# A1 UNFROZEN` and `# A1 (DRAFT, to be FROZEN)` all return True. Also TBD-AT-FREEZE strings
  elsewhere in the file (game version, bot commit, "Frozen on") are not checked at all, so a title
  edit alone plus map hashes passes. The hash parser accepts any 64-hex string in the bullet, not one
  labelled as the file hash. The clean-tree check uses `--untracked-files=no`, so an untracked new
  module or csv-altering file is invisible; HEAD is recorded but never compared with the
  pre-registered "Commit at freeze" or checked to contain the frozen file as committed before any
  game (no check the csv or replays pre-date it). The bot's file is not hash-pinned.
- F-early (safe, but mis-described): early stop fires only after a full level with at most 4/50
  wins. Such a level has lower bound well below 0.5, so L* is already capped below it. Skipping higher
  levels cannot change L*. So the "assumes win rate does not rise with difficulty" caveat is
  irrelevant to L* and only matters to the descriptive per-level curve. The harness `full()` and
  `apply_early_stop` agree. However the opposite waste is not capped: a level that fails L* (say 20/50)
  but is above 0.2 still triggers 4 more levels of 50 games each. That is only cost, not bias.
- F-power: 50 games per level resolves L* only to the 32/50 threshold. A bot with a true 0.62 win
  rate fails level 4 about half the time, so H1 can fail from sampling noise alone; the dossier
  should state the minimal true win rate at which H1 is accepted with 80 per cent power (about 0.75
  at n=50, from the interval width 0.134 plus the 0.5 bar). Pooling maps hides map heterogeneity:
  25 per map is too few to say anything per map (n=25 interval at 13/25 is 0.33 to 0.70), correctly
  labelled descriptive.
- F-version: `sc2_base_build` takes the highest `Base*` folder, matching `latest_executeble`
  (paths.py 117), but `run_game` is called without `sc2_version`, so a later client update would
  change the build mid-batch; the recorded build is read once before the batch, not per game. Record
  the build from `ping` in each game, or pin `sc2_version`.
- F-quick: `--quick` checks only synthetic inputs; `map_result` is tested against the real Result
  enum in pytest, which is good. It does not test `play_one`, the csv writer, or `full()` ordering.

## Required fixes

1. Replace `title_is_frozen` with an exact token (for example the first line must match
   `^# A1: .* \(FROZEN \d{4}-\d{2}-\d{2}\)$`), add tests for NOT YET FROZEN, UNFROZEN and "to be
   FROZEN", and make `preflight` also refuse if any `TBD-AT-FREEZE` remains in the file.
2. Make the hash gate bind to a labelled field and play the hashed file: pass the exact `Map` path
   that was hashed to `run_game` (not `maps.get(name)`), and refuse if more than one same-stem file
   exists.
3. Seed Python `random` (and `numpy` if used) with the game seed in `play_one`, and register a
   determinism check before the batch: run one seed twice on Simple64 vs VeryEasy and compare
   result, game length and enemy build; if not reproducible, rewrite the registration so seeds are
   labels, not reproduction guarantees.
4. Fix crash accounting: detect the `on_start` Defeat path (set a flag in the bot's `on_start`
   try/finally or check `info` is populated) and record it as crash; write tracebacks to a tracked
   `_evidence/` log; narrow the `except` to exceptions from `run_game`.
5. Strengthen C1: require C1 outcomes to be Defeat (no Tie, no crash) and add a positive control
   that must win, or state that C1 cannot detect a loss-biased recorder and that level 1 must be at
   least 45 of 50 for the batch to be interpretable.
6. Compare `git rev-parse HEAD` to the committed "Commit at freeze", include untracked files in the
   clean-tree check (or hash `bots/` and `experiments/a/` and pin the hash in the registration),
   and record the SC2 base build per game from `ping`.
7. State in the registration: the win thresholds (32/50 for L*, at most 4/50 for early stop), the
   resulting power statement for H1, the 15 min versus 30 min limit difference from Liu 2022, and
   that early stop cannot change L*.
8. Fix C3: sample wins from every level with wins, or state the minimum audited n and report fewer
   if fewer exist.
9. Record the tuning history of `ATTACK_SUPPLY` and `MAX_GATEWAYS` (gate 7).
10. Extend the naming note to cover levels 4 and 5 (TStarBot "Hard" is python-sc2 MediumHard at 4).
11. Reword prior-art.md line 43 so the 94 to 97 per cent result is attributed to agents trained on
    the cheating levels, and re-fetch Pang 2018 at source before relying on it.

## Confabulation catches

0 (3 citations re-read at primary text; 1 wording nuance noted, no disagreement).

## Grade

MOVED (the freeze gate, crash accounting, seed reproducibility and C1 design all change the
registered protocol; the dossier verdict is not yet freezeable).
