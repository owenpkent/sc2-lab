# CLAUDE.md: sc2-lab

Read this every session, then [PHASE_STATE.md](PHASE_STATE.md), then the top of
[experiments/LEARNINGS.md](experiments/LEARNINGS.md).

## What this repo is

A solo research lab for StarCraft II bots built on python-sc2 (`burnysc2`, imported as `sc2`): scripted
macro bots first, then learned policies (RL, imitation, MARL) judged by win rate against fixed opponent
pools. The research process is modeled on `W:\dev\zeta-function` (the original) and
`W:\dev\quant-research` (the first port to a non-math domain); see [OPERATIONS.md](OPERATIONS.md). Prior
art notes live in [docs/prior-art.md](docs/prior-art.md). Research and local play only: the only
outward target is the AI Arena ladder, and any submission is Owen's decision.

## Stance

- **Assume known until shown otherwise.** Every question gets a prior-art sweep before code.
- **Negative results are coordinates, not failures.** A clean kill is a bankable finding.
- **A win-rate gain is guilty until proven innocent.** The default explanation is a weak opponent pool,
  too few games, a lucky seed, a map the bot overfits, or an optional stopping rule.

## About the owner

The owner is Owen, a wheelchair user with muscular dystrophy.

- **Typing is hard.** He works mouse-first; the pointer is cheap. Be proactive. Make the call yourself on small or reversible things instead of asking for confirmation.
- **Ask only when the answer changes the outcome.** Then end the turn with 2 to 4 lettered options (A/B/C) and mark the one you recommend, so he can answer with one character. Use clickable choices when the interface offers them. Never end on an open question that needs typed prose.
- **Keep replies short.** Long explanations cost him more than they give.
- **Dictated prompts.** His prompts are often dictated, so names may be mistranscribed. Check a plausible proper noun against the repo before treating it as something new.
- **PowerShell on Windows.** Use PowerShell syntax. Prefer single-line commands.
- **Accessibility matters.** Many of Owen's projects are tools he actually uses.
- **Clickable files.** Any file or folder he might open goes in a reply as a clickable markdown link, never only in a code span.

## Hard discipline gates (every experiment)

1. **Pre-registration first.** Copy [experiments/TEMPLATE_preregistration.md](experiments/TEMPLATE_preregistration.md),
   fill it, and commit it BEFORE any game of the evaluation is played. Changes afterwards are dated
   amendments, never silent edits. The freeze is one commit: frozen values, registration hash and
   FROZEN title together. No adversary pass is needed before a freeze, except for an evaluation
   expected to take more than about 8 hours of compute, which gets one short pre-freeze pass
   (Owen, 2026-12-03). Gate 11 still applies to every result.
2. **Fixed opponent pool and map pool.** Named in the pre-registration, with race, difficulty and build
   for built-in AIs, and version or commit for any bot opponent. No swapping opponents after seeing results.
3. **Game count and stopping rule are fixed in advance.** No optional stopping: stopping when the win rate
   looks good inflates significance. Sequential designs need a registered alpha-spending rule.
4. **Report win rate with a confidence interval** (Wilson, or a paired bootstrap for A/B), never a bare
   percentage. Draws and crashes are counted and reported, not dropped; a crash is a loss unless the
   pre-registration says otherwise.
5. **Seed discipline.** Record the SC2 random seed, game version, map version, python-sc2 version and bot
   commit for every batch. Evaluation seeds are disjoint from training seeds.
6. **Held-out evaluation.** For learned policies: training maps, opponents and seeds are separated from
   the evaluation set, declared in advance, and the evaluation set is touched once.
7. **Count your tries.** Record every configuration run (hyperparameters, reward shapes, builds). Correct
   for multiple comparisons when choosing among variants.
8. **Baselines first.** Beat the strongest scripted baseline (and the previous best bot), not just a
   weak built-in difficulty. Skill against a weak or exploitable opponent is not strength.
9. **Cheese and exploit audit.** Check that wins are not from a single exploit (a bug, a map quirk, an
   AI blind spot): inspect replays of wins and report the win-condition mix.
10. **Fail closed.** Missing game, map or opponent makes the code abstain with a clear message, never
    silently substitute another.
11. **Adversary before banking.** A result enters LEARNINGS only after an adversary pass
    ([experiments/TEMPLATE_adversary.md](experiments/TEMPLATE_adversary.md)) returns PASS or
    PASS_WITH_FIXES with the fixes applied.

## Citation discipline

