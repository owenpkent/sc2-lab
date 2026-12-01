"""B0 pure logic: run plan, key separation, stratified bootstrap, results schema, freeze gate.

numpy only (plus the standard library), so it imports on Windows without jax. The harness
`b0_smax_ippo_vs_mappo.py` and the unit tests use it. Spec: b0_smax_ippo_vs_mappo.md.
"""
from __future__ import annotations

import difflib
import hashlib
import re
from collections.abc import Mapping, Sequence
from pathlib import Path

import numpy as np

METHODS = ("ippo", "mappo")
SCENARIOS = (
    "3m", "2s3z", "25m", "3s5z", "8m", "5m_vs_6m", "10m_vs_11m", "27m_vs_30m",
    "3s5z_vs_3s6z", "3s_vs_5z", "6h_vs_8z", "smacv2_5_units", "smacv2_10_units",
    "smacv2_20_units",
)
TRAIN_SEEDS = tuple(range(10))
PILOT_SEEDS = (100, 101)
PILOT_SCENARIO = "2s3z"
EVAL_KEY_BASE = 10000
C1_KEY_BASE = 20000
PILOT_KEY_BASE = 30000  # harness choice (the registration names no pilot evaluation keys)
EVAL_EPISODES = 1024
BOOT_REPS = 10000
BOOT_SEED = 7
ALPHA = 0.05
CONTROL_METHOD = "random"  # C1 rows share the results file; they are not a trained method

TITLE_RE = re.compile(r"^# B0: .* \(FROZEN \d{4}-\d{2}-\d{2}\)$")
PLACEHOLDER = "TBD-AT-FREEZE"

VENDOR_REL = "experiments/b/vendor/jaxmarl_3f4f3d3"
SOURCE_COMMIT = "3f4f3d3fc5de08cf179b6dae7db68d40abe85b5f"
# sha256 of the byte-identical upstream copies at SOURCE_COMMIT (see vendor README).
UPSTREAM_SHA256 = {
    "ippo_rnn_smax.orig.py": "54f719eaf1e4ffc93d5be7c028a970bbca2434258b55eec449e5601101f47669",
    "ippo_rnn_smax.orig.yaml": "d68c4dc9fe95d01e4909f4da11f17017468f4c644d9b4d6860b518050c34eb41",
    "mappo_rnn_smax.orig.py": "25cf084c0d15cedcd7118e2e234e6d8f85d2b6cdc2165ce65ca401e4e0bc525d",
    "mappo_homogenous_rnn_smax.orig.yaml":
        "df3b5ec84fdc9aa15414c83a1b56c4174bdd3744a9e3647c38a19cd87b542720",
    "LICENSE": "194e94abef030f092fde5f16e9966ba07f1c83455467a7f2cf9f9282335288c4",
}
EDITED_TRAINERS = {  # edited copy -> upstream copy
    "ippo_rnn_smax.py": "ippo_rnn_smax.orig.py",
    "mappo_rnn_smax.py": "mappo_rnn_smax.orig.py",
}
ALLOWED_REMOVED_LINE = '        return {"runner_state": runner_state}'

RESULT_COLUMNS = (
    "method", "scenario", "training_seed", "evaluation_key", "win_rate", "episodes",
    "crash_nan_flag", "wallclock_s", "train_win_rate_last", "jax_version", "jaxlib_version",
    "jaxmarl_version", "flax_version", "commit",
)
FLAGS = ("ok", "crash", "nan")


# ---------------------------------------------------------------- run plan and key separation

def run_plan() -> list[dict]:
    """The 280 registered runs: all IPPO runs, then all MAPPO runs; within a method each
    scenario in the listed order, within a scenario training seeds 0..9."""
    plan = []
    for method in METHODS:
        for si, scen in enumerate(SCENARIOS):
            for seed in TRAIN_SEEDS:
                idx = len(plan)
                plan.append({
                    "run_index": idx, "method": method, "scenario": scen, "scenario_index": si,
                    "training_seed": seed, "evaluation_key": EVAL_KEY_BASE + idx,
                })
    return plan


def c1_plan() -> list[dict]:
    """C1: one 1024-episode random-policy evaluation per scenario, keys 20000 + scenario index."""
    return [
        {"method": CONTROL_METHOD, "scenario": s, "scenario_index": i, "training_seed": -1,
         "evaluation_key": C1_KEY_BASE + i}
        for i, s in enumerate(SCENARIOS)
    ]


