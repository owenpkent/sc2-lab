"""B0 harness: IPPO vs MAPPO on the 14 SMAX scenarios (JaxMARL reference configs, unchanged).

Spec: experiments/b/b0_smax_ippo_vs_mappo.md (the pre-registration). Modes:
  --quick      offline checks (C2): run plan, key separation, bootstrap against rliable, results
               schema, freeze-gate self test. No GPU. Run it in the WSL venv (needs rliable).
  --pilot      P0 and C3 (2s3z, seeds 100 and 101, full budget). Refuses unless the GPU is
               confirmed free by Owen (--gpu-free-confirmed) and a memory fraction is given.
  --full       C1 and the 280 registered runs. Refuses unless frozen, vendored trainers verified,
               pilot evidence exists, and the GPU is confirmed free.
  --cpu-smoke  tiny CPU-only end to end check of the edited trainers (not a result). Refuses
               unless JAX_PLATFORMS=cpu.

jax is imported only inside run_one, after every refusal check has passed.
"""
from __future__ import annotations

import argparse
import copy
import csv
import importlib.metadata as md
import importlib.util
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
for p in (str(ROOT), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

import b0_logic as L  # noqa: E402

PREREG = HERE / "b0_smax_ippo_vs_mappo.md"
RESULTS_CSV = HERE / "b0_smax_ippo_vs_mappo_results.csv"
EVIDENCE = HERE / "_evidence"
PILOT_FILE = EVIDENCE / "b0_pilot.txt"
RESTART_LOG = EVIDENCE / "b0_restart_log.txt"
VENDOR = ROOT / L.VENDOR_REL
TRAINERS = {
    "ippo": ("ippo_rnn_smax.py", "ippo_rnn_smax.orig.yaml"),
    "mappo": ("mappo_rnn_smax.py", "mappo_homogenous_rnn_smax.orig.yaml"),
}
MAX_RESTARTS = 2  # registered rule is "a crash restarts that run with the same seed"; cap is ours
# Tolerances for the rliable cross-check (C2). Points are deterministic; CIs are Monte Carlo.
POINT_TOL = 1e-9
CI_TOL = 0.01


def refuse(msg: str, code: int = 2) -> int:
    print(f"ABSTAIN: {msg}")
    return code


# ---------------------------------------------------------------- --quick

def quick() -> int:
    import numpy as np

    problems = []
    problems += L.check_key_separation()
    plan = L.run_plan()
    if [r["method"] for r in plan[:140]] != ["ippo"] * 140 or plan[140]["method"] != "mappo":
        problems.append("plan order is not all IPPO then all MAPPO")
    if [r["scenario"] for r in plan[:140:10]] != list(L.SCENARIOS):
        problems.append("scenario order differs from the registration")
    if len(L.c1_plan()) != 14 or len(L.pilot_plan()) != 5:
        problems.append("C1 or pilot plan size wrong")

    # Own bootstrap sanity on synthetic data with a known answer.
    rs = np.random.default_rng(0)
    x = rs.random((10, 14)) * 0.5 + 0.4
    y = rs.random((10, 14)) * 0.35  # all below x: P(x > y) = 1
    p, lo, hi = L.boot_prob_improvement(x, y)
    if not (lo <= p <= hi) or p < 0.99:
        problems.append(f"PoI sanity failed: {p:.3f} [{lo:.3f}, {hi:.3f}]")
    p0, lo0, hi0 = L.boot_prob_improvement(y, y.copy())
    if not (lo0 <= 0.5 <= hi0) or abs(p0 - 0.5) > 1e-12:
        problems.append("PoI of identical data is not 0.5 inside its interval")

    # Cross-check against rliable on synthetic data (abstain on disagreement).
    try:
        from rliable import library as rly
        from rliable import metrics
    except ImportError:
        return refuse("rliable is not installed; the bootstrap cannot be cross-checked (C2).")
    rs = np.random.default_rng(1)
    xa = np.clip(rs.normal(0.55, 0.2, (10, 14)), 0, 1)
    ya = np.clip(rs.normal(0.45, 0.2, (10, 14)), 0, 1)
    ya[:, 3] = xa[:, 3] = 0.0  # a scenario with all ties
    np.random.seed(L.BOOT_SEED)
    pt_r, ci_r = rly.get_interval_estimates(
        {"x_over_y": (xa, ya)},
        lambda a, b: np.array([metrics.probability_of_improvement(a, b)]),
        reps=L.BOOT_REPS, random_state=np.random.RandomState(L.BOOT_SEED),
    )
    pt_i, ci_i = rly.get_interval_estimates(
        {"x": xa}, lambda a: np.array([metrics.aggregate_iqm(a)]),
        reps=L.BOOT_REPS, random_state=np.random.RandomState(L.BOOT_SEED),
    )
    rows = [
        ("PoI", L.boot_prob_improvement(xa, ya), float(pt_r["x_over_y"][0]),
         ci_r["x_over_y"][:, 0]),
        ("IQM", L.boot_iqm(xa), float(pt_i["x"][0]), ci_i["x"][:, 0]),
    ]
    for name, (pt, lo, hi), rpt, (rlo, rhi) in rows:
        print(f"{name}: ours {pt:.6f} [{lo:.4f}, {hi:.4f}]  rliable {rpt:.6f} "
              f"[{rlo:.4f}, {rhi:.4f}]")
        if abs(pt - rpt) > POINT_TOL:
            problems.append(f"{name} point estimate disagrees with rliable (tol {POINT_TOL})")
        if abs(lo - rlo) > CI_TOL or abs(hi - rhi) > CI_TOL:
            problems.append(f"{name} interval disagrees with rliable (tol {CI_TOL})")

    # Results schema round trip.
    good = {
        "method": "ippo", "scenario": "3m", "training_seed": 0, "evaluation_key": 10000,
        "win_rate": 0.5, "episodes": 1024, "crash_nan_flag": "ok", "wallclock_s": 1.0,
        "train_win_rate_last": 0.4, "jax_version": "x", "jaxlib_version": "x",
        "jaxmarl_version": "x", "flax_version": "x", "commit": "x",
    }
    if L.validate_row(good):
        problems.append(f"a good row was rejected: {L.validate_row(good)}")
    if not L.validate_row({**good, "evaluation_key": 10001}):
        problems.append("a row with a wrong evaluation key was accepted")

    # Freeze gate and vendor state, reported (the gate itself is unit tested).
    v = L.check_vendor(VENDOR)
    print("vendor check:", "OK" if not v else "; ".join(v))
    problems += [f"vendor: {m}" for m in v]
    fp = L.freeze_problems(PREREG.read_text(encoding="utf-8"), VENDOR, PILOT_FILE)
    print(f"freeze gate today: {len(fp)} reasons to refuse --full (expected while a draft)")

    if problems:
        for m in problems:
            print("FAIL:", m)
        return refuse("--quick checks failed.", 1)
    print("quick: all checks passed")
    return 0


# ---------------------------------------------------------------- one run (jax inside)

def versions() -> dict:
    def v(name):
        try:
            return md.version(name)
        except md.PackageNotFoundError:
            return "absent"
    return {"jax_version": v("jax"), "jaxlib_version": v("jaxlib"),
            "jaxmarl_version": v("jaxmarl"), "flax_version": v("flax")}


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


class _WandbStub:
    """Replaces the trainer's `wandb` so training-time win rates are captured, not sent."""

    def __init__(self):
        self.win_rates = []

    def log(self, d):
        self.win_rates.append(float(d["win_rate"]))


def load_trainer(method: str):
    """Import the edited trainer by path; returns (module, base config dict, wandb stub)."""
    import wandb
    from omegaconf import OmegaConf

    wandb.init(mode="disabled")
    py, yaml = TRAINERS[method]
    spec = importlib.util.spec_from_file_location(f"b0_{method}_trainer", VENDOR / py)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    stub = _WandbStub()
    mod.wandb = stub
    os.environ.setdefault("WANDB_ENTITY", "")
    cfg = OmegaConf.to_container(OmegaConf.load(VENDOR / yaml), resolve=True)
    return mod, cfg, stub


def run_one(method: str, scenario: str, seed: int, eval_key: int, episodes: int,
            overrides: dict | None = None, random_control: bool = False) -> dict:
    """Train (unless random_control) and evaluate one run. Returns a results row (no crash
    handling here). Training uses PRNGKey(seed); evaluation PRNGKey(eval_key)."""
    import jax
    import jax.numpy as jnp
    import numpy as np

    mod, cfg, stub = load_trainer(method if not random_control else "ippo")
    if scenario not in L.SCENARIOS:
        raise ValueError(f"scenario {scenario!r} is not registered")
    from jaxmarl.environments.smax import map_name_to_scenario
    map_name_to_scenario(scenario)  # raises if the installed jaxmarl lacks it (gate 10)
    cfg["MAP_NAME"], cfg["SEED"], cfg["WANDB_MODE"] = scenario, seed, "disabled"
    if "NUM_SEEDS" in cfg:
        cfg["NUM_SEEDS"] = 1
    cfg.update(overrides or {})
    t0 = time.time()
    flag, params = "ok", None
    if not random_control:
        out = jax.jit(mod.make_train(copy.deepcopy(cfg)))(jax.random.PRNGKey(seed))
        params = out["final_params"]
        jax.block_until_ready(params)
        if not all(bool(jnp.all(jnp.isfinite(leaf))) for leaf in jax.tree.leaves(params)):
            flag = "nan"
    win = 0.0
    n_eps = 0
    if flag == "ok":
        ev = mod.make_evaluate(copy.deepcopy(cfg), episodes, random_policy=random_control)
        res = jax.jit(ev)(params, jax.random.PRNGKey(eval_key))
        win, n_eps = float(res["win_rate"]), int(res["episodes"])
        if n_eps != episodes or not np.isfinite(win):
            flag, win = "crash", 0.0
    return {
        "method": L.CONTROL_METHOD if random_control else method, "scenario": scenario,
        "training_seed": -1 if random_control else seed, "evaluation_key": eval_key,
        "win_rate": win, "episodes": n_eps, "crash_nan_flag": flag,
        "wallclock_s": round(time.time() - t0, 2),
        "train_win_rate_last": stub.win_rates[-1] if stub.win_rates else "",
        **versions(), "commit": git_commit(), "_params": params,
    }


def run_with_restarts(**kw) -> dict:
    """A crash restarts the run with the same seed (logged in _evidence/); no run is dropped."""
    for attempt in range(MAX_RESTARTS + 1):
        try:
            return run_one(**kw)
        except Exception:
            EVIDENCE.mkdir(exist_ok=True)
            with RESTART_LOG.open("a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} attempt {attempt} "
                        f"{kw['method']} {kw['scenario']} seed {kw['seed']}\n"
                        f"{traceback.format_exc()}\n")
    return {
        "method": L.CONTROL_METHOD if kw.get("random_control") else kw["method"],
        "scenario": kw["scenario"], "training_seed": kw["seed"],
        "evaluation_key": kw["eval_key"], "win_rate": 0.0, "episodes": 0,
        "crash_nan_flag": "crash", "wallclock_s": 0, "train_win_rate_last": "",
        **versions(), "commit": git_commit(), "_params": None,
    }


def append_row(row: dict) -> None:
    row = {k: v for k, v in row.items() if k in L.RESULT_COLUMNS}
    bad = L.validate_row(row)
    if bad:
        raise ValueError(f"invalid row {row}: {bad}")
    new = not RESULTS_CSV.exists()
    with RESULTS_CSV.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=L.RESULT_COLUMNS)
        if new:
            w.writeheader()
        w.writerow(row)


