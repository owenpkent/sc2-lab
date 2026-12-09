# Experiments

Layout for each registered experiment, in `experiments/<track>/`:

- `<id>_<slug>.md`: the dossier, starting from the frozen
  [pre-registration](TEMPLATE_preregistration.md); status PLANNED, RUNNING or COMPLETE. The text from
  the first `## ` heading down to `## Post-freeze record` is hashed at the freeze (the harness
  `--registration-hash` flag prints it, the header line records it) and `--full` refuses if it
  changes. The freeze checklist, dated amendments, status and results go below that heading.
- `<id>_<slug>.py`: the harness (`--quick` offline checks, `--full` plays the batch).
- `<id>_<slug>_results.csv`: one row per game (seed, map, opponent, result, duration, crash flag).
- `_<id>_<slug>_adversary.md` and `_<id>_<slug>_preRun_adversary.md`: [adversary](TEMPLATE_adversary.md) reports.
- `_evidence/`: run logs and verifier output. Anything cited as evidence is tracked here.

Ids: track letter + number + slug. Tracks: a scripted bots, b learned policies, c opponent modeling
and meta, d ladder. Findings are banked in [LEARNINGS.md](LEARNINGS.md) only after an adversary pass.
Registered (PLANNED, draft pre-registrations, not frozen; each has its harness and a pre-run
adversary report):

| Id | Pre-registration | Harness | Pre-run adversary | Waits on |
|---|---|---|---|---|
| A1 | [a1_macro_vs_builtin](a/a1_macro_vs_builtin.md) | [a1_macro_vs_builtin.py](a/a1_macro_vs_builtin.py) | [PASS_WITH_FIXES](a/_a1_macro_vs_builtin_preRun_adversary.md) | StarCraft II and maps |
| B0 | [b0_smax_ippo_vs_mappo](b/b0_smax_ippo_vs_mappo.md) | [b0_smax_ippo_vs_mappo.py](b/b0_smax_ippo_vs_mappo.py) | [PASS_WITH_FIXES](b/_b0_smax_ippo_vs_mappo_preRun_adversary.md) | hook-validation, CPU-smoke and quick evidence regenerated at `3d56770` on 2026-12-04; pilot evidence still void pending a GPU run |

Re-check of the pre-run fixes (2026-12-01), both PASS_WITH_FIXES, blocking fixes applied:
[A1](a/_a1_macro_vs_builtin_preRun_recheck_adversary.md),
[B0](b/_b0_smax_ippo_vs_mappo_preRun_recheck_adversary.md).

Drafts with no harness yet: [b1_attack_decision](b/b1_attack_decision.md) (2026-12-08; a learned
attack decision against the best fixed threshold, with the decision-point interface it needs).

Vendored third-party code lives under `<track>/vendor/`, byte-identical to its source commit (sha256
in its README), excluded from pre-commit hooks and from line-ending conversion.