def pilot_plan() -> list[dict]:
    """P0: IPPO and MAPPO on 2s3z with pilot seeds 100, 101 (keys 30000+), then the C3 repeat of
    the first pilot run (same seed, same key)."""
    plan = []
    for method in METHODS:
        for seed in PILOT_SEEDS:
            plan.append({"method": method, "scenario": PILOT_SCENARIO, "training_seed": seed,
                         "evaluation_key": PILOT_KEY_BASE + len(plan), "role": "P0"})
    first = dict(plan[0])
    first["role"] = "C3_repeat"
    plan.append(first)
    return plan


def key_ranges() -> dict[str, set[int]]:
    return {
        "train_seeds": set(TRAIN_SEEDS),
        "pilot_seeds": set(PILOT_SEEDS),
        "eval_keys": {r["evaluation_key"] for r in run_plan()},
        "c1_keys": {r["evaluation_key"] for r in c1_plan()},
        "pilot_eval_keys": {r["evaluation_key"] for r in pilot_plan()},
    }


def check_key_separation() -> list[str]:
    """Problems found (empty list = fine). Every range must be disjoint from every other."""
    rng = key_ranges()
    names = list(rng)
    bad = []
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            both = rng[a] & rng[b]
            if both:
                bad.append(f"{a} and {b} overlap: {sorted(both)[:5]}")
    ev = sorted(rng["eval_keys"])
    if ev != list(range(EVAL_KEY_BASE, EVAL_KEY_BASE + 280)):
        bad.append("evaluation keys are not 10000..10279")
    c1 = sorted(rng["c1_keys"])
    if c1 != list(range(C1_KEY_BASE, C1_KEY_BASE + len(SCENARIOS))):
        bad.append("C1 keys are not 20000 + scenario index")
    if len(run_plan()) != len(METHODS) * len(SCENARIOS) * len(TRAIN_SEEDS):
        bad.append("run plan size is not 2 x 14 x 10")
    return bad


# ---------------------------------------------------------------- statistics

def _as_matrix(a) -> np.ndarray:
    a = np.asarray(a, dtype=float)
    if a.ndim != 2 or a.shape[0] < 1 or a.shape[1] < 1:
        raise ValueError("scores must be a (runs, scenarios) matrix")
    return a


def iqm(scores) -> float:
    """Interquartile mean over all runs and scenarios (25 per cent trimmed each side, as
    scipy.stats.trim_mean(axis=None): floor(0.25 n) values cut from each end)."""
    flat = np.sort(_as_matrix(scores).ravel())
    cut = int(0.25 * flat.size)
    return float(flat[cut:flat.size - cut].mean())


def prob_improvement(x, y) -> float:
    """Average over scenarios of P(X > Y) + 0.5 P(X == Y), pairing every run of X with every run
    of Y within the scenario (the Mann-Whitney U form used by rliable)."""
    x, y = _as_matrix(x), _as_matrix(y)
    if x.shape[1] != y.shape[1]:
        raise ValueError("x and y need the same scenarios")
    gt = (x[:, None, :] > y[None, :, :]).mean(axis=(0, 1))
    eq = (x[:, None, :] == y[None, :, :]).mean(axis=(0, 1))
    return float(np.mean(gt + 0.5 * eq))


def _resample(scores: np.ndarray, rng: np.random.Generator, reps: int) -> np.ndarray:
    """(reps, runs, scenarios): runs resampled with replacement within each scenario."""
    n, s = scores.shape
    idx = rng.integers(0, n, size=(reps, n, s))
    return scores[idx, np.arange(s)[None, None, :]]