def read_rows() -> list[dict]:
    if not RESULTS_CSV.exists():
        return []
    with RESULTS_CSV.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------- modes

def gpu_gate(args) -> str | None:
    if not args.gpu_free_confirmed:
        return ("the GPU is only used when Owen says it is free; pass --gpu-free-confirmed "
                "after he has said so.")
    if args.mem_fraction is None or not 0.0 < args.mem_fraction <= 1.0:
        return "pass --mem-fraction F (0 < F <= 1); the registered value is set at freeze."
    return None


def set_gpu_env(args) -> None:
    os.environ["XLA_PYTHON_CLIENT_PREALLOCATE"] = "false"
    os.environ["XLA_PYTHON_CLIENT_MEM_FRACTION"] = str(args.mem_fraction)


def pilot(args) -> int:
    msg = gpu_gate(args)
    if msg:
        return refuse(msg)
    bad = L.check_vendor(VENDOR)
    if bad:
        return refuse("; ".join(bad))
    set_gpu_env(args)
    EVIDENCE.mkdir(exist_ok=True)
    lines, rows = [], []
    for r in L.pilot_plan():
        row = run_with_restarts(method=r["method"], scenario=r["scenario"], seed=r["training_seed"],
                                eval_key=r["evaluation_key"], episodes=L.EVAL_EPISODES)
        rows.append((r["role"], row))
        lines.append(f"{r['role']} {row['method']} {row['scenario']} seed {row['training_seed']} "
                     f"key {row['evaluation_key']} win_rate {row['win_rate']:.4f} "
                     f"flag {row['crash_nan_flag']} wallclock_s {row['wallclock_s']} "
                     f"commit {row['commit']} {row['jax_version']} {row['jaxmarl_version']}")
    import jax
    import numpy as np
    first, repeat = rows[0][1], rows[-1][1]
    if first["_params"] is not None and repeat["_params"] is not None:
        diffs = [float(np.max(np.abs(a - b))) for a, b in zip(
            jax.tree.leaves(first["_params"]), jax.tree.leaves(repeat["_params"]))]
        exact = max(diffs) == 0.0 and first["win_rate"] == repeat["win_rate"]
        lines.append(f"C3 max abs parameter difference {max(diffs):.3e}; win rates "
                     f"{first['win_rate']:.4f} vs {repeat['win_rate']:.4f}; "
                     f"{'repeats exactly' if exact else 'repeats only approximately'}")
    PILOT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


