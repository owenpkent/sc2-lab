# Vendored JaxMARL baselines (commit 3f4f3d3)

Source: https://github.com/FLAIROx/JaxMARL at commit
`3f4f3d3fc5de08cf179b6dae7db68d40abe85b5f`. Licence: Apache-2.0 (copy in `LICENSE`). This is
upstream code, not ours; it is excluded from ruff. Used by
[the B0 harness](../../b0_smax_ippo_vs_mappo.py).

Files fetched from `https://raw.githubusercontent.com/FLAIROx/JaxMARL/<commit>/<path>`. The
`*.orig.*` copies are byte-identical to upstream; the harness refuses to run `--full` if a hash
differs.

| Local file | Upstream path | sha256 |
|---|---|---|
| `ippo_rnn_smax.orig.py` | `baselines/IPPO/ippo_rnn_smax.py` | `54f719eaf1e4ffc93d5be7c028a970bbca2434258b55eec449e5601101f47669` |
| `ippo_rnn_smax.orig.yaml` | `baselines/IPPO/config/ippo_rnn_smax.yaml` | `d68c4dc9fe95d01e4909f4da11f17017468f4c644d9b4d6860b518050c34eb41` |
| `mappo_rnn_smax.orig.py` | `baselines/MAPPO/mappo_rnn_smax.py` | `25cf084c0d15cedcd7118e2e234e6d8f85d2b6cdc2165ce65ca401e4e0bc525d` |
| `mappo_homogenous_rnn_smax.orig.yaml` | `baselines/MAPPO/config/mappo_homogenous_rnn_smax.yaml` | `df3b5ec84fdc9aa15414c83a1b56c4174bdd3744a9e3647c38a19cd87b542720` |
| `LICENSE` | `LICENSE` | `194e94abef030f092fde5f16e9966ba07f1c83455467a7f2cf9f9282335288c4` |

## Edits (only the two trainers; the YAML configs are used unedited, from the `.orig.yaml`)

`ippo_rnn_smax.py` and `mappo_rnn_smax.py` differ from their `.orig.py` only by:

- (a) `train` also returns `final_params` (IPPO: the network; MAPPO: the actor, which is all
  evaluation needs). The one upstream line replaced is `return {"runner_state": runner_state}`.
- (b) a new `make_evaluate(config, num_episodes, random_policy=False, policy_fn=None)` inserted
  before the `@hydra.main` entry point. It runs `num_episodes` parallel envs for their first
  episode each, samples actions from the policy with the available-action mask as in training, and
  reads `info["returned_won_episode"][:, 0]` of `SMAXLogWrapper` at the step `done["__all__"]` is
  true, the same quantity the trainers log as `win_rate`. It also returns losses, draws, timeouts,
  mean episode length, a win count from the final env state (a mismatch flags the run), and, for
  the C4 scenarios, per-episode end states. `random_policy=True` draws uniformly from the available
  actions (control C1); `policy_fn` takes a scripted policy (hook validation).

The harness pins the sha256 of both edited trainers, so any further change refuses to run. Show the
diff in the dossier with `diff ippo_rnn_smax.orig.py ippo_rnn_smax.py` (same for MAPPO).
