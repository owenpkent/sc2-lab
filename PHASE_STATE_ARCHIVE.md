# PHASE_STATE archive

## Rotated 2026-12-03 (v5 combat development, at a7e9696)

**V5 economy in development (2026-12-03).** Nine seeded CPU-only WSL games across Hard, Harder
and VeryHard on both maps produced seven wins. With the worker-cap fix, three follow-ups stayed
on one base and peaked at 22 Probes. Three expanded and peaked at 44. Both caps held with queued
Probes included, and both VeryHard follow-ups won.
Replay playback confirmed Gateway morphs and warp-ins. Next is the attack and defense change
under the [v5 plan](notes/plans/bot_v5_toward_level7_2026-12-03.md). See the
[development log](notes/plans/bot_v5_devgames.md) for the exploratory results.

## Rotated 2026-12-03 (A1 banked and v5 economy in development, at 4b52bad)

Two frames are drafted, harnessed and through a pre-run adversary pass (both PASS_WITH_FIXES, fixes
applied) and a re-check (both PASS_WITH_FIXES, blocking fixes applied), not yet frozen:
- [a1_macro_vs_builtin](experiments/a/a1_macro_vs_builtin.md): macro bot vs Terran built-in levels 1
  to 7, two maps, 50 games per level. Runs on the Linux build 4.9.2 (Owen, 2026-12-03); both maps are installed. The bot was revised
  on 2026-12-01 after both adversary passes (it mined no gas and attacked one unit at a time; it
  now builds assimilators and attacks in waves) and again on 2026-12-02 (version 3, review fixes);
  both revisions are recorded in the registration and have had no adversary pass. Current bot:
  version 4 (2026-12-03), which only stops a crash when the Nexus is lost. An exploratory level
  check on development seeds (version 3, one game per level on AcropolisLE) won against levels 1
  to 5, lost to Harder and crashed against VeryHard; version 4 replayed that seed as an ordinary
  loss. All 12 practice games are listed in the registration's amendments.