def full(args) -> int:
    problems = L.freeze_problems(PREREG.read_text(encoding="utf-8"), VENDOR, PILOT_FILE)
    if problems:
        return refuse("; ".join(problems) + ". Nothing played.")
    msg = gpu_gate(args)
    if msg:
        return refuse(msg)
    set_gpu_env(args)
    done = {L.row_id(r) for r in read_rows()}
    for r in L.c1_plan():
        if (r["method"], r["scenario"], -1) not in done:
            row = run_with_restarts(method="ippo", scenario=r["scenario"], seed=-1,
                                    eval_key=r["evaluation_key"], episodes=L.EVAL_EPISODES,
                                    random_control=True)
            append_row(row)
    for r in L.run_plan():
        if (r["method"], r["scenario"], r["training_seed"]) in done:
            continue
        row = run_with_restarts(method=r["method"], scenario=r["scenario"],
                                seed=r["training_seed"], eval_key=r["evaluation_key"],
                                episodes=L.EVAL_EPISODES)
        append_row(row)
        print(f"run {r['run_index'] + 1}/280 {r['method']} {r['scenario']} "
              f"seed {r['training_seed']} win_rate {row['win_rate']:.4f} {row['crash_nan_flag']}")
    print(L.summarise(read_rows()))  # the first look at results, after the last run
    return 0