def _ci(samples: np.ndarray, alpha: float = ALPHA) -> tuple[float, float]:
    lo, hi = np.percentile(samples, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return float(lo), float(hi)


def boot_prob_improvement(x, y, reps: int = BOOT_REPS, seed: int = BOOT_SEED):
    """(point, lo, hi): stratified percentile bootstrap, runs resampled within scenario,
    independently for X and Y."""
    x, y = _as_matrix(x), _as_matrix(y)
    rng = np.random.default_rng(seed)
    bx, by = _resample(x, rng, reps), _resample(y, rng, reps)
    gt = (bx[:, :, None, :] > by[:, None, :, :]).mean(axis=(1, 2))
    eq = (bx[:, :, None, :] == by[:, None, :, :]).mean(axis=(1, 2))
    per_rep = (gt + 0.5 * eq).mean(axis=1)
    lo, hi = _ci(per_rep)
    return prob_improvement(x, y), lo, hi


def boot_iqm(scores, reps: int = BOOT_REPS, seed: int = BOOT_SEED):
    """(point, lo, hi) for the IQM, stratified percentile bootstrap."""
    scores = _as_matrix(scores)
    rng = np.random.default_rng(seed)
    flat = np.sort(_resample(scores, rng, reps).reshape(reps, -1), axis=1)
    cut = int(0.25 * flat.shape[1])
    vals = flat[:, cut:flat.shape[1] - cut].mean(axis=1)
    lo, hi = _ci(vals)
    return iqm(scores), lo, hi


def boot_scenario_means(scores, reps: int = BOOT_REPS, seed: int = BOOT_SEED):
    """Per-scenario (mean, lo, hi), bootstrap over the runs of that scenario."""
    scores = _as_matrix(scores)
    rng = np.random.default_rng(seed)
    means = _resample(scores, rng, reps).mean(axis=1)  # (reps, scenarios)
    out = []
    for j in range(scores.shape[1]):
        lo, hi = _ci(means[:, j])
        out.append((float(scores[:, j].mean()), lo, hi))
    return out


# ---------------------------------------------------------------- results schema

def validate_row(row: Mapping) -> list[str]:
    """Problems with one results row (empty list = valid)."""
    bad = [f"missing column {c}" for c in RESULT_COLUMNS if c not in row]
    if bad:
        return bad
    method, scen = row["method"], row["scenario"]
    if method not in METHODS + (CONTROL_METHOD,):
        bad.append(f"unknown method {method!r}")
    if scen not in SCENARIOS:
        bad.append(f"unknown scenario {scen!r}")
    if row["crash_nan_flag"] not in FLAGS:
        bad.append(f"bad crash_nan_flag {row['crash_nan_flag']!r}")
    try:
        wr = float(row["win_rate"])
        if not 0.0 <= wr <= 1.0:
            bad.append("win_rate outside [0, 1]")
        if row["crash_nan_flag"] != "ok" and wr != 0.0:
            bad.append("a crash or NaN run must score 0")
    except (TypeError, ValueError):
        bad.append("win_rate not a number")
    try:
        if int(row["episodes"]) != EVAL_EPISODES and row["crash_nan_flag"] == "ok":
            bad.append(f"episodes is not {EVAL_EPISODES}")
        key = int(row["evaluation_key"])
        seed = int(row["training_seed"])
    except (TypeError, ValueError):
        return bad + ["episodes, evaluation_key and training_seed must be integers"]
    if method in METHODS:
        if scen in SCENARIOS and seed in TRAIN_SEEDS:
            want = [r["evaluation_key"] for r in run_plan()
                    if (r["method"], r["scenario"], r["training_seed"]) == (method, scen, seed)]
            if want != [key]:
                bad.append(f"evaluation_key {key} does not match the plan {want}")
        else:
            bad.append("training_seed outside 0..9")
    elif method == CONTROL_METHOD and scen in SCENARIOS:
        if key != C1_KEY_BASE + SCENARIOS.index(scen):
            bad.append("C1 evaluation_key is not 20000 + scenario index")
    return bad


def row_id(row: Mapping) -> tuple:
    return (row["method"], row["scenario"], int(row["training_seed"]))


def score_matrix(rows: Sequence[Mapping], method: str) -> np.ndarray:
    """(runs=10, scenarios=14) win-rate matrix for one method, planned order. Raises if a cell
    is missing or duplicated (fail closed)."""
    by = {row_id(r): float(r["win_rate"]) for r in rows if r["method"] == method}
    n_rows = sum(1 for r in rows if r["method"] == method)
    if n_rows != len(by):
        raise ValueError(f"duplicate rows for {method}")
    mat = np.zeros((len(TRAIN_SEEDS), len(SCENARIOS)))
    for j, scen in enumerate(SCENARIOS):
        for i, seed in enumerate(TRAIN_SEEDS):
            if (method, scen, seed) not in by:
                raise ValueError(f"missing run {method} {scen} seed {seed}")
            mat[i, j] = by[(method, scen, seed)]
    return mat


def summarise(rows: Sequence[Mapping]) -> dict:
    """Registered primary and descriptive quantities from a complete results file, plus the kill
    criteria K1 and K2 (K3 needs the replay audit). Call once, after the last run."""
    ippo, mappo = score_matrix(rows, "ippo"), score_matrix(rows, "mappo")
    poi = boot_prob_improvement(mappo, ippo)
    planned = [r for r in rows if r["method"] in METHODS]
    bad = sum(1 for r in planned if r["crash_nan_flag"] != "ok")
    c1 = {r["scenario"]: float(r["win_rate"]) for r in rows if r["method"] == CONTROL_METHOD}
    mi, mm = ippo.mean(axis=0), mappo.mean(axis=0)
    not_above = {  # per scenario: flagged when the trained mean is not above random
        "ippo": [s for s, v in zip(SCENARIOS, mi) if s in c1 and v <= c1[s]],
        "mappo": [s for s, v in zip(SCENARIOS, mm) if s in c1 and v <= c1[s]],
    }
    half = len(SCENARIOS) / 2
    return {
        "poi_mappo_over_ippo": poi,
        "h1_supported": not (poi[1] <= 0.5 <= poi[2]),
        "iqm": {"ippo": boot_iqm(ippo), "mappo": boot_iqm(mappo)},
        "scenario_means": {"ippo": boot_scenario_means(ippo),
                           "mappo": boot_scenario_means(mappo)},
        "c1_random": c1,
        "flagged_not_above_random": not_above,
        "crash_nan_share": bad / len(planned) if planned else 0.0,
        "K1_triggered": bool(planned) and bad / len(planned) > 0.05,
        "K2_triggered": all(len(v) > half for v in not_above.values()) and bool(c1),
    }


# ---------------------------------------------------------------- freeze gate

def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def edit_is_minimal(orig: str, edited: str) -> bool:
    """True when the edited trainer only inserts lines, except for replacing the single
    `return {"runner_state": runner_state}` line (edit a: also return final parameters)."""
    a, b = orig.splitlines(), edited.splitlines()
    removed = []
    for tag, i1, i2, _, _ in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            removed.extend(a[i1:i2])
    return all(line == ALLOWED_REMOVED_LINE for line in removed) and len(removed) <= 1


def check_vendor(vendor_dir: Path) -> list[str]:
    """Problems with the vendored trainers (empty = fine)."""
    vendor_dir = Path(vendor_dir)
    bad = []
    for name, want in UPSTREAM_SHA256.items():
        p = vendor_dir / name
        if not p.is_file():
            bad.append(f"vendored upstream copy missing: {name}")
        elif sha256_file(p) != want:
            bad.append(f"{name} does not match the recorded sha256 of commit {SOURCE_COMMIT[:7]}")
    for edited, orig in EDITED_TRAINERS.items():
        p, o = vendor_dir / edited, vendor_dir / orig
        if not p.is_file():
            bad.append(f"edited trainer missing: {edited}")
        elif o.is_file() and not edit_is_minimal(
            o.read_text(encoding="utf-8"), p.read_text(encoding="utf-8")
        ):
            bad.append(f"{edited} differs from {orig} by more than the registered edits")
    return bad


def freeze_problems(prereg_text: str, vendor_dir: Path, pilot_file: Path | None,
                    require_frozen: bool = True, require_pilot: bool = True) -> list[str]:
    """Reasons `--full` must refuse (empty = may run). `--full` uses the defaults."""
    bad = []
    first = prereg_text.splitlines()[0] if prereg_text.strip() else ""
    if require_frozen and TITLE_RE.match(first) is None:
        bad.append("title is not `# B0: ... (FROZEN YYYY-MM-DD)`: not frozen")
    if PLACEHOLDER in prereg_text:
        n = prereg_text.count(PLACEHOLDER)
        bad.append(f"{PLACEHOLDER} remains in the pre-registration ({n} occurrences)")
    bad.extend(check_vendor(vendor_dir))
    if require_pilot and (pilot_file is None or not Path(pilot_file).is_file()
                          or Path(pilot_file).stat().st_size == 0):
        bad.append("pilot evidence (P0 and C3) does not exist")
    return bad
