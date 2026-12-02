# Sweep: human 1v1 replay data for imitation learning, 2026-12-01

**Question.** How big is the legally usable human StarCraft II 1v1 replay data, and what does one desktop
(RTX 5090, WSL 2 Ubuntu, StarCraft II not yet installed) need to use it?

**Method.** Primary text only: raw GitHub files, Zenodo record JSON, arXiv and Nature pages, fetched with
`curl`. Sizes are `Content-Length` from `curl -sIL` (HEAD only). Nothing was downloaded: no replay pack,
build, dataset or PDF. The research pipeline `add` command was refused by the permission system, so the
papers below were read as arXiv HTML text (not cached through the pipeline, so they are not entailment
checked). Sizes in GB are decimal (bytes / 1e9). Fetched 2026-12-01 (server date on responses was
2026-12-02 UTC).

Tags: `[VERIFIED-AT-SOURCE]` read in the primary text this session. `[SINGLE-SOURCE]` one primary text,
not cross-checked. `[SECONDARY]` read via a secondary description. `[NOT FOUND]` could not be located.

## A. Blizzard replay packs (s2client-proto README "Replay Packs")

All Blizzard downloads sit behind the AI and Machine Learning License. The README says the files are
password protected with `iagreetotheeula` and that typing it means agreeing to the license. The license
text grants "a limited, revocable, non-sublicensable license ... for purposes of AI testing, machine
learning, and related research only" and incorporates the Blizzard EULA.

