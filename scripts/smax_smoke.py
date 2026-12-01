"""SMAX smoke test for WSL: JAX sees the GPU and a small batch of SMAX envs resets and steps.

Run inside WSL with the marl venv (see SETUP.md section 6), with GPU memory capped:

    XLA_PYTHON_CLIENT_PREALLOCATE=false XLA_PYTHON_CLIENT_MEM_FRACTION=0.12 \\
        nice -n 10 ~/venvs/marl/bin/python scripts/smax_smoke.py

A smoke check, not a benchmark: random actions, 64 envs, 100 steps.
"""
import time

import jax
import jaxmarl
from jaxmarl.environments.smax import map_name_to_scenario

BATCH, STEPS = 64, 100


def main() -> None:
    print("devices:", jax.devices())
    env = jaxmarl.make("HeuristicEnemySMAX", scenario=map_name_to_scenario("3m"))
    print("agents:", env.agents)
    _, state = jax.vmap(env.reset)(jax.random.split(jax.random.PRNGKey(0), BATCH))

    def rand_actions(key):
        ks = jax.random.split(key, env.num_agents)
        return {a: env.action_space(a).sample(k) for a, k in zip(env.agents, ks, strict=True)}

    @jax.jit
    def rollout(state, key):
        def body(carry, _):
            state, key = carry
            key, ka, ks = jax.random.split(key, 3)
            acts = jax.vmap(rand_actions)(jax.random.split(ka, BATCH))
            _, state, _, done, _ = jax.vmap(env.step)(jax.random.split(ks, BATCH), state, acts)
            return (state, key), done["__all__"].sum()

        _, dones = jax.lax.scan(body, (state, key), None, length=STEPS)
        return dones.sum()

    t0 = time.time()
    rollout(state, jax.random.PRNGKey(1)).block_until_ready()
    compile_s = time.time() - t0
    t0 = time.time()
    ended = rollout(state, jax.random.PRNGKey(2)).block_until_ready()
    run_s = time.time() - t0
    print(
        f"compile+run {compile_s:.1f}s, run {run_s:.3f}s, "
        f"{BATCH * STEPS / run_s:,.0f} env-steps/s, episodes ended {int(ended)}"
    )


if __name__ == "__main__":
    main()