- Never cite from memory. Verify at source (arXiv abs, DOI, publisher, GitHub) and tag
  `[VERIFIED-AT-SOURCE]`, `[SECONDARY]`, `[NOT FOUND]`, or `[SINGLE-SOURCE]`.
- WebFetch summaries are a small model's reading and can confabulate. Load-bearing claims get a second
  fetch or a primary-text read. Count confabulation catches in the adversary report.
- No PDF downloads without Owen's approval; PDFs and decks are gitignored, the index is the tracked artifact.
  Exception: the research pipeline may fetch open-access arXiv PDFs to cache their text
  (`add arxiv:<id>`); the text goes into the gitignored cache and the PDF is not kept.
- **Literature questions go through the research pipeline** ([research/README.md](research/README.md)):
  question file, cached sources, claims tied to verbatim quotes, mechanical `verify`, then an
  entailment check by a different agent, then a generated page in `docs/research/`. A rendered claim
  counts as `[VERIFIED-AT-SOURCE]`. Never hand-edit a rendered page.

## Evidence rule

Anything cited as load-bearing evidence (an adversary report, a gate verdict, a game log summary) is
tracked at write time: next to the citing dossier (`_<id>_adversary.md`) or in an `_evidence/` dir.
Never cite into the scratchpad or `replays/`, which are untracked.

## Game and data

- StarCraft II is not installed on Windows. Games run on Blizzard's headless Linux build 4.9.2
  inside WSL 2 (Ubuntu, GPU visible, capped at 16 threads and 32 GB in `.wslconfig`), which also
  holds JAX/SMAX; the commands are in [SETUP.md](SETUP.md). Launch a game only when Owen has asked
  for it or the task he set includes it, one game at a time. Development-seed games are allowed
  under the guard in [OPERATIONS.md](OPERATIONS.md); an evaluation game needs a frozen
  registration. Tests must run without the game.
- **The GPU is shared** with Owen's other projects (Unreal renders, ComfyUI, video). A GPU job runs
  only when Owen says plainly that it is free for a stated time ("relatively free" is not a yes),
  and only after checking that no render or video process is running. Signal jobs by recorded PID,
  never `pkill -f`. See [notes/incidents/gpu_contention_2026-12-02.md](notes/incidents/gpu_contention_2026-12-02.md).
- Replays go under `replays/` (gitignored). Only summaries (win counts, seeds, versions) are tracked.
- Terms: Blizzard's AI and Machine Learning License covers API use; do not redistribute maps or replays.

## Key files

| File | Role |
|---|---|
| [PHASE_STATE.md](PHASE_STATE.md) | Navigation: current state, last verified state. One screen. |
| [experiments/LEARNINGS.md](experiments/LEARNINGS.md) | Canonical numbered findings, newest first. |
| [TODO.md](TODO.md) | Open work only. |
| [OPERATIONS.md](OPERATIONS.md) | Session loop, verification stack, cadences. |
| [SETUP.md](SETUP.md) | Install SC2, maps, `SC2PATH`, uv commands. |
| [docs/prior-art.md](docs/prior-art.md) | Prior-art notes. |
| [notes/sweeps/](notes/sweeps/existing_work_2026-11-30.md) | Sweep notes (existing code and materials). |
| [research/README.md](research/README.md) | Research pipeline: procedure, agent briefs, failure modes. |
| `docs/research/` | Generated, claim-checked pages, one per question. |
| [experiments/README.md](experiments/README.md) | Experiment layout, ids, file set. |

## Conventions

- **No em dashes anywhere** (checked by `tools/check_style.py`).
- Python 3.12 via uv. Run from the repo root: `uv run pytest -q`, `uv run ruff check .`.
- Full gate after any change: `uv run python tools/run_all_checks.py`.
- Experiment ids: track letter + number + slug (`a1_macro_vs_builtin`). Tracks: a scripted bots,
  b learned policies, c opponent modeling and meta, d ladder.
- Use ripgrep (`rg`) for searches, never grep.
- Keep the machine responsive: one test command at a time, cap parallel workers at half the cores,
  never run games in parallel without Owen's say-so.

## Git

- Commit and push only when Owen asks or the task he set includes it.
- No AI attribution, co-author trailers, or session links in commits, PRs, or code.
- Public repo: github.com/owenpkent/sc2-lab (MIT). Never track local paths, NAS paths, replays,
  third-party media or transcripts; keep them gitignored.

## When in doubt

Prefer the smaller, falsifiable test. Write the kill criterion before the code. If a win rate looks
too good, look at the opponent pool first.