| Item | Source link | Licence or terms | Replays | Versions | Skill and races | Download size | Needs | Tag |
|---|---|---|---|---|---|---|---|---|
| 3.16.1 Pack 1 (`3.16.1-Pack_1-fix.zip`) | [README](https://github.com/Blizzard/s2client-proto#replay-packs), [zip](https://blzdistsc2-a.akamaihd.net/ReplayPacks/3.16.1-Pack_1-fix.zip) | AI and ML License, password `iagreetotheeula` | Per pack [NOT FOUND]. MSC paper says "64396 replays in SC2LE" (the SC2LE set, not tied to a pack by name) | 3.16.1 | Unfiltered ranked ladder, mean MMR 3789, under 1% Masters, all races (SC2LE paper, which describes the set it trained on) | 2,606,688,129 B (2.61 GB) | Linux 3.16.1 build (2.82 GB) plus the pack's `Battle.net` cache | [VERIFIED-AT-SOURCE] (size, terms), [NOT FOUND] (count) |
| 3.16.1 Pack 2 (`3.16.1-Pack_2.zip`) | [zip](https://blzdistsc2-a.akamaihd.net/ReplayPacks/3.16.1-Pack_2.zip) | same | [NOT FOUND] | 3.16.1 | as above | 47,436,219,964 B (47.44 GB) | same | [VERIFIED-AT-SOURCE] (size), [NOT FOUND] (count) |
| MSC count of SC2LE replays | [arXiv 1710.03131](https://arxiv.org/abs/1710.03131) (read as ar5iv HTML) | n/a | 64,396 "in SC2LE"; 36,619 kept after filters (APM and MMR above 1000, minimum length) | 3.16.1 era (inferred, not stated) | per-matchup counts TvT 4897, TvP 7894, TvZ 9996, PvP 4334, PvZ 6509, ZvZ 2989 | n/a | n/a | [SINGLE-SOURCE] |

Notes. The README states no replay counts, versions list or sizes for the packs. Only two packs are
listed, both 3.16.1 (2017 era). A pack count of 64,396 is a single second-hand statement; the link from
that number to Pack 1 plus Pack 2 is my inference and is unverified.

## B. Blizzard replay API (`samples/replay-api/download_replays.py`)

| Item | Source link | Licence or terms | Replays | Versions | Skill and races | Download size | Needs | Tag |
|---|---|---|---|---|---|---|---|---|
| Replay API sample (OAuth, `s2-client-replays` namespace, search by `client_version`, pages of 100 packs) | [README](https://github.com/Blizzard/s2client-proto/blob/master/samples/replay-api/README.md), [script](https://github.com/Blizzard/s2client-proto/blob/master/samples/replay-api/download_replays.py) | AI and ML License, password `iagreetotheeula` | No per-version count in the README or script. The script prints "Found N replay packs" at run time only. AlphaStar Unplugged paper: about 20 million games "publicly available through the replay packs" | `buildinfo/versions.json` lists 46 labels up to 4.10.1 (75800) | All ladder games, no filter in the API | Per version: [NOT FOUND]. AlphaStar Unplugged README: about 1 TB for all supported versions | Blizzard developer account (client ID and secret), `requests`, optional `mpyq`; client version string must match the build used for playback | [VERIFIED-AT-SOURCE] (needs, versions.json), [SINGLE-SOURCE] (20M) |

Is it working? Open issues in Blizzard/s2client-proto (read as issue JSON):

- #100 (2018-05-07, open): no replay packs found for 4.3.0 ("gets all replays up to 4.2.4 but not newer").
- #160 (2019-08-17, open): 403 on the search for 4.9.1, 4.1.3 and 4.10.1. One commenter on 2019-09-10 reports it worked for 4.9.1 that day.
- #174 (2020-04-06, open): "Majority of replay packs for version 4.10.0 are empty zip files."
- #208 (2024-06-27, open): cannot get the 4.10 client by opening a replay on Windows ("unable to open map" on retail 5.0.14.93333). A 2025-05-10 comment reports the same.
- No source states that the API is working in 2026. I did not authenticate to test it (no key). Status: `[NOT FOUND]` for a current success report; treat as unproven.

Tag for the above issue list: [VERIFIED-AT-SOURCE]. Note `get_replays.sh` calls the same script with `--filter_version=delete`, so the sample was in use through 2022 (copyright header 2022).

## C. AlphaStar Unplugged tooling (google-deepmind/alphastar)

| Item | Source link | Licence or terms | Replays | Versions | Skill and races | Download size | Needs | Tag |
|---|---|---|---|---|---|---|---|---|
| `train` set | [README](https://github.com/google-deepmind/alphastar/blob/main/alphastar/unplugged/data/README.md), [get_replays.sh](https://github.com/google-deepmind/alphastar/blob/main/alphastar/unplugged/data/get_replays.sh) | Apache-2.0 code (header in script); replays are Blizzard-licensed | Count not stated in the repo. Paper: about 5 million games in 4.8.2 to 4.9.2, about 1.4 million after MMR above 3500 (the paper's training set); 2.8 million episodes | 4.8.2, 4.8.3, 4.8.4, 4.8.6, 4.9.0, 4.9.1, 4.9.2 | MMR above 3500 (top 22% of players per the paper); all races | 4.9.2 train pack: about 15 GB. All supported versions: about 1 TB (README) | Blizzard developer client ID and secret, a Google sign-in to fetch the three CSV lists by hand (script cannot curl them), the matching Linux build per version | [VERIFIED-AT-SOURCE] (README, script), [SINGLE-SOURCE] (paper counts) |
| `test` set | same | same | not stated | same | same | 4.9.2 test: about 200 MB | same | [VERIFIED-AT-SOURCE] |
| `debug` set | same | same | "an extremely minimal number of replay packs", not stated | 4.9.2 only | not stated | not stated | same | [VERIFIED-AT-SOURCE] |
| Converted `.tfrecord` | same | n/a | n/a | n/a | n/a | "hundreds of TB" for the full dataset; tfrecords about 100s of times larger than the replays; a full conversion "would likely take many months" on one machine | the PySC2 converter, one SC2 build per Python environment, matching the replay version | [VERIFIED-AT-SOURCE] |

Paper checked: [arXiv 2308.03526](https://arxiv.org/abs/2308.03526), "AlphaStar Unplugged: Large-Scale
Offline Reinforcement Learning" (title confirmed from the abs page; counts read in the arXiv HTML text).
No prebuilt dataset is published ("We are not able to publish pre-built datasets"). The CSVs live at
`storage.cloud.google.com/dm-starcraft-offline-datasets/offline-{train,test,debug}.csv` and need a Google
account sign-in. I did not fetch them, so exact counts per set are `[NOT FOUND]`.

## D. Linux headless builds (s2client-proto README "Linux Packages")

HEAD requests, all HTTP 200. Same license and password as above. A replay needs the build of its own
game version: the AlphaStar Unplugged README says the build used by PySC2 "requires that the version of
the Starcraft II binary ... matches the version of the replays", one Python environment per version.

| Build | Download size (B) | GB | Plays back these replay sets | Tag |
|---|---|---|---|---|
| 3.16.1 | 2,816,228,767 | 2.82 | 3.16.1 Pack 1 and Pack 2 | [VERIFIED-AT-SOURCE] |
| 3.17 | 3,093,771,654 | 3.09 | no replay pack listed for 3.17 | [VERIFIED-AT-SOURCE] |
| 4.0.2 | 3,457,493,499 | 3.46 | API only, if packs exist | [VERIFIED-AT-SOURCE] |
| 4.1.2 | 4,197,709,770 | 4.20 | API only | [VERIFIED-AT-SOURCE] |
| 4.6.0 | 3,262,392,489 | 3.26 | API only | [VERIFIED-AT-SOURCE] |
| 4.6.1 | 3,246,529,498 | 3.25 | API only | [VERIFIED-AT-SOURCE] |
| 4.6.2 | 3,250,911,749 | 3.25 | API only | [VERIFIED-AT-SOURCE] |
| 4.7 (AStar) | 3,332,706,924 | 3.33 | API only | [VERIFIED-AT-SOURCE] |
| 4.7.1 | 3,302,700,054 | 3.30 | API only | [VERIFIED-AT-SOURCE] |
| 4.8.2 | 3,517,868,492 | 3.52 | AlphaStar Unplugged set | [VERIFIED-AT-SOURCE] |
| 4.8.3 | 3,588,262,052 | 3.59 | AlphaStar Unplugged set | [VERIFIED-AT-SOURCE] |
| 4.8.4 | 3,521,518,692 | 3.52 | AlphaStar Unplugged set | [VERIFIED-AT-SOURCE] |
| 4.8.6 | 3,526,378,457 | 3.53 | AlphaStar Unplugged set | [VERIFIED-AT-SOURCE] |
| 4.9.0 | 3,571,232,294 | 3.57 | AlphaStar Unplugged set | [VERIFIED-AT-SOURCE] |
| 4.9.1 | 3,596,299,361 | 3.60 | AlphaStar Unplugged set | [VERIFIED-AT-SOURCE] |
| 4.9.2 | 3,616,928,027 | 3.62 | AlphaStar Unplugged set, the `debug` set | [VERIFIED-AT-SOURCE] |
| 4.9.3 | 3,620,491,141 | 3.62 | DI-star trained 4.8.2 to 4.9.3 (DI-star README) | [VERIFIED-AT-SOURCE] |
| 4.10 | 4,115,224,017 | 4.12 | 4.10 replays (DI-star fixes evaluation here) | [VERIFIED-AT-SOURCE] |

The README ends the list at 4.10. `versions.json` lists 4.10.1 as the newest label, so no Linux build
later than 4.10 is offered. Consequences:

- Cannot play: any replay from patch 5.x (post-2022 ladder games), and any 4.x replay whose exact build
  is not in the list (for example 4.8.5, 4.10.1 and 4.3.0 have no Linux package in the README).
- The seven AlphaStar Unplugged builds total 24.94 GB of download (sum of the seven rows 4.8.2 to 4.9.2).
- The packs include a prepopulated `Battle.net` cache for map dependencies (docs/linux.md), because the
  Linux build runs offline. The Windows and Mac retail clients fetch missing map dependencies and, per
  DI-star docs, can download an old build when a replay of that version is opened. That route is contradicted
  in 2024 and 2025 by s2client-proto issue #208. Treat it as unreliable.

## E. Other public collections

| Item | Source link | Licence or terms | Replays | Versions | Skill and races | Download size | Needs | Tag |
|---|---|---|---|---|---|---|---|---|
| SC2ReSet v2.0.0 (raw esports replay packs, 74 files, one per event) | [Zenodo 14963356](https://doi.org/10.5281/zenodo.14963356) | Zenodo `other-nc`; record text: Blizzard EULA applies, "in special cases" the AI and ML License | v2.0.0 count [NOT FOUND] (the 2023 Scientific Data paper for the earlier collection: 55 tournaments, 18309 matches processed) | "three major game versions" in the 2023 paper, not named | Professional tournaments, all races | 4,539,835,228 B (4.54 GB) summed over the 74 files | the matching build per replay; the 4.x Linux builds only cover some of them | [VERIFIED-AT-SOURCE] (size, terms), [SINGLE-SOURCE] (2023 counts, from Nature page) |
| SC2EGSet v2.1.0 (pre-processed JSON, not replays) | [Zenodo 17829625](https://doi.org/10.5281/zenodo.17829625) | CC BY 4.0 | 2023 paper: 17895 files from 55 tournaments; v2.1.0 count [NOT FOUND] | three major versions (2023 paper) | Professional tournaments | `sc2egset_merged.zip` 9,465,312,959 B (9.47 GB); all 76 files 22,064,673,387 B (22.06 GB) | none for reading JSON; loader `SC2_Datasets` (GPL-3.0) | [VERIFIED-AT-SOURCE] (size, licence), [SINGLE-SOURCE] (count) |
| MSC (global features only) | [github.com/wuhuikai/MSC](https://github.com/wuhuikai/MSC) | repo licence not checked | 36,619 replays after filters (paper) | SC2LE set | MMR and APM above 1000 filter; all matchups | Google Drive file, size [NOT FOUND]. Spatial features are not distributed | none for the features; the spatial tensors must be regenerated with SC2 | [SINGLE-SOURCE] |
| AI Arena replays | [AI Arena wiki, Replays](https://aiarena.net/wiki/bot-development/replays/), [Data API](https://aiarena.net/wiki/data-api/) | site terms not read | bot versus bot, count [NOT FOUND] | custom maps, current build [NOT FOUND] | scripted bots, not human | n/a | login and API token; `/api/` returned "Authentication credentials were not provided." to an anonymous request | [VERIFIED-AT-SOURCE] (needs), not human data |
| DI-star 9000 ZvZ replays | [DI-star small-scale guide](https://github.com/opendilab/DI-star/blob/main/docs/guidance_to_small_scale_training.md) | DI-star Apache-2.0; replays are Blizzard data | 9000 Zerg versus Zerg | not stated (guide mentions 4.8.3 and 4.8.4 env vars as examples) | not stated | 276 MB | a Google Drive link (not fetched); the matching Linux builds | [SINGLE-SOURCE] |
| DI-star `sl_model` | [DI-star README](https://github.com/opendilab/DI-star/blob/main/README.md) | Apache-2.0 | n/a | trained on 4.8.2 to 4.9.3, evaluated on 4.10.0 | "equal to diamond players" (README) | not stated | n/a | [VERIFIED-AT-SOURCE] |

## What this means

- Practical first choice for one desktop: the AlphaStar Unplugged `test` replays for 4.9.2 (about 200 MB)
  and the `train` set for 4.9.2 (about 15 GB), with the 4.9.2 Linux build (3.62 GB). That is one build, one
  patch, MMR above 3500 play, and well under 30 GB of total download. Needs a Blizzard developer key and
  a Google sign-in for the CSV lists.
- ~~The cheapest smoke test is the 4.9.2 `debug` set.~~ Corrected 2026-12-02 (review of pull request 5):
  all 8 `debug` replays are also in the 2,254-replay `test` list, so using them for development would
  spend held-out games. Smoke tests use replays from the `train` list instead (the one 4.9.2 replay
  played back so far, `02cd6d4f...`, is a `train` replay).
- The 3.16.1 Pack 1 (2.61 GB) plus 3.16.1 build (2.82 GB) is a no-account second option. Pack 2 is
  47.44 GB and its replay count is not stated anywhere I could read. The 3.16.1 patch is from 2017 and
  the games are unfiltered ladder, mean MMR 3789 per the SC2LE paper.
- Full AlphaStar Unplugged scale is not feasible here: all versions are about 1 TB of replays,
  seven builds are 24.94 GB, and the converted tfrecords are "hundreds of TB" with months of conversion on
  one machine per the repo README. Treat the 1.4 million game figure as out of reach and plan on one
  version.
- ~~Total disk for the first choice, download only, is about 19 GB.~~ Corrected 2026-12-02 (review of
  pull request 5): Blizzard's `download_replays.py` downloads every pack of the version and only then
  extracts the replays a CSV names, so even the 8-replay `debug` set fetches all of 4.9.2. A fresh
  download is the 34.24 GB of packs (measured) plus the 3.62 GB build, about 37.9 GB, before
  extraction; the packs unpack to 67.5 GB (measured, all replays). The size of the selected replays
  alone is a separate, smaller number.
- Not usable: replays of patch 5.x, because the newest Linux build is 4.10; AI Arena data, because it is
  bot versus bot and needs a login; SC2EGSet, because it is derived JSON, not replays, and (with SC2ReSet)
  covers esports games of a few unnamed versions. SC2ReSet is also tagged non-commercial on Zenodo.
- The replay API route is a risk: open issues report empty 4.10.0 packs, 403 responses and missing 4.3.0
  packs, and nothing found confirms it works in 2026. Run `get_replays.sh` only after a small trial, and
  prefer the 3.16.1 packs as the fallback since they are direct URLs.
  Corrected 2026-12-02 (review of pull request 5): `get_replays.sh` echoes the client secret in
  clear text before its confirmation prompt and passes it to `download_replays.py` as
  `--secret=...`, so it lands in terminal transcripts and process listings. Do not use it with
  Owen's key. The trial and the full 4.9.2 download used
  [scripts/replay_data/list_packs.py](../../scripts/replay_data/list_packs.py), which reads the
  secret from `.env` inside the process and never prints it, then
  [fetch_packs.sh](../../scripts/replay_data/fetch_packs.sh), which needs no key.
- Licence: all Blizzard data and builds are limited to AI testing, machine learning and related research.
  Do not redistribute replays or maps (CLAUDE.md already says this).

## Gaps

- Replay count per version, per pack and per `train`, `test`, `debug` set: `[NOT FOUND]`. The count CSVs sit
  behind a Google sign-in and were not fetched.
- Count and race split of 3.16.1 Pack 1 and Pack 2 individually: `[NOT FOUND]`.
- Unzipped size on disk for any pack or build: `[NOT FOUND]`.
- Whether the Blizzard replay API still returns packs in 2026: not tested, no key. Needs an authenticated
  trial by Owen, who owns the Blizzard account decision.
- Whether the Linux 4.9.2 build can still be downloaded and run under WSL 2 (needs a game run, which is
  Owen's call; no game was launched).
- SC2ReSet v2.0.0 and SC2EGSet v2.1.0 replay counts, and the version names of their "three major
  versions": `[NOT FOUND]`.
- MSC Google Drive size and repo licence: not checked.
- License of AI Arena replays and match counts: not read, and not human data anyway.
- Papers were read as arXiv HTML and a Nature page, not cached through the research pipeline (the `add`
  command was blocked), so no entailment check has been run on them.

## Addendum (2026-12-01, after downloading)

- 3.16.1 Pack 1, measured after unpacking: 64,396 replay files, 4,953,622,668 bytes (about 77 kB
  each). The count equals the "64396 replays in SC2LE" of the MSC paper, so that figure is Pack 1.
  The archive was 2,606,688,129 bytes, as the HEAD request said.
- The Linux packages 4.9.2 and 3.16.1 both downloaded at the sizes the HEAD requests gave, and
  unpack to 4.0 GB and about 2.9 GB. Build 4.9.2 runs under WSL 2 (one smoke game played).

## Addendum (2026-12-01): the replay API works

Evidence: [_evidence/replay_api_trial_4.9.2_2026-12-01.txt](_evidence/replay_api_trial_4.9.2_2026-12-01.txt).

- With a client id and secret from Owen's Blizzard developer account, the API answered every
  request (token, base URL, search). This closes the gap "whether the replay API still returns
  packs in 2026" for the versions listed below.
- Packs listed per client version: 4.8.2 416, 4.8.3 454, 4.8.4 267, 4.8.6 314, 4.9.0 230, 4.9.1
  210, 4.9.2 222, 4.9.3 260, 4.10.0 100, and 3.16.1 none (that version exists only as the two
  direct packs).
- Version 4.9.2: 222 packs, of which 115 are empty and 107 hold data, 34.24 GB in all. The empty
  packs match the open issue about empty archives; they are skipped, not an error.
- One pack downloaded as the trial: 10,000 replays in 364 MB (717 MB unpacked). 9,462 are
  version 4.9.2 and 538 are 4.9.1, so a pack is not pure and each replay's own version decides
  which build plays it. 7,343 have an MMR for both players. Both at or above 3500: 2,386. At or
  above 4500: 484. A Protoss player and both at or above 4500: 268. A tenth last 19 metadata
  seconds or less.
- One of those (Protoss against Protoss, 4,642 and 4,800 MMR) played back on the 4.9.2 build from
  start to result: 13,837 loops, 1,731 observations, 1,960 raw actions, 8.3 seconds (about
  1,670 loops per second, 75 times real time). Corrected 2026-12-02 (review of pull request 5): the
  probe counted raw actions, which include camera moves and autocast toggles as well as unit
  commands, and it printed only the six most frequent unit-command abilities (963 actions; each of
  the other 39 at most 11). So at most 1,392 of the 1,960 are unit commands and at least 568 are
  other raw actions; the exact split needs a rerun that counts them.
- Not measured: the replay count of the other 106 packs. If they resemble the trial pack, version
  4.9.2 holds on the order of a million replays, about a quarter of them with both players at or
  above 3500. That is an extrapolation from one pack, to be replaced by the index of all of them.

## Addendum (2026-12-01): the published replay lists are readable without a sign-in

The AlphaStar Unplugged script names the three lists at `storage.cloud.google.com`, which asks for
a Google sign-in. The same objects answer anonymously at
`https://storage.googleapis.com/dm-starcraft-offline-datasets/offline-{train,test,debug}.csv`
(HTTP 200). They are now in WSL at `~/replays/unplugged_lists/` (untracked). Each row is a game
version and a replay hash. This closes the gap "replay count per set".

| List | Bytes | sha256 | Rows | 4.8.2 | 4.8.3 | 4.8.4 | 4.8.6 | 4.9.0 | 4.9.1 | 4.9.2 |
|---|---|---|---|---|---|---|---|---|---|---|
| train | 98,564,543 | `8b09a83fb0aa5a240db74a5a85e8a977f44ae735255183ae842787aa8fbabf37` | 1,388,233 | 195,339 | 401,879 | 122,010 | 251,368 | 128,888 | 118,992 | 169,757 |
| test | 1,103,411 | `ee5f55be9c3e2e403705f3819ae48c518e078ff736925faf2c461e3fd247b575` | 15,541 | 2,568 | 2,547 | 1,562 | 3,339 | 1,718 | 1,553 | 2,254 |
| debug | 574 | `9bd408130b39f3decb6626acfce7eb62a3bc01053db1628b1ea7362e1795d437` | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 8 |

- The train list's 1,388,233 rows agree with the paper's "about 1.4 million" games.
- For version 4.9.2 the published split is 169,757 train replays and 2,254 test replays. Of the
  trial pack's 10,000 replays, 1,866 are in the train list and 20 in the test list.
- So the held-out split can be the published one, not one of our own: train on listed train
  replays, validate offline on listed test replays.
- Corrected 2026-12-02 (review of pull request 5): a score on the test replays measures how well a
  policy predicts human actions. It is not comparable with the paper's strength results, which come
  from games: "We evaluate our agents by playing repeated games against a fixed selection of 7
  opponents: the very_hard built-in bot, as well as a set of 6 reference agents" (section 3.3,
  arXiv 2308.03526v1 HTML, one fetch) `[SECONDARY]`. The paper reports no score on a held-out replay
  set. Comparison with its Elo or robustness needs its match protocol.

## Addendum (2026-12-02): all 107 version 4.9.2 packs downloaded, unpacked and indexed

Evidence: [replay_index_4.9.2_full_2026-12-02.txt](_evidence/replay_index_4.9.2_full_2026-12-02.txt).

- 107 of 107 packs (34.24 GB) are on disk in WSL, each at its listed size; unpacked they are
  928,214 distinct replays (67.5 GB). 9,161 replays are in more than one pack, always with the
  same CRC and size.
- 928,207 replays are indexed by version, map, length, race, MMR, APM and result, with their
  pack and their AlphaStar Unplugged split; 7 have metadata that does not parse.
- Every 4.9.2 replay in the published lists is on disk: 169,757 train and 2,254 test (the 8
  debug replays are a subset of test). 756,196 replays are in neither list.
- Both players have an MMR in 676,068 replays; both are at or above 3500 in 210,354, 4500 in
  46,488, 5000 in 18,093 and 6000 in 2,025. Player MMR median 3149, p99 5632, max 7160.
- Games with a Protoss player where both MMRs are at or above 4500: 25,647, of them 22,057 in the
  train list. Terran and Zerg are about the same (25,491 and 25,893).
- 2,523 replays report version 4.9.3 and 689 report 4.9.1, so they need other builds to play back.

## Confabulation catches

One. A web search result summary said MSC "is built on ... the replay pack of about 800,000 matches". The
MSC paper text says 64396 replays in SC2LE, and 800,000 does not appear in the SC2LE paper text I read, so
the figure is not used.
