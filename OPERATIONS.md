# Operations: how the research loop runs

Modeled on `W:\dev\zeta-function\OPERATIONS.md` via `W:\dev\quant-research\OPERATIONS.md`, adapted to
StarCraft II bot research.

## The repo is the substrate

State lives in files, not in chat. A fresh session must be able to pick up from
[PHASE_STATE.md](PHASE_STATE.md), [experiments/LEARNINGS.md](experiments/LEARNINGS.md), and
[TODO.md](TODO.md) alone.

## Session loop

1. **Start**: read CLAUDE.md, PHASE_STATE.md, the newest LEARNINGS entries, and the open TODO section
   for the active frame.
2. **Plan**: pick one item. If it is a new question, a prior-art sweep comes first.
3. **Execute**: delegate well-specified chunks to role agents ([.claude/agents/](.claude/agents/)):
   surveyor (sweeps, through the research pipeline in [research/README.md](research/README.md)), builder (bots and experiments to a frozen pre-registration), verifier (independent
   recomputation of a headline number), adversary (falsification). Keep design and synthesis in the main loop.
4. **Synthesize**: dossier updated, LEARNINGS entry drafted (PROPOSED), adversary pass, fixes applied,
   entry banked.
5. **End**: amend PHASE_STATE "Current state" in place, refresh "Last verified state", rotate
   superseded paragraphs verbatim into the archive, run the gate, commit when authorized.

## Frames

A frame is one registered research question with a finite budget. Registration (in TODO.md under the
frame's heading) names: the question, the experiments, numbered exits (what ends the frame, success or
kill), a tripwire (three consecutive UNMOVED adversary grades triggers a frame audit), and an expiry
date. A frame cannot exempt itself from its own exits. When no frame is open, standing lanes and setup
work run: prior-art sweeps and research-pipeline questions, drafting pre-registrations and harnesses,
installs, and smoke games, pilots and other runs on development seeds, each recorded where its
experiment's registration says. No evaluation game is played and nothing is banked until the
experiment is registered and frozen (frameless-window guard, reworded by Owen on 2026-12-03, H10).
An experiment that belongs to no open frame registers its frame in TODO.md in its freeze commit, so
the exits, tripwire and expiry are set before any evaluation game.

**Standing lanes** run regardless of frame: the gate, version pin checks, and replication of banked results.

## Verification stack (per headline win rate)

1. **Known-answer checks**: the evaluation harness reproduces a known answer, for example a bot that
   never acts loses all games, and a bot against itself sits near 50 percent given enough games.
   Pure helpers (intervals, thresholds) are unit-tested without SC2.
2. **Two independent computations**: the verifier recomputes the win rate and interval from the raw
   per-game results file with different code (for example Wilson vs exact binomial).
3. **Determinism and provenance**: every batch records seed, SC2 version, map version, python-sc2 version
   and bot commit; the per-game results file is tracked and its digest is quoted in the dossier.
4. **Adversary**: the checks in [experiments/TEMPLATE_adversary.md](experiments/TEMPLATE_adversary.md)
   (opponent pool, stopping rule, seed separation, crash accounting, exploit audit, citations).

## Cadences

| Lane | Cadence | Output |
|---|---|---|
| Gate (`tools/run_all_checks.py`: ruff, pytest, style, records) | after every change | `N/N passed` |
| Version pin check (burnysc2, SC2 build) | before each evaluation batch | note in the dossier |
| Regression check of the development bot ([scripts/dev_batch.py](scripts/dev_batch.py): the branch against its base, 20 seeds each, plan fixed first, `--behind 6`; it catches large drops only) | before a bot branch merges | `notes/devgames/<name>.csv`, summary in the pull request |
| WATCH sweep (new SC2 AI papers, python-sc2 releases) | about every 14 days | `notes/sweeps/watch_sweep_<date>.md` |
| TODO compaction | when TODO.md passes about 300 lines | checked items rotated |

## Escalate to Owen

Installing or launching StarCraft II or WSL 2, spending money, downloading PDFs, anything outward-facing
(submitting to aiarena.net, publishing, posting), a frame registration or closure, and any result that
would be a publication candidate.

## Costs

See [TOKEN_EFFICIENCY.md](TOKEN_EFFICIENCY.md). The cheapest agent is the one you do not launch. Games
are also a cost: they use CPU and RAM, so run one at a time unless Owen approves otherwise.
