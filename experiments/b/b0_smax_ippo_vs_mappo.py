"""B0 harness: IPPO vs MAPPO on the 14 SMAX scenarios (JaxMARL reference configs, unchanged).

Spec: experiments/b/b0_smax_ippo_vs_mappo.md (the pre-registration). Modes:
  --quick      offline checks (C2): run plan, key separation, bootstrap against rliable, results
               schema, freeze-gate self test. No GPU. Run it in the WSL venv (needs rliable).
  --pilot      P0 and C3 (2s3z, seeds 100 and 101, full budget), then M0 (memory probe on the
               two largest scenarios). Refuses unless the GPU is confirmed free by Owen
               (--gpu-free-confirmed), a memory fraction is given, and
               _evidence/b0_hook_validation.txt passes at the same code.
  --full       C1 (14 random evaluations) first, then the 280 registered runs. Refuses unless
               frozen, vendored trainers verified, pilot and hook-validation evidence ok, git
               state clean, the results file valid, no planned run aborted on three starts of
               this freeze, every ABORT line of the restart log readable, and
               the GPU is confirmed free. Prints run index and flag only; at the end writes
               _evidence/b0_summary.json. Any exception a run raises aborts the batch (no row);
               only a failed precondition check (scenario, backend) is not counted as an abort.
  --registration-hash  print the sha256 of the registered text (for the freeze step) and exit.
  --env-hash   print the environment hash (for the freeze step; run in the WSL venv) and exit.
               --full refuses unless the live hash equals the frozen one.
  --hook-validate  CPU-only known-positive check of the evaluation hook (scripted policy).
  --cpu-smoke  tiny CPU-only end to end check of the edited trainers (not a result). Refuses
               unless JAX_PLATFORMS=cpu.
Every CPU evidence writer (--quick, --cpu-smoke, --hook-validate) prints its commit on line 1.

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
C4_DIR = EVIDENCE / "c4"
VENDOR = ROOT / L.VENDOR_REL
TRAINERS = {
    "ippo": ("ippo_rnn_smax.py", "ippo_rnn_smax.orig.yaml"),
    "mappo": ("mappo_rnn_smax.py", "mappo_homogenous_rnn_smax.orig.yaml"),
}
MAX_RESTARTS = L.MAX_RESTARTS  # registered: a crash restarts that run, at most twice
# Tolerances for the rliable cross-check (C2). Points are deterministic; CIs are Monte Carlo.
POINT_TOL = 1e-9
CI_TOL = 0.003


def refuse(msg: str, code: int = 2) -> int:
    print(f"ABSTAIN: {msg}")
    return code


# ---------------------------------------------------------------- --quick

def quick() -> int:
    import numpy as np

    print(f"quick, commit {commit_label()}")
    problems = []
    problems += L.check_key_separation()
    plan = L.run_plan()
    if [r["method"] for r in plan[:140]] != ["ippo"] * 140 or plan[140]["method"] != "mappo":
        problems.append("plan order is not all IPPO then all MAPPO")
    if [r["scenario"] for r in plan[:140:10]] != list(L.SCENARIOS):
        problems.append("scenario order differs from the registration")
    if len(L.c1_plan()) != 14 or len(L.pilot_plan()) != 5 or len(L.m0_plan()) != 4:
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
        "win_rate": 0.5, "episodes": 1024, "wins": 512, "losses": 400, "draws": 12,
        "timeouts": 100, "mean_episode_length": 40.0, "crash_nan_flag": "ok", "restarts": 0,
        "wallclock_s": 1.0,
        "train_win_rate_last": 0.4, "backend": "gpu", "device_name": "x", "driver": "x",
        "mem_fraction": "0.5", "jax_version": "x", "jaxlib_version": "x",
        "jaxmarl_version": "x", "flax_version": "x", "optax_version": "x",
        "distrax_version": "x", "numpy_version": "x", "trainer_sha256": "x",
        "config_sha256": "x", "commit": "a" * 40, "head_commit": "b" * 40,
    }
    if set(good) != set(L.RESULT_COLUMNS):
        problems.append("the synthetic row does not have exactly the result columns")
    if L.validate_row(good):
        problems.append(f"a good row was rejected: {L.validate_row(good)}")
    if not L.validate_row({**good, "evaluation_key": 10001}):
        problems.append("a row with a wrong evaluation key was accepted")
    if not L.validate_row({**good, "restarts": 3}) or not L.validate_row({**good, "restarts": ""}):
        problems.append("a row with restarts outside 0..2 was accepted")
    if not L.validate_row({**good, "head_commit": ""}) \
            or not L.validate_row({**good, "head_commit": None}):
        problems.append("a row without a head commit was accepted")
    if not L.validate_row({**good, "commit": "x"}):
        problems.append("a row with a commit that is not 40 hex was accepted")
    reps = [L.repeat_verdict(0.0, True), L.repeat_verdict(1e-6, True), L.repeat_verdict(None, True)]
    if reps != ["exactly", "approximately", "not_compared"]:
        problems.append(f"C3 repeat verdicts wrong: {reps}")
    if L.env_hash([("A_b", "1")]) != L.env_hash([("a-b", "1")]) \
            or L.env_hash([("a", "1")]) == L.env_hash([("a", "2")]):
        problems.append("environment hash normalisation or sensitivity is wrong")

    # Freeze gate and vendor state, reported (the gate itself is unit tested).
    v = L.check_vendor(VENDOR)
    print("vendor check:", "OK" if not v else "; ".join(v))
    problems += [f"vendor: {m}" for m in v]
    fp = L.freeze_problems(PREREG.read_text(encoding="utf-8"), VENDOR, PILOT_FILE,
                           hook_file=hook_file(), same_code=same_code)
    print(f"freeze gate today: {len(fp)} reasons to refuse --full (expected while a draft)")

    if problems:
        for m in problems:
            print("FAIL:", m)
        return refuse("--quick checks failed.", 1)
    print("quick: all checks passed")
    return 0


# ---------------------------------------------------------------- one run (jax inside)

class EnvironmentAbort(Exception):
    """Aborts the batch (gate 10), never a row. Raised in two places, told apart by where and by
    type, never by message text. (1) run_one's own precondition checks (a missing scenario, a
    non-GPU backend): run_with_restarts logs a PRECONDITION line, makes the message name the
    run, sets `kind` to `precondition` and re-raises the same exception; it is not counted
    toward L.ABORT_LIMIT. (2) run_with_restarts raises a new one for every other exception a run
    raises, logged as a counted ABORT line, with `kind` the evidence label (L.abort_kind). `run`
    is the run it names."""

    kind = None
    run = None


def versions() -> dict:
    def v(name):
        try:
            return md.version(name)
        except md.PackageNotFoundError:
            return "absent"
    return {"jax_version": v("jax"), "jaxlib_version": v("jaxlib"),
            "jaxmarl_version": v("jaxmarl"), "flax_version": v("flax"),
            "optax_version": v("optax"), "distrax_version": v("distrax"),
            "numpy_version": v("numpy")}


def live_env_hash() -> str:
    """Environment hash of the interpreter this process runs in (see L.env_hash)."""
    pairs = [(d.metadata["Name"], d.version) for d in md.distributions()
             if d.metadata["Name"]]
    return L.env_hash(pairs)


def driver_version() -> str:
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, check=True, timeout=30).stdout.strip()
        return out.splitlines()[0] if out else "unknown"
    except Exception:
        return "unknown"


def backend_info(require_gpu: bool) -> dict:
    """Backend, device and driver for each row. Aborts the batch unless the backend is gpu."""
    import jax
    backend = jax.default_backend()
    if require_gpu and backend != "gpu":
        raise EnvironmentAbort(f"jax backend is {backend!r}, not 'gpu'; refusing to run")
    return {"backend": backend, "device_name": str(jax.devices()[0].device_kind).replace(",", ";"),
            "driver": driver_version() if backend == "gpu" else "n/a",
            "mem_fraction": os.environ.get("XLA_PYTHON_CLIENT_MEM_FRACTION", "unset")}


def git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def git_lines(*args) -> list[str]:
    out = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return [x for x in out.stdout.splitlines() if x]


def tree_dirty() -> bool:
    """True when experiments/b has uncommitted changes (the results file and _evidence/ aside),
    or when git cannot say."""
    try:
        return bool(L.dirty_problems(git_lines("status", "--porcelain", "--", "experiments/b")))
    except Exception:
        return True


def commit_label() -> str:
    """The commit an evidence line names: the bare sha, or the sha marked DIRTY."""
    sha = git_commit()
    if tree_dirty():
        return f"{sha} (DIRTY: uncommitted changes under experiments/b)"
    return sha


def evidence_gate_problems() -> list[str]:
    """Why a gate-bearing evidence file (--hook-validate) may not be written: the code it would
    certify must be the committed code (clean tree under experiments/b, HEAD a 40-hex commit)
    and the vendored files must match their pinned hashes."""
    return code_problems(git_commit()) + L.check_vendor(VENDOR)


def code_problems(commit: str, check_dirty: bool = True) -> list[str]:
    """Git-state problems for a registered or pilot commit (see L.tree_problems)."""
    head = git_commit()
    if L.HEX40.match(commit or "") is None:
        return L.tree_problems(commit, head, False, [])
    try:
        anc = subprocess.run(["git", "merge-base", "--is-ancestor", commit, head], cwd=ROOT,
                             capture_output=True).returncode == 0
        changed = git_lines("diff", "--name-only", commit, head, "--") if anc else []
        bad = L.tree_problems(commit, head, anc, changed)
        if check_dirty:
            bad += L.dirty_problems(git_lines("status", "--porcelain", "--", "experiments/b"))
    except Exception as exc:
        return [f"git check failed: {exc}"]
    return bad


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


def evaluate_episodes(mod, cfg, params, episodes, eval_key, random_control=False,
                      policy_fn=None) -> dict:
    """Run the hook; returns counts, per-episode end states (numpy) and a consistency verdict."""
    import jax
    import numpy as np

    ev = mod.make_evaluate(copy.deepcopy(cfg), episodes, random_policy=random_control,
                           policy_fn=policy_fn)
    res = {k: np.asarray(v) for k, v in jax.jit(ev)(params, jax.random.PRNGKey(eval_key)).items()}
    out = {
        "win_rate": float(res["win_rate"]), "episodes": int(res["episodes"]),
        "wins": int(res["wins"]), "wins_state": int(res["wins_state"]),
        "losses": int(res["losses"]), "draws": int(res["draws"]),
        "timeouts": int(res["timeouts"]), "mean_episode_length": float(res["mean_episode_length"]),
        "episode_arrays": {k: res[k] for k in res if k.startswith("ep_")},
    }
    state = L.outcome_counts(res["ep_allies_alive"], res["ep_enemies_alive"], res["ep_finished"])
    out["consistent"] = (out["wins"] == out["wins_state"] == state["wins"]
                         and out["wins"] + out["losses"] + out["draws"] + out["timeouts"]
                         == out["episodes"])
    return out


def run_one(method: str, scenario: str, seed: int, eval_key: int, episodes: int,
            overrides: dict | None = None, random_control: bool = False,
            require_gpu: bool = True, commit: str | None = None,
            budget_updates: int | None = None) -> dict:
    """Train (unless random_control) and evaluate one run. Returns a results row (no crash
    handling here). Training uses PRNGKey(seed); evaluation PRNGKey(eval_key). Whatever this
    raises aborts the batch in run_with_restarts (never a crash row): an EnvironmentAbort from
    its own precondition checks uncounted, anything else counted. `budget_updates` (the M0
    probe) sets TOTAL_TIMESTEPS to that many updates at the registered NUM_ENVS and NUM_STEPS."""
    import jax
    import jax.numpy as jnp

    if scenario not in L.SCENARIOS:
        raise EnvironmentAbort(f"scenario {scenario!r} is not registered")
    info = backend_info(require_gpu)
    base = method if not random_control else "ippo"
    mod, cfg, stub = load_trainer(base)
    try:
        from jaxmarl.environments.smax import map_name_to_scenario
        map_name_to_scenario(scenario)  # raises if the installed jaxmarl lacks it (gate 10)
    except Exception as exc:
        raise EnvironmentAbort(f"scenario {scenario!r} unavailable in jaxmarl: {exc}") from exc
    cfg["MAP_NAME"], cfg["SEED"], cfg["WANDB_MODE"] = scenario, seed, "disabled"
    if "NUM_SEEDS" in cfg:
        cfg["NUM_SEEDS"] = 1
    cfg.update(overrides or {})
    if budget_updates:
        cfg["TOTAL_TIMESTEPS"] = L.m0_total_timesteps(cfg["NUM_ENVS"], cfg["NUM_STEPS"],
                                                      budget_updates)
    t0 = time.time()
    flag, params = "ok", None
    if not random_control:
        out = jax.jit(mod.make_train(copy.deepcopy(cfg)))(jax.random.PRNGKey(seed))
        params = out["final_params"]
        jax.block_until_ready(params)
        if not all(bool(jnp.all(jnp.isfinite(leaf))) for leaf in jax.tree.leaves(params)):
            flag = "nan"  # any non-finite leaf, NaN or infinity
    t_eval = time.time()
    res = {"win_rate": 0.0, "episodes": 0, "wins": 0, "losses": 0, "draws": 0, "timeouts": 0,
           "mean_episode_length": 0.0, "episode_arrays": None}
    if flag == "ok":
        res = evaluate_episodes(mod, cfg, params, episodes, eval_key, random_control)
        if res["episodes"] != episodes or not res["consistent"]:
            flag = "crash"  # hook count disagrees with the end-state count: fail closed
        elif res["win_rate"] != res["win_rate"]:
            flag = "crash"
    if flag != "ok":
        res.update(win_rate=0.0, wins=0, losses=0, draws=0, timeouts=0, mean_episode_length=0.0,
                   episodes=0, episode_arrays=None)
    tsha, csha = L.file_hashes(VENDOR, base)
    return {
        "method": L.CONTROL_METHOD if random_control else method, "scenario": scenario,
        "training_seed": -1 if random_control else seed, "evaluation_key": eval_key,
        "win_rate": res["win_rate"], "episodes": res["episodes"],
        **{k: res[k] for k in L.COUNT_COLUMNS}, "mean_episode_length": res["mean_episode_length"],
        "crash_nan_flag": flag, "wallclock_s": round(time.time() - t0, 2),
        "train_win_rate_last": stub.win_rates[-1] if stub.win_rates else "",
        **info, **versions(), "trainer_sha256": tsha, "config_sha256": csha,
        "commit": commit or git_commit(), "head_commit": git_commit(), "_params": params,
        "_eval_s": round(time.time() - t_eval, 2), "_episodes": res["episode_arrays"],
    }


def _log_restart(kw: dict, attempt: int, what: str) -> None:
    EVIDENCE.mkdir(exist_ok=True)
    with RESTART_LOG.open("a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} attempt {attempt} "
                f"{kw['method']} {kw['scenario']} seed {kw['seed']} {what}\n")


def restart_log_text() -> str:
    return RESTART_LOG.read_text(encoding="utf-8") if RESTART_LOG.is_file() else ""


def _run_ident(kw: dict) -> tuple:
    """(method, scenario, seed, key) as the results row and the restart log name the run."""
    method = L.CONTROL_METHOD if kw.get("random_control") else kw["method"]
    return (method, kw["scenario"], str(kw["seed"]), str(kw["eval_key"]))


def _precondition(kw: dict, attempt: int, exc: EnvironmentAbort) -> None:
    """One of run_one's own precondition checks failed (a missing scenario, a backend that is
    not the GPU), so nothing was trained or evaluated. Log one PRECONDITION line, which
    L.abort_counts never counts, and make the same exception name the run."""
    run = _run_ident(kw)
    text = str(exc)[:300]
    _log_restart(kw, attempt, f"precondition failed\n{L.precondition_line(*run, text)}")
    exc.args = (f"run {run[0]} {run[1]} seed {run[2]} (evaluation key {run[3]}) was not "
                f"executed, a precondition failed: {text}",)
    exc.kind, exc.run = "precondition", run


def _abort(kw: dict, attempt: int, exc: Exception) -> EnvironmentAbort:
    """Log the exception a run raised as one ABORT line (counted across the starts of its
    freeze, see L.abort_limit_problems) plus its traceback, and return the EnvironmentAbort that
    ends the batch. The line records the commit the run was given: the freeze commit in --full,
    the pilot's commit in --pilot. Without one the line says so and --full refuses on it (fail
    closed). Call it while the exception is being handled."""
    run = _run_ident(kw)
    kind = L.abort_kind(exc)
    text = f"{type(exc).__name__}: {exc}"[:300]
    line = L.abort_line(kw.get("commit"), *run, kind, text)
    _log_restart(kw, attempt, f"aborted\n{line}\n{traceback.format_exc()}")
    out = EnvironmentAbort(f"run {run[0]} {run[1]} seed {run[2]} (evaluation key {run[3]}) "
                           f"raised {text}")
    out.kind, out.run = kind, run
    return out


def run_with_restarts(**kw) -> dict:
    """Any exception a run raises, whatever its type or text, aborts the batch: it is never
    restarted here, never becomes a row and is never scored; the run is repeated when the batch
    is resumed. An EnvironmentAbort from run_one's own precondition checks (a missing scenario,
    a backend that is not the GPU) is logged in _evidence/ as a PRECONDITION line and re-raised
    as it is, naming the run; it is not counted. Every other exception is logged as an ABORT
    line naming the run and its freeze commit, counted toward L.ABORT_LIMIT for that freeze,
    and re-raised as EnvironmentAbort. The two are told apart by where the exception is raised
    and its type, never by its text.
    A crash is a run that returned a row whose flag is not ok (non-finite final parameters, NaN
    or infinity; an inconsistent hook count; a NaN evaluation win rate): it restarts with the
    same seed (logged in _evidence/), at most MAX_RESTARTS times, and after the last attempt its
    last row is kept (flag nan or crash, scored 0 automatically, restarts MAX_RESTARTS). No run
    is dropped."""
    for attempt in range(MAX_RESTARTS + 1):
        try:
            row = {**run_one(**kw), "restarts": attempt}
        except EnvironmentAbort as exc:
            _precondition(kw, attempt, exc)
            raise
        except Exception as exc:
            raise _abort(kw, attempt, exc) from exc
        if row["crash_nan_flag"] == "ok":
            return row
        _log_restart(kw, attempt, f"flag {row['crash_nan_flag']}")
    return row  # the last attempt's row: restarts is MAX_RESTARTS


def write_c4(row: dict) -> None:
    """Per-episode end states for the C4 scenarios, one sidecar file per run."""
    arr = row.get("_episodes")
    if row["scenario"] not in L.C4_SCENARIOS or arr is None:
        return
    C4_DIR.mkdir(parents=True, exist_ok=True)
    name = L.c4_sidecar_name(row["method"], row["scenario"], row["training_seed"],
                             row["evaluation_key"])
    (C4_DIR / name).write_text(L.c4_csv(
        arr["ep_allies_alive"], arr["ep_enemies_alive"], arr["ep_length"],
        arr["ep_ally_wall_dead"], arr["ep_enemy_wall_dead"]), encoding="utf-8")


def append_row(row: dict) -> None:
    write_c4(row)
    row = {k: v for k, v in row.items() if k in L.RESULT_COLUMNS}
    bad = L.validate_row(row)
    if bad:
        raise ValueError(f"invalid row {row}: {bad}")
    new = not RESULTS_CSV.exists() or RESULTS_CSV.stat().st_size == 0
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
        return ("pass --mem-fraction F (0 < F <= 1); it limits memory, not results, and the "
                "value used is recorded in every row.")
    return None


def set_gpu_env(args) -> None:
    os.environ["XLA_PYTHON_CLIENT_PREALLOCATE"] = "false"
    os.environ["XLA_PYTHON_CLIENT_MEM_FRACTION"] = str(args.mem_fraction)


def hook_file() -> Path:
    return EVIDENCE / L.HOOK_VALIDATION_NAME


def same_code(commit: str) -> bool:
    """True when experiments/b code is unchanged between `commit` and HEAD (documents, the
    results file and _evidence/ may differ)."""
    return not code_problems(commit, check_dirty=False)


def hook_gate_problems() -> list[str]:
    """Why the hook-validation evidence does not pass at this code state (empty = passes)."""
    p = hook_file()
    if not p.is_file():
        return ["hook validation evidence does not exist (run --hook-validate on CPU first)"]
    return L.hook_validation_problems(p.read_text(encoding="utf-8"), same_code)


def keep_previous_pilot() -> Path | None:
    """Move an existing pilot file aside to the first free _evidence/b0_pilot_prev_<n>.txt, so
    that every pilot attempt is kept and an aborted attempt cannot leave an older passing file
    in place for the freeze gate to accept."""
    if not PILOT_FILE.exists():
        return None
    n = 1
    while (EVIDENCE / f"b0_pilot_prev_{n}.txt").exists():
        n += 1
    dest = EVIDENCE / f"b0_pilot_prev_{n}.txt"
    PILOT_FILE.replace(dest)
    print(f"previous pilot evidence moved to {dest.name}")
    return dest


def pilot(args) -> int:
    msg = gpu_gate(args)
    if msg:
        return refuse(msg)
    bad = L.check_vendor(VENDOR) + code_problems(git_commit()) + hook_gate_problems()
    if bad:
        return refuse("; ".join(bad))
    set_gpu_env(args)
    EVIDENCE.mkdir(exist_ok=True)
    keep_previous_pilot()
    head = git_commit()
    lines, rows, hook_bad = [], [], []
    for r in L.pilot_plan():
        try:
            row = run_with_restarts(
                method=r["method"], scenario=r["scenario"], seed=r["training_seed"],
                eval_key=r["evaluation_key"], episodes=L.EVAL_EPISODES, commit=head)
        except EnvironmentAbort as exc:
            # Any exception a run raised (a missing dependency and a resource error included):
            # record it, so the lines collected so far are not lost.
            kind = L.abort_kind(exc)
            lines.append(f"ABORT role={r['role']} method={r['method']} scenario={r['scenario']} "
                         f"seed={r['training_seed']} reason={kind}")
            PILOT_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
            print("\n".join(lines))
            print(f"PILOT ABORTED in {r['role']} ({kind}): {exc}. The evidence was "
                  "written with an ABORT line and fails the freeze gate; the previous pilot "
                  "file, if any, is kept under its prev name.")
            return 1
        flag = row["crash_nan_flag"]
        why = L.hook_problem(row["win_rate"], row["train_win_rate_last"]) if flag == "ok" else None
        if why and r["role"] == "P0":
            flag = "hook_mismatch"
            hook_bad.append(f"{row['method']} seed {row['training_seed']}: {why}")
        rows.append((r["role"], row))
        lines.append(L.pilot_line(
            r["role"], method=row["method"], scenario=row["scenario"],
            seed=row["training_seed"], key=row["evaluation_key"], win_rate=f"{row['win_rate']:.4f}",
            train_win_rate_last=row["train_win_rate_last"], wins=row["wins"],
            losses=row["losses"], draws=row["draws"], timeouts=row["timeouts"],
            mean_episode_length=f"{row['mean_episode_length']:.2f}", flag=flag,
            wallclock_s=row["wallclock_s"], eval_s=row["_eval_s"], backend=row["backend"],
            device_name=row["device_name"].replace(" ", "_"), driver=row["driver"],
            mem_fraction=row["mem_fraction"], commit=row["commit"]))
    import jax
    import numpy as np
    first, repeat = rows[0][1], rows[-1][1]
    max_diff = None
    if first["_params"] is not None and repeat["_params"] is not None:
        diffs = [float(np.max(np.abs(a - b))) for a, b in zip(
            jax.tree.leaves(first["_params"]), jax.tree.leaves(repeat["_params"]))]
        max_diff = max(diffs) if diffs else None
    verdict = L.repeat_verdict(max_diff, first["win_rate"] == repeat["win_rate"])
    if max_diff is not None:
        lines[-1] += f" c3_max_abs_param_diff={max_diff:.3e}"
    lines[-1] += f" repeats={verdict}"  # always written; pilot_problems refuses not_compared
    # M0, the memory probe: the registered config except a budget of two updates, on the largest
    # scenarios, at the command-line memory fraction. No win rate is kept (it is not a result).
    m0_bad = []
    for r in L.m0_plan():
        ident = dict(method=r["method"], scenario=r["scenario"], seed=r["training_seed"],
                     key=r["evaluation_key"])
        try:
            row = run_with_restarts(**{
                "method": r["method"], "scenario": r["scenario"], "seed": r["training_seed"],
                "eval_key": r["evaluation_key"], "episodes": L.M0_EPISODES,
                "budget_updates": L.M0_UPDATES, "commit": head})
        except EnvironmentAbort as exc:
            kind = L.abort_kind(exc)
            lines.append(L.pilot_line(
                "M0", **ident, flag=kind,
                mem_fraction=os.environ.get("XLA_PYTHON_CLIENT_MEM_FRACTION", "unset"),
                commit=head))
            m0_bad.append(f"{r['method']} {r['scenario']}: {kind}: {exc}")
            break
        lines.append(L.pilot_line(
            "M0", **ident, flag=row["crash_nan_flag"], wallclock_s=row["wallclock_s"],
            backend=row["backend"], driver=row["driver"], mem_fraction=row["mem_fraction"],
            commit=row["commit"]))
        if row["crash_nan_flag"] != "ok":
            m0_bad.append(f"{r['method']} {r['scenario']}: flag {row['crash_nan_flag']}")
    p0 = [rw for role, rw in rows if role == "P0" and rw["crash_nan_flag"] == "ok"]
    if p0:
        est = L.batch_estimate([rw["wallclock_s"] for rw in p0], [rw["_eval_s"] for rw in p0])
        lines.append(f"ESTIMATE per_run_s={est['per_run_s']:.1f} per_c1_s={est['per_c1_s']:.1f} "
                     f"runs={L.TOTAL_RUNS}+{len(L.SCENARIOS)}_C1 total_s={est['total_s']:.0f} "
                     f"total_h={est['total_h']:.2f} note=2s3z_based_lower_end")
    lines.append("VERSIONS " + " ".join(f"{k}={v}" for k, v in versions().items()))
    ts = {m: L.file_hashes(VENDOR, m) for m in L.METHODS}
    lines.append("HASHES " + " ".join(
        f"{m}_trainer={t} {m}_config={c}" for m, (t, c) in ts.items()))
    text = "\n".join(lines) + "\n"
    PILOT_FILE.write_text(text, encoding="utf-8")
    print(text, end="")
    status = 0
    if m0_bad:
        print("MEMORY PROBE (M0) FAILED, pick a larger --mem-fraction or a smaller footprint "
              "before the freeze: " + "; ".join(m0_bad))
        status = 1
    if hook_bad:
        print("HOOK CHECK FAILED (P0 fails closed): " + "; ".join(hook_bad))
        status = 1
    # The freeze gate will read this file with the same validator: say so now, not at --full.
    bad = L.pilot_problems(text)
    if bad:
        print("PILOT FAILED (this evidence would not pass the freeze gate): " + "; ".join(bad))
        status = 1
    return status


def read_c4_files(expected) -> tuple[dict, list, dict]:
    """(texts, names on disk, read errors). Only the sidecars the results rows name are opened:
    a stale or foreign file is inventoried by name and never read, so it cannot stop the
    summary. A named file that cannot be read or decoded is reported in the errors, not raised."""
    if not C4_DIR.is_dir():
        return {}, [], {}
    names = sorted(f.name for f in C4_DIR.glob("*.csv"))
    texts, errors = {}, {}
    for name in names:
        if name not in expected:
            continue
        try:
            texts[name] = (C4_DIR / name).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            errors[name] = f"{type(exc).__name__}: {exc}"
    return texts, names, errors


def write_summary(rows: list) -> str:
    """Summarise the complete results, add the C4 summary, save both as JSON under _evidence/
    (sorted keys, plain floats and lists) and return the JSON text."""
    texts, names, errors = read_c4_files(L.expected_c4_sidecars(rows))
    c4 = L.c4_summary(rows, texts, names, errors)
    text = L.summary_json(L.summarise(rows), c4)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / L.SUMMARY_NAME).write_text(text, encoding="utf-8")
    odd = {k: len(c4[k]) for k in L.C4_LIST_KEYS if c4[k]}
    if odd:  # the primary summary is written regardless; the C4 audit lists the exceptions
        print(f"C4 audit: sidecar exceptions listed in the summary: {odd}")
    return text


def full(args) -> int:
    ptext = PREREG.read_text(encoding="utf-8")
    problems = L.freeze_problems(ptext, VENDOR, PILOT_FILE, hook_file=hook_file(),
                                 same_code=same_code)
    text = ptext
    frozen = L.frozen_value(text, 0)
    add_newline, data = False, b""
    if not problems:
        pilot_text = PILOT_FILE.read_text(encoding="utf-8")
        problems += [m for m in [L.env_problem(L.frozen_value(text, L.ENV_FIELD),
                                               live_env_hash())] if m]
        problems += code_problems(frozen)
        problems += code_problems(L.pilot_commit(pilot_text), check_dirty=False)
        # The batch may not run at a memory budget the M0 probe never covered.
        problems += L.memory_problems(pilot_text, getattr(args, "mem_fraction", None))
        # A run that aborted on three starts of this freeze is not scored or skipped by the
        # harness: refuse to start. Aborts recorded under another freeze are not counted.
        problems += L.abort_limit_problems(restart_log_text(), frozen)
        # The results file bytes first: a truncated last record must stop the batch before any
        # run is scheduled, on a fresh start and on a resume.
        data = RESULTS_CSV.read_bytes() if RESULTS_CSV.exists() else b""
        file_bad, add_newline = L.results_file_check(data)
        problems += file_bad
        if not file_bad:
            existing = read_rows()
            problems += L.resume_problems(existing, frozen)
            problems += L.results_problems(existing)  # before any run starts, so on a resume too
    if problems:
        return refuse("; ".join(problems) + ". Nothing played.")
    msg = gpu_gate(args)
    if msg:
        return refuse(msg)
    if add_newline:
        with RESULTS_CSV.open("ab") as f:
            # A write cut between CR and LF leaves the CR: finish that terminator with LF
            # alone, or the file gains a blank record (CR CR LF) that the next resume refuses.
            f.write(b"\n" if data.endswith(b"\r") or b"\r\n" not in data else b"\r\n")
        print("results file: the last record was complete but had no final newline; "
              "appended one before any new row")
    set_gpu_env(args)
    try:
        return full_batch(frozen)
    except EnvironmentAbort as exc:
        if exc.kind == "precondition":
            return refuse(f"the batch aborted, no row was written for the run that failed: {exc}. "
                          "Rows already written are kept and the run is repeated on resume. "
                          "Nothing was trained or evaluated, so this is not counted toward the "
                          f"{L.ABORT_LIMIT} aborts; fix the environment and resume.", 4)
        n = L.abort_counts(restart_log_text(), frozen).get(exc.run, 0)
        return refuse(f"the batch aborted, no row was written for the run that failed: {exc}. "
                      "It was not restarted and is not scored; rows already written are kept "
                      "and the run is repeated on resume. This run has now aborted on "
                      f"{n} of {L.ABORT_LIMIT} starts of this freeze; at {L.ABORT_LIMIT}, every "
                      "further start of this freeze refuses until a dated amendment to the "
                      "registration settles it.", 4)


def full_batch(frozen: str) -> int:
    done = {L.row_id(r) for r in read_rows()}
    # Registered order: C1 (14 random evaluations) first, then all IPPO runs, then all MAPPO.
    for i, r in enumerate(L.c1_plan()):
        if (r["method"], r["scenario"], -1) not in done:
            row = run_with_restarts(method="ippo", scenario=r["scenario"], seed=-1,
                                    eval_key=r["evaluation_key"], episodes=L.EVAL_EPISODES,
                                    random_control=True, commit=frozen)
            append_row(row)
            print(f"C1 {i + 1}/{len(L.SCENARIOS)} {row['crash_nan_flag']}")
    # K2 is judged against the 2s3z control. If that control measured nothing, no amount of
    # training can make the batch interpretable: stop here, on a fresh run and on a resume.
    why = L.k2_control_problem(read_rows())
    if why:
        return refuse(f"{why}: K2 cannot be judged, so no training run is started. The saved "
                      "rows are kept; the registration has no rule for repeating a control, so "
                      "this needs a dated amendment or a new freeze.", 3)
    for r in L.run_plan():
        if (r["method"], r["scenario"], r["training_seed"]) in done:
            continue
        row = run_with_restarts(method=r["method"], scenario=r["scenario"],
                                seed=r["training_seed"], eval_key=r["evaluation_key"],
                                episodes=L.EVAL_EPISODES, commit=frozen)
        append_row(row)
        # No win rate on the console: results are not looked at before the last run.
        print(f"run {r['run_index'] + 1}/{L.TOTAL_RUNS} {row['crash_nan_flag']}")
    # The first look at results, after the last run: saved to _evidence/, then printed.
    print(write_summary(read_rows()), end="")
    return 0


def scripted_attack_policy(num_movement_actions: int):
    """First available attack action, else a uniformly random available action. Known-positive
    policy for hook validation (it wins sometimes, unlike a random policy)."""
    import jax
    import jax.numpy as jnp

    def policy(rng, avail, obs):
        atk = avail[:, num_movement_actions:] > 0
        first = jnp.argmax(atk, axis=1) + num_movement_actions
        rnd = jax.random.categorical(rng, jnp.where(avail > 0, 0.0, -1e10))
        return jnp.where(jnp.any(atk, axis=1), first, rnd)

    return policy


def hook_validate(args) -> int:
    """Known-positive check of the evaluation hook on CPU (needs JAX_PLATFORMS=cpu): a scripted
    attack policy must give win_rate > 0, and the hook's win count must equal the count from the
    pre-reset end states (all enemies dead and at least one ally alive, which is when SMAX pays
    the won-battle bonus; smax_env.compute_reward) for both trainers."""
    if os.environ.get("JAX_PLATFORMS") != "cpu":
        return refuse("--hook-validate needs JAX_PLATFORMS=cpu; not touching the GPU.")
    # The evidence names the commit it certifies, so that commit must be the code that runs:
    # refuse before running anything and leave any existing evidence file untouched.
    bad = evidence_gate_problems()
    if bad:
        return refuse("hook validation certifies the committed code, so the tree under "
                      "experiments/b must be clean and the vendored files intact: "
                      + "; ".join(bad) + ". The existing evidence file is untouched.")
    import jax
    if jax.default_backend() != "cpu":
        return refuse(f"jax backend is {jax.default_backend()}, not cpu.")
    from jaxmarl.environments.smax import HeuristicEnemySMAX, map_name_to_scenario
    lines = [f"hook validation, backend {jax.default_backend()}, commit {git_commit()}",
             f"scripted policy: first available attack action, else random; scenario "
             f"{args.validate_scenario}; {args.validate_episodes} episodes; key {args.smoke_key}"]
    ok = True
    for method in L.METHODS:
        mod, cfg, _ = load_trainer(method)
        cfg["MAP_NAME"] = args.validate_scenario
        env = HeuristicEnemySMAX(scenario=map_name_to_scenario(args.validate_scenario),
                                 **cfg["ENV_KWARGS"])
        pol = scripted_attack_policy(env.num_movement_actions)
        res = evaluate_episodes(mod, cfg, None, args.validate_episodes, args.smoke_key,
                                policy_fn=pol)
        arr = res["episode_arrays"]
        state = L.outcome_counts(arr["ep_allies_alive"], arr["ep_enemies_alive"],
                                 arr["ep_finished"])
        good = (res["win_rate"] > 0 and res["wins"] == state["wins"] == res["wins_state"]
                and res["consistent"])
        ok &= good
        lines.append(
            f"{method}: win_rate {res['win_rate']:.4f} hook_wins {res['wins']} "
            f"state_wins {state['wins']} losses {res['losses']} (state {state['losses']}) "
            f"draws {res['draws']} (state {state['draws']}) timeouts {res['timeouts']} "
            f"(state {state['timeouts']}) mean_len {res['mean_episode_length']:.2f} "
            f"enemy_wall_dead_mean {float(arr['ep_enemy_wall_dead'].mean()):.3f} "
            f"ally_wall_dead_mean {float(arr['ep_ally_wall_dead'].mean()):.3f} "
            f"-> {'PASS' if good else 'FAIL'}")
    lines.append("overall: " + ("PASS" if ok else "FAIL"))
    EVIDENCE.mkdir(exist_ok=True)
    (EVIDENCE / "b0_hook_validation.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if ok else 1


def cpu_smoke(args) -> int:
    if os.environ.get("JAX_PLATFORMS") != "cpu":
        return refuse("--cpu-smoke needs JAX_PLATFORMS=cpu; not touching the GPU.")
    import jax
    if jax.default_backend() != "cpu":
        return refuse(f"jax backend is {jax.default_backend()}, not cpu.")
    print(f"cpu smoke, backend {jax.default_backend()}, commit {commit_label()}")
    print("devices:", jax.devices())
    over = {"NUM_ENVS": 4, "NUM_STEPS": 32, "TOTAL_TIMESTEPS": 4 * 32 * 2}
    for method in L.METHODS:
        row = run_one(method, "3m", seed=1000, eval_key=args.smoke_key,
                      episodes=args.smoke_episodes, overrides=over, require_gpu=False)
        for k in ("_params", "_episodes"):
            row.pop(k)
        print("SMOKE", method, row)
    row = run_one("ippo", "3m", seed=-1, eval_key=args.smoke_key, episodes=args.smoke_episodes,
                  overrides=over, random_control=True, require_gpu=False)
    for k in ("_params", "_episodes"):
        row.pop(k)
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
    g.add_argument("--hook-validate", action="store_true")
    g.add_argument("--registration-hash", action="store_true",
                   help="print the sha256 of the registered text and exit (paste it on the "
                        "'Registration sha256:' header line at the freeze)")
    g.add_argument("--env-hash", action="store_true",
                   help="print the environment hash (sha256 of the sorted name==version list of "
                        "every installed distribution) and exit; run it in the WSL venv at the "
                        "freeze")
    ap.add_argument("--gpu-free-confirmed", action="store_true")
    ap.add_argument("--mem-fraction", type=float, default=None)
    ap.add_argument("--smoke-episodes", type=int, default=8)
    ap.add_argument("--smoke-key", type=int, default=999999)  # outside every registered range
    ap.add_argument("--validate-scenario", default="3m")
    ap.add_argument("--validate-episodes", type=int, default=256)
    args = ap.parse_args(argv)
    if args.registration_hash:
        print(L.registration_hash(PREREG.read_text(encoding="utf-8")))
        return 0
    if args.env_hash:
        print(live_env_hash())
        return 0
    if args.quick:
        return quick()
    if args.pilot:
        return pilot(args)
    if args.full:
        return full(args)
    if args.hook_validate:
        return hook_validate(args)
    return cpu_smoke(args)


if __name__ == "__main__":
    sys.exit(main())
