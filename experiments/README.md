# Experiments

Layout for each registered experiment, in `experiments/<track>/`:

- `<id>_<slug>.md`: the dossier, starting from the frozen
  [pre-registration](TEMPLATE_preregistration.md); status PLANNED, RUNNING or COMPLETE.
- `<id>_<slug>.py`: the harness (`--quick` offline checks, `--full` plays the batch).
- `<id>_<slug>_results.csv`: one row per game (seed, map, opponent, result, duration, crash flag).
- `_<id>_<slug>_adversary.md` and `_<id>_<slug>_preRun_adversary.md`: [adversary](TEMPLATE_adversary.md) reports.
- `_evidence/`: run logs and verifier output. Anything cited as evidence is tracked here.

Ids: track letter + number + slug. Tracks: a scripted bots, b learned policies, c opponent modeling
and meta, d ladder. Findings are banked in [LEARNINGS.md](LEARNINGS.md) only after an adversary pass.
Registered (PLANNED, draft pre-registrations, not frozen):
[a1_macro_vs_builtin](a/a1_macro_vs_builtin.md),
[b0_smax_ippo_vs_mappo](b/b0_smax_ippo_vs_mappo.md).
