# Plan: human Protoss vs Terran timing benchmark (2026-12-04)

Status: proposal, not registered. Step 1 (the population count) is done; no replay has been
played back for it. It is a descriptive benchmark that sets development targets for v5. It is
not a bot evaluation and it banks nothing in LEARNINGS.

## Step 1 result (2026-12-04)

From [count_pvt.py](../../scripts/replay_data/count_pvt.py) on the full index, recorded in the
[population evidence](../sweeps/_evidence/pvt_population_2026-12-04.txt). Population: version
4.9.2.74741, Protoss vs Terran, both MMRs at or above the floor, split `train` or `none`.

| Floor | All maps | "Acropolis LE" (exact English name) |
|---|---:|---:|
| 4500 | 9,933 | 741 |
| 5000 | 4,038 | 330 |

At the 4500 floor Protoss won 5,248 and lost 4,648. The index stores map names in many
languages and the repo holds no verified mapping, so the Acropolis counts cover the exact
English name only and undercount the map. A sample of 200 fits at either floor.

## Amendment 2026-12-04: two strata of 100

The Design below drew 200 replays from all maps. That would hold only about 15 Acropolis LE games
(741 of 9,933 in the population), too few to compare with our AcropolisLE games. The sample is now
two strata of 100 replays each, never pooled without weights: stratum A is the map name exactly
"Acropolis LE", stratum B is every other map name (including the unmapped localized names). The
population filter is unchanged. Seed 20261204. Result: stratum A Protoss 50 wins, 49 losses, 1
undecided; stratum B 51 wins, 49 losses.

## Question

How do v5's economy and early-army timings compare with high-MMR human Protoss players in
Protoss vs Terran on build 4.9.2?

The answer decides where v5 development goes next. If v5's economy sits inside the human range,
the VeryHard losses are a combat problem. If it sits behind, the gap says by how much.

## What already exists

- **Index.** `~/replays/4.9.2/index.csv` in WSL, built by
  [index_replays.py](../../scripts/replay_data/index_replays.py) without the game engine. It
  records version, map, duration, Unplugged split, and each player's race, MMR, APM and result.
- **Counts.** The [index evidence](../sweeps/_evidence/replay_index_4.9.2_full_2026-12-02.txt)
  records 222,181 Protoss vs Terran games and 54,859 games on "Acropolis LE". It records no
  Protoss vs Terran count by MMR, so step 1 below counts it.
- **Extractor.** [extract.py](../../scripts/replay_view/extract.py) plays a replay back from one
  player's view and writes supply, workers, army, minerals, gas and visible units per sample.
  [render.py](../../scripts/replay_view/render.py) computes workers at 3, 5 and 8 minutes, peak
  supply and first enemy contact. Both need the SC2 binary.
- **Cost.** One 4.9.2 replay stepped at about 75 times real time on one core, without
  extraction ([replay data sweep](../sweeps/replay_data_2026-12-01.md)). Cost with extraction
  is not measured.

## Design

- **Population.** Version 4.9.2.74741, one Protoss and one Terran player, both MMR at least
  4500, Unplugged split `train` or `none`. The `test` split stays untouched, so it remains
  held out for a later imitation track (gate 6).
- **Strata.** Acropolis LE alone, for direct comparison with our AcropolisLE games, and all
  maps together. Simple64 is not in the index. Localized map names need mapping first.
- **Sample.** (Superseded by the amendment above: 2 x 100.) 200 replays, drawn once with a recorded seed from the filtered list, before any
  playback. The replay ids are tracked. No replay is swapped out after playback; a replay that
  fails to play is counted and reported.
- **Metrics, from the Protoss player's view.**
  - Probes at 3, 5 and 8 minutes, and peak Probes.
  - Natural Nexus start and ready times.
  - Second Assimilator start time.
  - Army supply at 4, 5 and 6 minutes.
  - First enemy contact time, and army supply at contact.
- **Report.** Median and interquartile range per metric, wins and losses shown separately,
  beside v5's values from the [development log](bot_v5_devgames.md).

## Steps

1. Count the population from the index, by MMR floor and map. No playback.
2. Done 2026-12-04. Move the Nexus and Assimilator timing code into tracked scripts with tests. The
   development log's versions of these stats are not clearly in tracked code. See
   [timings.py](../../scripts/replay_view/timings.py) and
   [test_replay_timings.py](../../tests/test_replay_timings.py). Natural "complete" is the first sample
   whose health fraction is at least 0.99, since unit rows carry no build progress; extract.py is unchanged.
3. Done 2026-12-04. Draw and commit the sample list, seed 20261204, per the amendment above. See
   [draw_pvt_sample.py](../../scripts/replay_data/draw_pvt_sample.py), the
   [sample](../sweeps/_evidence/pvt_sample_2026-12-04.csv) and its
   [command record](../sweeps/_evidence/pvt_sample_2026-12-04.txt). The draw is final.
4. Done 2026-12-04. Pilot five replays (first three of stratum A, first two of B), one at a time on
   the CPU, to measure cost and check the player view. 5 of 5 played, about 28 s and 23 MB each. Estimate
   for all 200: about 65 to 95 minutes and 3 to 5 GB. See the
   [pilot record](../sweeps/_evidence/pvt_pilot_2026-12-04.txt).
5. Done 2026-12-04, after Owen's go-ahead. Batch playback of the 195 replays not in the pilot, one at a
   time, CPU only, by [run_pvt_batch.py](../../scripts/replay_data/run_pvt_batch.py) (resumable, fails
   closed: a checkpoint with another header or another sample is refused, a cached export is reused only if complete, for the sample's Protoss player, not stats-only and sampled every 11 loops, and a checkpoint row is skipped only if ok, observed as Protoss and its cached export passes that same test, after its values are recomputed from that export and rewritten if they differ; a refresh that fails never overwrites measured values, the row becomes `unverified` and stays out of the report tables, with its stratum, map, result and MMRs always taken from the current sample; `--retry-failed` extracts the source replay when the cached export cannot build a row; test in [test_run_pvt_batch.py](../../tests/test_run_pvt_batch.py)). 200 of 200 played, 0
   failed, 0 substituted. Extraction took about 66 minutes of wall time (mean 20 s per replay) and the
   exports total 3.0 GB in WSL (untracked), inside the pilot's estimate. One row per replay:
   [timings CSV](../sweeps/_evidence/pvt_timings_2026-12-04.csv).
6. Done 2026-12-04. Summary table, per stratum and for Protoss wins and losses separately, beside v5's
   values: [benchmark summary](../sweeps/_evidence/pvt_benchmark_summary_2026-12-04.md), made by
   [summarize_pvt_batch.py](../../scripts/replay_data/summarize_pvt_batch.py).

## Limits

- Humans faced human Terrans, not the built-in AI, so the numbers are targets, not proof that
  matching them wins at VeryHard.
- Timings describe what strong players did, not why.
- A 4500 MMR floor is a choice. Step 1 reports the count at 4500 and 5000 before the draw.
- Replays and per-replay extracts stay in WSL and are not tracked or redistributed.
