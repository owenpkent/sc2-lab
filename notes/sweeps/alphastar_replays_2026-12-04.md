# Sweep: AlphaStar's own game replays and official video, 2026-12-04

**Question.** Where are the replays of games played BY the AlphaStar agents published (not the human
replays used to train it), and can we play them back here (Linux headless build 4.9.2, Base74741)?

**Method.** Raw page text and HTTP headers fetched with `curl` (HEAD only for files), DeepMind blog pages,
the Nature article page (HTML), the Blizzard s2client-proto README and PySC2 `lib.py`. WebSearch was used
only to find sources. Nothing downloaded: no replay, zip, PDF or video (HEAD requests and oEmbed JSON only).
The research pipeline `add` was not used (no PDFs needed). Fetched 2026-12-04. Already known and not
repeated: Blizzard human replay packs, Linux build list and sizes (see
[replay_data_2026-12-01.md](replay_data_2026-12-01.md)), PySC2 version dependence (see
[replay_parsing_2026-12-01.md](replay_parsing_2026-12-01.md)).

Tags: `[VERIFIED-AT-SOURCE]` read in primary text or headers this session. `[SINGLE-SOURCE]` one source.
`[SECONDARY]` read via a mirror or description. `[NOT FOUND]` not located.

## A. Replays

| Source | What it holds | Version | Count | Relevance | Tag |
|---|---|---|---|---|---|
| Official DeepMind page `deepmind.com/research/open-source/alphastar-resources`, linked from both DeepMind blog posts as "Download all 11 replays of the games against TLO and MaNa" ([Jan 2019 post](https://deepmind.google/blog/alphastar-mastering-the-real-time-strategy-game-starcraft-ii/)) and "View all Battle.net game replays" ([Oct 2019 post](https://deepmind.google/blog/alphastar-grandmaster-level-in-starcraft-ii-using-multi-agent-reinforcement-learning/)) | The landing page for both replay sets | n/a | n/a | The page is GONE on the live site: `deepmind.com/...` redirects (302) to `deepmind.google/research/open-source/alphastar-resources`, which redirects (302) to the `deepmind.google/` home page. Wayback was offline (502 and "Temporarily Offline") so the original could not be read | [VERIFIED-AT-SOURCE] (link text, dead redirect) |
| Jan 2019 demonstration replays, files on `kstatic.googleusercontent.com` (URLs taken from a Blogger mirror of the resources page, [mirror](https://symmetricaldatasecurity.blogspot.com/2019/10/grandmaster-level-in-starcraft-ii-using.html)). All 11 answer HTTP 200 on HEAD today | `AlphaStar_TLO_Game_1..5`, `AlphaStar_MaNa_Game_1..5` (raw interface, post-processed to add heuristic camera movements) and `Mana_AlphaStar_exhibition_game.SC2Replay` (camera interface). TLO games dated 12 Dec 2018, MaNa games 19 Dec 2018, exhibition 24 Jan 2019 (mirror text). Sizes 69,223 to 406,611 B (HEAD Content-Length; 11 files about 1.9 MB in all) | 4.6.2 (blog: "trained to play StarCraft II (v4.6.2)"); the replay headers were NOT read | 11 (5 TLO + 5 MaNa + 1 exhibition) | The only record of the original agents. Matchup: AlphaStar is Protoss in all 11 ("specialise in playing a single race ... Protoss", Protoss v Protoss, CatalystLE ladder map, DeepMind blog). TLO played Protoss in them per the blog | [VERIFIED-AT-SOURCE] (11 files live, 4.6.2, Protoss, map, 5-0 results); [SECONDARY] (per-game dates and the camera post-processing note, from the mirror) |
| Nature 2019 Supplementary Data zip, [41586_2019_1724_MOESM2_ESM.zip](https://static-content.springer.com/esm/art%3A10.1038%2Fs41586-019-1724-z/MediaObjects/41586_2019_1724_MOESM2_ESM.zip) (linked from the [Nature article](https://www.nature.com/articles/s41586-019-1724-z), DOI 10.1038/s41586-019-1724-z) | Article text: "All the games that AlphaStar played online can be found in the file 'replays.zip' in the Supplementary Data, and the raw data from the Battle.net experiment can be found in 'bnet.json'". Supplement description: "This zipped file contains the pseudocode, StarCraft II replay files, detailed neural network architecture and raw data from the Battle.net experiment." HEAD: 200, 21,970,868 B (21.97 MB), `application/octet-stream` | NOT READ. Nature page and blog state none; Methods text was not in the HTML I fetched | NOT READ (the zip was not opened). Secondary only: Scientific American "61 wins out of 90" games, a Team Liquid forum comment 25/30 Protoss, 18/30 Terran, 18/30 Zerg (secondary, forum, not rechecked) | Holds the Protoss v Terran games we want, but which matchups and how many per race inside the zip is unverified. The article says `replays.zip` is inside this zip (not verified, zip not opened) | [VERIFIED-AT-SOURCE] (URL, size, article statement); [NOT FOUND] (count, races, versions); [SINGLE-SOURCE] (the 90 games figure) |
| Same Nature article, human replays used for training | "All the human replays used for imitation learning can be found at github.com/Blizzard/s2client-proto" | n/a | n/a | Not AlphaStar's own games; already covered in the replay-data sweep | [VERIFIED-AT-SOURCE] |
| Licence or terms for the AlphaStar replays | Nature page shows no Creative Commons statement for the supplement (regex search of the page for "licensed under" and "Creative Commons" found nothing). The DeepMind terms page that carried them is gone | n/a | n/a | Assume the Blizzard AI and ML License still governs playing the games back in the engine (Owen's decision). Redistribution of replays: do not | [NOT FOUND] (any explicit terms) |

## B. Playback with the 4.9.2 Linux build

- PySC2 README: "Replays are version dependent, so a 3.16 replay will fail in a 3.16.1 or 3.17 binary"
  [VERIFIED-AT-SOURCE] (raw README text). A 4.9.2 build therefore cannot be assumed to play 4.6.2 replays.
- Jan 2019 set (v4.6.2): needs build 4.6.2 (`Base69232`). PySC2 `lib.py` line 69:
  `Version("4.6.2", 69232, ...)` [VERIFIED-AT-SOURCE]. Blizzard's README lists the package
  [SC2.4.6.2.69232.zip](https://blzdistsc2-a.akamaihd.net/Linux/SC2.4.6.2.69232.zip) and HEAD returns 200 with
  3,250,911,749 B (3.25 GB), same size as the sweep of 2026-12-01 [VERIFIED-AT-SOURCE]. So a Linux package
  exists for this set. Caveats: the replay header was not read (the 4.6.2 claim comes from the blog); the games
  were played on CatalystLE and the Linux package has no map download, so the map must be present (Blizzard map
  packs for 2018 ladder seasons are listed in the README; which pack holds CatalystLE is [NOT FOUND]).
- Nature set (Battle.net, 2019): version [NOT FOUND]. The versions in the zip decide the build; the Blizzard
  Linux list covers 4.6.0 to 4.10 (the README ends at 4.10, and has gaps: no 4.8.0, 4.8.1, 4.8.5, 4.10.1). The
  4.9.2 build plays only replays whose own build is Base74741; PySC2 `lib.py` maps 4.9.2 to 74741
  [VERIFIED-AT-SOURCE]. Whether any Nature replay is 4.9.2 is open.
- Camera note: the 10 raw-interface Jan replays were post-processed to add camera movement ("heuristic
  camera movements", mirror text) [SECONDARY]; raw-interface observation playback via PySC2 `raw=True` should
  still work, since the sweep of 2026-12-01 already did this on 3.16.1 and 4.9.2 human replays.

## C. Official video

| URL | Title (YouTube oEmbed) | Covers | Tag |
|---|---|---|---|
| [youtube.com/watch?v=cUTMhmVh1qs](https://www.youtube.com/watch?v=cUTMhmVh1qs) | DeepMind StarCraft II Demonstration (Google DeepMind channel) | The live demonstration stream; the Jan 2019 blog embeds it and lists it as "Watch the Exhibition game against MaNa" | [VERIFIED-AT-SOURCE] (oEmbed title and channel, blog link text). Full length and whether it contains all 11 games: [NOT FOUND] |
| [youtube.com/watch?v=HcZ48JDamyk](https://www.youtube.com/watch?v=HcZ48JDamyk) | AlphaStar Agent Visualisation (channel Max Jaderberg, not DeepMind's) | Blog: "a visualisation of AlphaStar's entire second game against MaNa" | [VERIFIED-AT-SOURCE] |
| [youtu.be/6EQAsrfUIyo](https://youtu.be/6EQAsrfUIyo) | Game highlights of AlphaStar versus Team Liquid's TLO and MaNa (Google DeepMind) | Highlights of the 10 raw-interface games | [VERIFIED-AT-SOURCE] |
| [youtube.com/watch?v=UuhECwm31dM](https://www.youtube.com/watch?v=UuhECwm31dM) | AlphaStar: The inside story (Google DeepMind) | Documentary-style explainer, not game footage | [VERIFIED-AT-SOURCE] |
| [youtube.com/watch?v=xP7LwZxq0ss](https://www.youtube.com/watch?v=xP7LwZxq0ss) | AlphaStar results (Google DeepMind), embedded in the Oct 2019 post | Summary of the Battle.net results | [VERIFIED-AT-SOURCE] (title); content not watched |
| [youtube.com/watch?v=KPLYhRBCcvk](https://www.youtube.com/watch?v=KPLYhRBCcvk) | AlphaStar League exploiter discovery (Google DeepMind), Oct 2019 post | League training explainer | [VERIFIED-AT-SOURCE] (title) |

Official video of the Battle.net games: the Oct 2019 post links replays, not a video list; no DeepMind video
of those games was found [NOT FOUND]. Third-party casts were not pursued (the replays survive on the
DeepMind-hosted files and the Springer zip).

## D. What this means (candidate slices)

- Cheapest win: the 11 Jan 2019 files are tiny (about 1.9 MB total), still online, Protoss v Protoss on one
  map, one build (4.6.2, Linux package exists). Falsifiable test 1: read the header of one file with `mpyq` or
  s2protocol (no engine) and confirm base build 69232 and Protoss v Protoss; if it is not 69232, the "needs
  4.6.2" row is wrong. Needs Owen's OK to download one file.
- Falsifiable test 2: the Nature zip is 21.97 MB. List its entries (central directory only) and read each
  `.SC2Replay` header: count by race pair and by `base_build`. This decides Protoss v Terran availability and
  which Linux builds are needed. Needs Owen's OK to download the zip (the rule here is no downloads).
- Playing back the 4.6.2 set needs a 3.25 GB build plus a map; it does not need the 4.9.2 build.
- The AlphaStar agents' replays are limited to Protoss in 2018 and all races in 2019. They are an evaluation
  or inspection set, not a human-style imitation set (the agent actions are raw-interface, plus the camera
  post-processing).

## Gaps

- The original resources page text and the "Nature paper version" tab links: Wayback offline, so recovered only
  through a third-party mirror (which retained the 11 Jan links only; the Nature tab links were not in the mirror
  HTML). `[NOT FOUND]`.
- Count, races, matchups and per-replay versions of the Nature replays: `[NOT FOUND]` (zip not opened).
- Nature Methods text on the Battle.net protocol (dates, race split): the Nature HTML fetched here did not
  include the Methods, so only the Data availability statement was read.
- Licence terms for the AlphaStar replay files: `[NOT FOUND]`.
- Wall-clock length of the demonstration stream video: not read.

## Confabulation catches

Zero. Search-engine summaries said the game version was unverified, and a Blogger mirror says "10 replays";
neither statement was used without the primary line. The 4.6.2 figure comes from the DeepMind Jan 2019 post
text, not a summary. The Nature supplement HEAD request and the `replays.zip` quote were each fetched with
`curl` from the page, and the quote repeated in a second pass.

## Addendum (2026-12-04): the Nature supplement zip, opened

Approved one download: `41586_2019_1724_MOESM2_ESM.zip` (21,970,868 B, matches the HEAD size). Unpacked only
under `replays/alphastar_nature/` (gitignored). Headers read with `mpyq` (`replay.gamemetadata.json`), no
game. Counts and versions only; no replay content copied. Tags: [VERIFIED-AT-SOURCE] (read from the files).

- Contents: `pseudocode.zip`, `bnet.json` (99,134 B), `detailed-architecture.txt`, `replays.zip` (21,981,368 B),
  plus macOS junk (`__MACOSX`, `.DS_Store`). No licence, terms or readme file anywhere, inner zip included
  (Licence: [NOT FOUND], still).
- Replays: 360 `.SC2Replay` in `replays.zip` under `replays_paper_ready/{Final,Mid,Supervised}/{Protoss,Terran,Zerg}/`,
  names `AlphaStar[Mid|Supervised]_NNN_XvY.SC2Replay` (`Final` files are `AlphaStar_NNN_XvY`), X = AlphaStar
  race, Y = opponent race. Final 90 (30 per race), Mid 180 (60 per race), Supervised 90 (30 per race).
  All 360 headers parsed, 0 errors.
- `bnet.json`: `{"schema": "dict2", "data": [360 rows]}`; each row has experiment name, AlphaStar MMR,
  AlphaStar race, outcome, whether the opponent was random, account and game number, AlphaStar and opponent
  league, opponent race, opponent MMR. Final: 90 games, 61 wins and 29 losses (agrees with the paper's 61
  of 90). Mid 158 wins, 22 losses; Supervised 57 wins, 33 losses.
- AlphaStar race v opponent race, Final (bnet.json, equals the file names): PvP 14, PvT 4, PvZ 12, TvP 8,
  TvT 7, TvZ 15, ZvP 14, ZvT 10, ZvZ 6. Protoss v Terran: Final 4 (all won), Mid 12 (11 won), Supervised 12
  by bnet.json (13 by file name, see below; 8 won, 4 lost). Header race pairs are in player-slot order, not
  AlphaStar-first, so use the file names and `bnet.json` for the matchup.
- Versions (metadata `GameVersion` / `BaseBuild`): Final 60 replays 4.9.3 (Base75025) and 30 replays 4.10.0
  (Base75689); Mid 180 all 4.9.3; Supervised 90 all 4.10.0. All 4 Final PvT replays are 4.10.0.
- Maps (Title): New Repugnancy LE 99, King's Cove LE 96, Kairos Junction LE 91, Cyber Forest LE 74.
- Version 4.9.2 (Base74741): none. Needed builds are 4.9.3 (240 replays) and 4.10.0 (120). Blizzard's Linux
  list has both (4.9.3 3.62 GB, 4.10 4.12 GB, sizes from the 2026-12-01 sweep). Playback not tried.
- Small mismatch: Supervised PvT is 12 in `bnet.json` and 13 by file name (and PvP 5 against 4); not
  resolved, probably a labelling difference between the two files.
- Not determined: map files needed on the Linux build (the four maps are 2019 ladder maps; which Blizzard map
  pack has them was not checked), and whether the replays play back on 4.9.3 or 4.10 (no game run).