def cpu_smoke(args) -> int:
    if os.environ.get("JAX_PLATFORMS") != "cpu":
        return refuse("--cpu-smoke needs JAX_PLATFORMS=cpu; not touching the GPU.")
    import jax
    if jax.default_backend() != "cpu":
        return refuse(f"jax backend is {jax.default_backend()}, not cpu.")
    print("backend:", jax.default_backend(), jax.devices())
    over = {"NUM_ENVS": 4, "NUM_STEPS": 32, "TOTAL_TIMESTEPS": 4 * 32 * 2}
    for method in L.METHODS:
        row = run_one(method, "3m", seed=1000, eval_key=args.smoke_key,
                      episodes=args.smoke_episodes, overrides=over)
        row.pop("_params")
        print("SMOKE", method, row)
    row = run_one("ippo", "3m", seed=-1, eval_key=args.smoke_key, episodes=args.smoke_episodes,
                  overrides=over, random_control=True)
    row.pop("_params")
    print("SMOKE random", row)
    print("(smoke only: tiny budget, not a result, nothing written to the results file)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--quick", action="store_true")
    g.add_argument("--pilot", action="store_true")
    g.add_argument("--full", action="store_true")
    g.add_argument("--cpu-smoke", action="store_true")
    ap.add_argument("--gpu-free-confirmed", action="store_true")
    ap.add_argument("--mem-fraction", type=float, default=None)
    ap.add_argument("--smoke-episodes", type=int, default=8)
    ap.add_argument("--smoke-key", type=int, default=999999)  # outside every registered range
    args = ap.parse_args(argv)
    if args.quick:
        return quick()
    if args.pilot:
        return pilot(args)
    if args.full:
        return full(args)
    return cpu_smoke(args)


if __name__ == "__main__":
    sys.exit(main())
