"""B0 pure logic: run plan, key separation, stratified bootstrap, results schema, freeze gate.

numpy only (plus the standard library), so it imports on Windows without jax. The harness
`b0_smax_ippo_vs_mappo.py` and the unit tests use it. Spec: b0_smax_ippo_vs_mappo.md.
"""
from __future__ import annotations

import csv
import datetime
import hashlib
import io
import json
import math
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
M0_KEY_BASE = 40000  # memory probe keys: outside every registered range
M0_SCENARIOS = ("27m_vs_30m", "smacv2_20_units")  # the largest scenarios
M0_UPDATES = 2  # M0 budget in updates (TOTAL_TIMESTEPS = 2 x NUM_ENVS x NUM_STEPS)
HOOK_VALIDATION_NAME = "b0_hook_validation.txt"
SUMMARY_NAME = "b0_summary.json"
EVAL_EPISODES = 1024
M0_EPISODES = EVAL_EPISODES  # the probe evaluates as a full run does: that memory counts too
BOOT_REPS = 10000
BOOT_SEED = 7
ALPHA = 0.05
MARGIN = 0.05  # registered practical margin for D: 5 points of win rate
K2_SCENARIO = "2s3z"  # K2 is judged on this scenario only (registration, kill criteria)
CONTROL_METHOD = "random"  # C1 rows share the results file; they are not a trained method
# Scenarios where the two sides field different forces: copying the heuristic enemy does not give
# 50 per cent there, so the "below 50 per cent is a failure to learn" reading does not apply.
OUTNUMBERED = tuple(s for s in SCENARIOS if "_vs_" in s)
MIRROR = tuple(s for s in SCENARIOS if s not in OUTNUMBERED)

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
# Edited trainers (upstream plus registered edits a and b), pinned by sha256. Any other byte
# change makes the freeze gate refuse; change these only through a dated registration amendment.
EDITED_SHA256 = {
    "ippo_rnn_smax.py": "8a98c9cdbd81e289f111daeed2feeaae4b3c3898acfc4bbff9f94b19011afb46",
    "mappo_rnn_smax.py": "10340b7115af825db8c49e2ee63166360c724cbbf8c4c8293fa33b38bd9fc663",
}
CONFIG_FILES = {"ippo": "ippo_rnn_smax.orig.yaml", "mappo": "mappo_homogenous_rnn_smax.orig.yaml"}
TRAINER_FILES = {"ippo": "ippo_rnn_smax.py", "mappo": "mappo_rnn_smax.py"}
HOOK_TOL = 0.15  # P0 fails closed if |eval win_rate - last training win_rate| exceeds this
C4_SCENARIOS = ("3m", "5m_vs_6m", "27m_vs_30m")  # per-episode end states recorded (C4)
RESULTS_REL = "experiments/b/b0_smax_ippo_vs_mappo_results.csv"
EVIDENCE_REL = "experiments/b/_evidence/"
TOTAL_RUNS = 280

RESULT_COLUMNS = (
    "method", "scenario", "training_seed", "evaluation_key", "win_rate", "episodes",
    "wins", "losses", "draws", "timeouts", "mean_episode_length",
    "crash_nan_flag", "restarts", "wallclock_s", "train_win_rate_last", "backend", "device_name",
    "driver", "mem_fraction", "jax_version", "jaxlib_version", "jaxmarl_version", "flax_version",
    "optax_version", "distrax_version", "numpy_version", "trainer_sha256", "config_sha256",
    "commit", "head_commit",
)
MAX_RESTARTS = 2  # registered: a crash restarts that run with the same seed, at most twice
# Registered: a planned run whose exception aborted the batch on this many separate starts of one
# freeze blocks every further start of that freeze until a dated amendment settles it (the
# harness does not score or skip a run at that limit).
ABORT_LIMIT = 3
C3_REPEATS_OK = ("exactly", "approximately")  # the C3 comparison must have happened
COUNT_COLUMNS = ("wins", "losses", "draws", "timeouts")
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
    first["role"] = "C3"
    plan.append(first)
    return plan


def m0_plan() -> list[dict]:
    """M0, the memory probe: for each method, one short run (M0_UPDATES updates at the registered
    NUM_ENVS and NUM_STEPS) on each of the largest scenarios. Not a result: no win rate is kept."""
    plan = []
    for method in METHODS:
        for scen in M0_SCENARIOS:
            plan.append({"method": method, "scenario": scen, "training_seed": PILOT_SEEDS[0],
                         "evaluation_key": M0_KEY_BASE + len(plan), "role": "M0"})
    return plan


def m0_total_timesteps(num_envs, num_steps, updates: int = M0_UPDATES) -> int:
    """TOTAL_TIMESTEPS for `updates` updates at the registered NUM_ENVS and NUM_STEPS."""
    return int(updates) * int(num_envs) * int(num_steps)


def key_ranges() -> dict[str, set[int]]:
    return {
        "train_seeds": set(TRAIN_SEEDS),
        "pilot_seeds": set(PILOT_SEEDS),
        "eval_keys": {r["evaluation_key"] for r in run_plan()},
        "c1_keys": {r["evaluation_key"] for r in c1_plan()},
        "pilot_eval_keys": {r["evaluation_key"] for r in pilot_plan()},
        "m0_eval_keys": {r["evaluation_key"] for r in m0_plan()},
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


def mean_difference(x, y) -> float:
    """D: the mean over scenarios of (X mean win rate minus Y mean win rate)."""
    x, y = _as_matrix(x), _as_matrix(y)
    return float(np.mean(x.mean(axis=0) - y.mean(axis=0)))


def boot_mean_difference(x, y, reps: int = BOOT_REPS, seed: int = BOOT_SEED):
    """(point, lo, hi) for D, the registered effect size: stratified percentile bootstrap, runs
    resampled within scenario, independently for X and Y."""
    x, y = _as_matrix(x), _as_matrix(y)
    rng = np.random.default_rng(seed)
    bx, by = _resample(x, rng, reps), _resample(y, rng, reps)
    per_rep = (bx.mean(axis=1) - by.mean(axis=1)).mean(axis=1)
    lo, hi = _ci(per_rep)
    return mean_difference(x, y), lo, hi


def effect_reading(h1_supported: bool, d_lo: float, d_hi: float, margin: float = MARGIN) -> str:
    """The registered reading of a result. `practically_equivalent`: the interval for D lies
    wholly inside [-margin, margin] (endpoints included), whatever the PoI test says.
    `meaningful_difference`: H1 holds and the interval lies wholly outside it (strictly beyond
    the endpoints: an interval touching one from outside is not). Otherwise `small_or_uncertain`."""
    if -margin <= d_lo and d_hi <= margin:
        return "practically_equivalent"
    if h1_supported and (d_lo > margin or d_hi < -margin):
        return "meaningful_difference"
    return "small_or_uncertain"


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
    bad += [f"column {c} is missing from the record (None)" for c in RESULT_COLUMNS
            if c in row and row[c] is None]
    if bad:
        return bad
    method, scen = row["method"], row["scenario"]
    if method not in METHODS + (CONTROL_METHOD,):
        bad.append(f"unknown method {method!r}")
    if scen not in SCENARIOS:
        bad.append(f"unknown scenario {scen!r}")
    if row["crash_nan_flag"] not in FLAGS:
        bad.append(f"bad crash_nan_flag {row['crash_nan_flag']!r}")
    if str(row["restarts"]).strip() not in {str(i) for i in range(MAX_RESTARTS + 1)}:
        bad.append(f"restarts is not an integer in 0..{MAX_RESTARTS}")
    for col in ("commit", "head_commit"):
        if HEX40.match(str(row[col])) is None:
            bad.append(f"{col} is not 40 lowercase hex")
    try:
        wr = float(row["win_rate"])
        if not 0.0 <= wr <= 1.0:
            bad.append("win_rate outside [0, 1]")
        if row["crash_nan_flag"] != "ok" and wr != 0.0:
            bad.append("a crash or NaN run must score 0")
    except (TypeError, ValueError):
        bad.append("win_rate not a number")
    try:
        counts = [int(row[c]) for c in COUNT_COLUMNS]
        n_ep = int(row["episodes"])
        if row["crash_nan_flag"] == "ok":
            if sum(counts) != n_ep:
                bad.append("wins + losses + draws + timeouts != episodes")
            elif n_ep and abs(counts[0] / n_ep - float(row["win_rate"])) > 1e-6:
                bad.append("win_rate != wins / episodes")
            if not 0.0 <= float(row["mean_episode_length"]) <= 1000:
                bad.append("mean_episode_length out of range")
        elif any(counts):
            bad.append("a crash or NaN run must have zero counts")
    except (TypeError, ValueError):
        bad.append("counts, episodes and mean_episode_length must be numbers")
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


def decide(reading: str, d_point: float, poi_point: float, k1: bool, k2: bool,
           above_floor: bool) -> dict:
    """The registered decision ("What the result decides"). The pipeline is fit when K1 and K2
    are clear and both methods beat the random floor on the K2 scenario. Only then is a default
    trainer named: by the sign of D for a meaningful difference (the baseline is chosen on
    expected win rate), IPPO otherwise. PoI can point the other way; that is reported, not
    used."""
    fit = not k1 and not k2 and above_floor
    d_favours = "mappo" if d_point > 0 else "ippo" if d_point < 0 else None
    poi_favours = "mappo" if poi_point > 0.5 else "ippo" if poi_point < 0.5 else None
    if not fit:
        trainer = None
    elif reading == "meaningful_difference":
        trainer = d_favours
    else:
        trainer = "ippo"
    return {"pipeline_fit": fit, "default_trainer": trainer, "d_favours": d_favours,
            "poi_favours": poi_favours, "directions_agree": d_favours == poi_favours}


def control_measured(row: Mapping) -> bool:
    """True when a C1 row is a measured baseline: flag ok and the registered episode count."""
    try:
        return row["crash_nan_flag"] == "ok" and int(float(row["episodes"])) == EVAL_EPISODES
    except (KeyError, TypeError, ValueError):
        return False


def k2_control_problem(rows: Sequence[Mapping]) -> str | None:
    """None when the saved C1 control for the K2 scenario is a measured baseline. Checked right
    after C1, before any training run: without it K2 cannot be judged, and `summarise` would
    refuse only after the whole batch had been trained."""
    mine = [r for r in rows if r["method"] == CONTROL_METHOD and r["scenario"] == K2_SCENARIO]
    if not mine:
        return f"the C1 random control for {K2_SCENARIO} is missing"
    if not all(control_measured(r) for r in mine):
        r = mine[0]
        return (f"the C1 random control for {K2_SCENARIO} measured nothing (flag "
                f"{r.get('crash_nan_flag')!r}, {r.get('episodes')} of {EVAL_EPISODES} episodes, "
                f"after its registered restarts)")
    return None


def results_problems(rows: Sequence[Mapping]) -> list[str]:
    """Problems with a results file (empty = fine): every row valid, every row a planned row
    (method, scenario, seed and evaluation key match the plan), no duplicates, a non-empty
    `commit`. A partial file is fine here (a resume); completeness is `summarise`'s job."""
    plan = {(r["method"], r["scenario"], r["training_seed"]): r["evaluation_key"]
            for r in run_plan()}
    plan.update({(r["method"], r["scenario"], r["training_seed"]): r["evaluation_key"]
                 for r in c1_plan()})
    bad, seen = [], set()
    for i, r in enumerate(rows):
        tag = f"row {i + 1} ({r.get('method')} {r.get('scenario')} seed {r.get('training_seed')})"
        bad.extend(f"{tag}: {m}" for m in validate_row(r))
        if not str(r.get("commit", "")).strip():
            bad.append(f"{tag}: commit is missing or empty")
        try:
            rid = (r["method"], r["scenario"], int(r["training_seed"]))
            key = int(r["evaluation_key"])
        except (KeyError, TypeError, ValueError):
            bad.append(f"{tag}: method, scenario, seed or evaluation key unreadable")
            continue
        if rid not in plan:
            bad.append(f"{tag}: not a planned run")
        elif plan[rid] != key:
            bad.append(f"{tag}: evaluation key {key} is not the planned {plan[rid]}")
        if rid in seen:
            bad.append(f"{tag}: duplicate row")
        seen.add(rid)
    return bad


INCOMPLETE_RECORD_MSG = (
    "the last record of the results file is incomplete (cut before its final field); the file "
    "must not be appended to. Recovery is a manual, logged step: remove the incomplete last "
    "line, note it under 'Post-freeze record', then repeat the run for that row with its "
    "registered seed")


def results_file_check(data: bytes) -> tuple[list[str], bool]:
    """Checks on the results file bytes, before anything is scheduled. Returns (problems,
    add_newline). An empty file is fine. Otherwise the header must be exactly the registered one
    and every record must have every column. A file that does not end with a newline is a write
    cut short: if its last record is fully valid (`validate_row`) only the newline is missing
    (add_newline True, the harness appends it); otherwise the file is refused."""
    if not data:
        return [], False
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return ["the results file is not valid UTF-8"], False
    records = list(csv.reader(io.StringIO(text, newline="")))
    if not records or records[0] != list(RESULT_COLUMNS):
        return ["the results file header is not the registered header"], False
    n = len(RESULT_COLUMNS)
    cut = not text.endswith("\n")
    bad = []
    for i, rec in enumerate(records[1:], start=1):
        if cut and i == len(records) - 1:
            continue  # judged below
        if len(rec) != n:
            bad.append(f"record {i} has {len(rec)} fields, expected {n}")
    if not cut:
        return bad, False
    if len(records) == 1:
        return bad, True  # header only
    last = records[-1]
    if len(last) != n or validate_row(dict(zip(RESULT_COLUMNS, last))):
        return bad + [INCOMPLETE_RECORD_MSG], False
    return bad, True


def summarise(rows: Sequence[Mapping]) -> dict:
    """Registered primary and descriptive quantities from a complete results file, plus the kill
    criteria K1 and K2 (K3 needs the replay audit). Call once, after the last run. Refuses (raises
    ValueError) on any `results_problems` before computing anything."""
    problems = results_problems(rows)
    if problems:
        raise ValueError("invalid results file: " + "; ".join(problems[:5])
                         + (f" (and {len(problems) - 5} more)" if len(problems) > 5 else ""))
    ippo, mappo = score_matrix(rows, "ippo"), score_matrix(rows, "mappo")
    poi = boot_prob_improvement(mappo, ippo)
    planned = [r for r in rows if r["method"] in METHODS]
    bad = sum(1 for r in planned if r["crash_nan_flag"] != "ok")
    # A control that crashed, or did not play the registered episodes, measured nothing: its
    # zero win rate is not a baseline.
    controls = [r for r in rows if r["method"] == CONTROL_METHOD]
    c1 = {r["scenario"]: float(r["win_rate"]) for r in controls if control_measured(r)}
    c1_failed = sorted(r["scenario"] for r in controls if not control_measured(r))
    mi, mm = ippo.mean(axis=0), mappo.mean(axis=0)
    below_i = [s for s, v in zip(SCENARIOS, mi) if v < 0.5]
    below_m = [s for s, v in zip(SCENARIOS, mm) if v < 0.5]
    not_above = {  # per scenario: flagged when the trained mean is not above random
        "ippo": [s for s, v in zip(SCENARIOS, mi) if s in c1 and v <= c1[s]],
        "mappo": [s for s, v in zip(SCENARIOS, mm) if s in c1 and v <= c1[s]],
    }
    if K2_SCENARIO not in c1:
        raise ValueError(f"no measured C1 random control for {K2_SCENARIO} (row missing, crashed, "
                         f"or not {EVAL_EPISODES} episodes): K2 cannot be judged")
    h1 = not (poi[1] <= 0.5 <= poi[2])
    d = boot_mean_difference(mappo, ippo)
    reading = effect_reading(h1, d[1], d[2])
    k2_floor = c1[K2_SCENARIO]
    k2_idx = SCENARIOS.index(K2_SCENARIO)
    k1 = bool(planned) and bad / len(planned) > 0.05
    k2 = bool(mi[k2_idx] <= k2_floor and mm[k2_idx] <= k2_floor)
    above_floor = bool(mi[k2_idx] > k2_floor and mm[k2_idx] > k2_floor)
    return {
        "poi_mappo_over_ippo": poi,
        "h1_supported": h1,
        "d_mappo_minus_ippo": d,  # the registered effect size, read against MARGIN
        "reading": reading,
        "decision": decide(reading, d[0], poi[0], k1, k2, above_floor),
        "below_half": {  # descriptive: the scenarios where a method's mean win rate is below 0.5
            "ippo": below_i, "mappo": below_m,
        },
        # Failure to learn (Rutherford et al. 2023) only where both sides field the same force;
        # for the outnumbered scenarios the list is shown without that reading.
        "below_half_failure_to_learn": {
            "ippo": [s for s in below_i if s in MIRROR],
            "mappo": [s for s in below_m if s in MIRROR],
        },
        "below_half_outnumbered": {
            "ippo": [s for s in below_i if s in OUTNUMBERED],
            "mappo": [s for s in below_m if s in OUTNUMBERED],
        },
        "iqm": {"ippo": boot_iqm(ippo), "mappo": boot_iqm(mappo)},
        "scenario_means": {"ippo": boot_scenario_means(ippo),
                           "mappo": boot_scenario_means(mappo)},
        "c1_random": c1,
        "c1_failed": c1_failed,
        "flagged_not_above_random": not_above,
        "crash_nan_share": bad / len(planned) if planned else 0.0,
        "K1_triggered": k1,
        # Registered K2: neither method beats the random policy on 2s3z (mean over training seeds).
        "K2_triggered": k2,
    }


# ---------------------------------------------------------------- freeze gate

def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_vendor(vendor_dir: Path) -> list[str]:
    """Problems with the vendored files (empty = fine): upstream copies and configs match the
    recorded upstream sha256, edited trainers match the pinned sha256."""
    vendor_dir = Path(vendor_dir)
    bad = []
    for name, want in UPSTREAM_SHA256.items():
        p = vendor_dir / name
        if not p.is_file():
            bad.append(f"vendored upstream copy missing: {name}")
        elif sha256_file(p) != want:
            bad.append(f"{name} does not match the recorded sha256 of commit {SOURCE_COMMIT[:7]}")
    for name, want in EDITED_SHA256.items():
        p = vendor_dir / name
        if not p.is_file():
            bad.append(f"edited trainer missing: {name}")
        elif sha256_file(p) != want:
            bad.append(f"edited trainer {name} differs from the pinned sha256 {want[:12]}")
    return bad


def file_hashes(vendor_dir: Path, method: str) -> tuple[str, str]:
    """(trainer sha256, config sha256) of the files a method actually uses."""
    v = Path(vendor_dir)
    return sha256_file(v / TRAINER_FILES[method]), sha256_file(v / CONFIG_FILES[method])


# ---------------------------------------------------------------- frozen values and git state

HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
NUMBER = re.compile(r"^\d+(\.\d+)?s?$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# (regex capturing the value, pattern the value must match, description)
FROZEN_FIELDS = (
    (r"Commit at freeze:\s*(\S+)", HEX40, "Commit at freeze (40 hex)"),
    (r"environment hash\s+\(printed by [^)]*\)\s+(\S+)", HEX64,
     "environment hash (64 hex, from --env-hash)"),
    (r"driver [^\n]*?confirmed\s+(\S+)", DATE, "GPU confirmation date (YYYY-MM-DD)"),
    (r"Pilot wall-clock per run \(from P0\):\s*(\S+)", NUMBER, "pilot wall-clock (a number)"),
)


def frozen_value(text: str, field: int) -> str | None:
    m = re.search(FROZEN_FIELDS[field][0], text)
    return m.group(1).rstrip(".,;") if m else None


ENV_FIELD = 1  # index of the environment hash in FROZEN_FIELDS


def env_hash(pairs: Sequence[tuple[str, str]]) -> str:
    """sha256 of the sorted, newline-joined `name==version` lines of the installed distributions.
    Names are lowercased and runs of `-`, `_` and `.` become one `-`; identical lines are listed
    once, so the same environment gives the same hash however it was found on sys.path."""
    lines = sorted({f"{re.sub(r'[-_.]+', '-', str(n).lower())}=={v}" for n, v in pairs})
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def env_problem(frozen: str | None, live: str) -> str | None:
    """None when the live environment hash equals the frozen one."""
    if not frozen or HEX64.match(frozen) is None:
        return f"no valid frozen environment hash to compare with ({frozen!r})"
    if frozen != live:
        return (f"the live environment hash {live[:12]} differs from the frozen {frozen[:12]}: "
                "the installed packages changed since the freeze")
    return None


POST_FREEZE_HEADING = "## Post-freeze record"
HASH_LINE = re.compile(r"^Registration sha256:[ \t]*(\S*)[ \t]*$", re.MULTILINE)


def registered_span(text: str) -> str:
    """The registered text: from the first line starting with `## ` up to (not including) the
    line that is exactly `## Post-freeze record`, or to the end. Line endings are normalised to
    LF and trailing whitespace is stripped per line and from the end of the span."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    start = next((i for i, ln in enumerate(lines) if ln.startswith("## ")), None)
    if start is None:
        return ""
    end = next((i for i in range(start, len(lines)) if lines[i] == POST_FREEZE_HEADING),
               len(lines))
    return "\n".join(lines[start:end]).rstrip()


def registration_hash(text: str) -> str:
    return hashlib.sha256(registered_span(text).encode("utf-8")).hexdigest()


def registration_hash_problem(text: str) -> str | None:
    """None when the recorded `Registration sha256:` header line matches the registered span."""
    head = text.replace("\r\n", "\n").split("\n## ", 1)[0]
    found = HASH_LINE.findall(head)
    if len(found) != 1 or not found[0]:
        return "Registration sha256 line is missing from the header (run --registration-hash)"
    if HEX64.match(found[0]) is None:
        return f"Registration sha256 is not 64 lowercase hex: {found[0]!r}"
    if found[0] != registration_hash(text):
        return ("the registered text differs from its recorded Registration sha256 "
                "(edited after the freeze)")
    return None


def _real_date(v: str) -> bool:
    try:
        datetime.date.fromisoformat(v)
        return True
    except ValueError:
        return False


def frozen_values_problems(text: str) -> list[str]:
    """Every registered frozen value must be present and match its pattern (no junk), and the
    registered span must match the recorded registration hash."""
    bad = []
    why = registration_hash_problem(text)
    if why:
        bad.append(why)
    for i, (_, pat, what) in enumerate(FROZEN_FIELDS):
        v = frozen_value(text, i)
        if v is None:
            bad.append(f"frozen value missing: {what}")
        elif pat.match(v) is None:
            bad.append(f"frozen value is not valid: {what}, got {v!r}")
        elif pat is DATE and not _real_date(v):
            bad.append(f"frozen value is not a real calendar date: {what}, got {v!r}")
    return bad


def _ignorable_change(path: str) -> bool:
    return path == RESULTS_REL or path.startswith(EVIDENCE_REL) or path.endswith(".md")


def tree_problems(commit: str, head: str, is_ancestor: bool, changed_paths: Sequence[str]
                  ) -> list[str]:
    """`commit` must be HEAD, or an ancestor of HEAD with nothing under experiments/b changed
    since it except the results CSV, `_evidence/` and documents (.md). `changed_paths` are the
    paths git reports as different between `commit` and HEAD."""
    if HEX40.match(commit or "") is None:
        return [f"commit {commit!r} is not a 40-hex commit"]
    if commit == head:
        return []
    if not is_ancestor:
        return [f"commit {commit[:7]} is not HEAD or an ancestor of HEAD"]
    changed = sorted(p for p in changed_paths
                     if p.startswith("experiments/b/") and not _ignorable_change(p))
    if changed:
        return [f"experiments/b changed since {commit[:7]}: {changed[:5]}"]
    return []


def dirty_problems(status_lines: Sequence[str]) -> list[str]:
    """Modified or untracked files under experiments/b (git status --porcelain lines), except
    the results CSV and `_evidence/`."""
    dirty = []
    for line in status_lines:
        path = line[3:].strip().strip('"')
        if " -> " in path:
            path = path.split(" -> ")[-1]
        if path.startswith("experiments/b") and path != RESULTS_REL \
                and not path.startswith(EVIDENCE_REL):
            dirty.append(path)
    return [f"uncommitted files under experiments/b: {sorted(dirty)[:5]}"] if dirty else []


def resume_problems(rows: Sequence[Mapping], commit: str) -> list[str]:
    """A results CSV written at a different commit is refused (resume via the done set only)."""
    other = sorted({r["commit"] for r in rows if r["commit"] != commit})
    return [f"results file has rows from other commits: {[c[:7] for c in other]}"] if other else []


# ---------------------------------------------------------------- pilot evidence

def hook_problem(eval_win_rate, train_win_rate_last) -> str | None:
    """None when the evaluation hook agrees with the last training win rate (within HOOK_TOL)."""
    try:
        e, tr = float(eval_win_rate), float(train_win_rate_last)
    except (TypeError, ValueError):
        return "no training win rate to compare the hook with"
    if not (math.isfinite(e) and math.isfinite(tr)):
        return f"a win rate is not finite (eval {e}, train {tr})"
    if abs(e - tr) > HOOK_TOL:
        return f"|eval {e:.3f} - train {tr:.3f}| > {HOOK_TOL}"
    return None


PILOT_ROLES = ("P0", "C3", "M0")
_RESOURCE_RE = re.compile(
    r"resource_exhausted|out of memory|\boom\b|device lost|cuda_error|cuda error|"
    r"failed to allocate", re.IGNORECASE)


def is_resource_error(text) -> bool:
    """True when an error text names a resource failure (memory, device). This only labels an
    abort in the evidence (`abort_kind`): every exception a run raises aborts the batch, whether
    or not its text matches."""
    return _RESOURCE_RE.search(str(text)) is not None


def abort_kind(exc: BaseException) -> str:
    """How an abort is labelled in the evidence: `missing_dependency` (an ImportError),
    `resource_error` (memory or device), otherwise `abort`. A label only: it never decides
    whether a run aborts or whether the abort is counted. An exception that already carries a
    `kind` keeps it (the harness sets `precondition` on a failed precondition check)."""
    kind = getattr(exc, "kind", None)
    if kind:
        return kind
    if isinstance(exc, ImportError):
        return "missing_dependency"
    resource = isinstance(exc, MemoryError) or is_resource_error(exc)
    return "resource_error" if resource else "abort"


_ABORT_RE = re.compile(r"^ABORT freeze=([0-9a-f]{40}) method=(\S+) scenario=(\S+) "
                       r"seed=(-?\d+) key=(\d+) kind=\S+ error=")


def abort_line(freeze, method, scenario, seed, key, kind: str, error) -> str:
    """The restart-log line for a run that raised (one line; `abort_counts` reads it back).
    `freeze` is the freeze commit the batch ran under (for a pilot, the pilot's commit): the
    count is scoped to it."""
    return (f"ABORT freeze={freeze} method={method} scenario={scenario} seed={seed} key={key} "
            f"kind={kind} error={' '.join(str(error).split())}")


def precondition_line(method, scenario, seed, key, error) -> str:
    """The restart-log line for a run stopped by one of the harness's own precondition checks (a
    missing scenario, a backend that is not the GPU) before any training or evaluation. Its
    prefix is not ABORT, so `abort_counts` never counts it."""
    return (f"PRECONDITION method={method} scenario={scenario} seed={seed} key={key} "
            f"error={' '.join(str(error).split())}")


def abort_log_problems(log_text: str) -> list[str]:
    """ABORT lines in the restart log that cannot be read: no 40-hex freeze commit, or not the
    format `abort_line` writes. Such a line cannot be given to a freeze, so `--full` refuses
    (fail closed) and names it."""
    bad = []
    for n, line in enumerate(log_text.splitlines(), 1):
        if line.startswith("ABORT ") and _ABORT_RE.match(line) is None:
            bad.append(f"restart log line {n} is an ABORT line that cannot be read (no 40-hex "
                       f"freeze commit, or not the registered format): {line[:160]!r}")
    return bad


def abort_counts(log_text: str, freeze: str) -> dict[tuple, int]:
    """ABORT lines in the restart log recorded under the freeze commit `freeze`, per (method,
    scenario, seed, key), all as strings. A start ends at its first abort, so the count is the
    number of starts of that freeze on which the run aborted. Lines of another freeze are not
    counted (the plan reuses method, scenario, seed and key across freezes); neither are
    PRECONDITION lines (the run never executed)."""
    counts: dict[tuple, int] = {}
    for line in log_text.splitlines():
        m = _ABORT_RE.match(line)
        if m and m.group(1) == freeze:
            counts[m.groups()[1:]] = counts.get(m.groups()[1:], 0) + 1
    return counts


def abort_limit_problems(log_text: str, freeze: str) -> list[str]:
    """Why `--full` may not start under the freeze commit `freeze`: an ABORT line that cannot be
    read (`abort_log_problems`), or a planned run (C1 controls and the 280 runs) that has aborted
    on ABORT_LIMIT or more separate starts of this freeze. A run at that limit is not scored 0
    or skipped here; it is settled by a dated amendment to the registration. (A run that returns
    a crash or nan flag on every attempt is a different case: it is scored 0 automatically.)
    Pilot and M0 aborts carry other evaluation keys and are never counted; neither is a failed
    precondition check (a PRECONDITION line) or an abort recorded under another freeze."""
    bad = abort_log_problems(log_text)
    counts = abort_counts(log_text, freeze)
    for r in c1_plan() + run_plan():
        ident = (r["method"], r["scenario"], str(r["training_seed"]), str(r["evaluation_key"]))
        n = counts.get(ident, 0)
        if n >= ABORT_LIMIT:
            bad.append(
                f"run {ident[0]} {ident[1]} seed {ident[2]} (evaluation key {ident[3]}) has "
                f"aborted on {n} separate starts of freeze {str(freeze)[:7]} (limit "
                f"{ABORT_LIMIT}): a run at that limit is not scored or skipped by the harness; "
                "settle it with a dated amendment to the registration before any further run")
    return bad


def pilot_line(role: str, **kw) -> str:
    """One evidence line: ROLE key=value ... (no spaces inside values)."""
    return role + " " + " ".join(f"{k}={v}" for k, v in kw.items())


def parse_pilot(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        parts = line.split()
        if parts and parts[0] in PILOT_ROLES:
            d = {"role": parts[0]}
            d.update(p.split("=", 1) for p in parts[1:] if "=" in p)
            out.append(d)
    return out


def repeat_verdict(max_abs_param_diff: float | None, same_win_rate: bool) -> str:
    """C3 verdict: `exactly` (parameters and win rate identical), `approximately` (compared,
    not identical; descriptive only), or `not_compared` (a run had no parameters)."""
    if max_abs_param_diff is None:
        return "not_compared"
    return "exactly" if max_abs_param_diff == 0.0 and same_win_rate else "approximately"


def _ident(d: Mapping) -> tuple:
    return tuple(str(d.get(k)) for k in ("method", "scenario", "seed", "key"))


def _planned(plan: Sequence[Mapping], role: str) -> list[tuple]:
    return [(r["method"], r["scenario"], str(r["training_seed"]), str(r["evaluation_key"]))
            for r in plan if r["role"] == role]


def m0_fraction(lines: Sequence[Mapping]) -> tuple[float | None, str | None]:
    """(fraction, problem) from the M0 lines: all must carry one parseable `mem_fraction` in
    (0, 1], all equal."""
    m0 = [d for d in lines if d.get("role") == "M0"]
    raw = {d.get("mem_fraction") for d in m0}
    if len(raw) != 1 or None in raw:
        return None, f"the M0 lines do not share one mem_fraction: {sorted(map(str, raw))}"
    try:
        v = float(next(iter(raw)))
    except ValueError:
        return None, f"the M0 mem_fraction is not a number: {next(iter(raw))!r}"
    if not 0.0 < v <= 1.0:  # false for NaN as well
        return None, f"the M0 mem_fraction {v} is outside (0, 1]"
    return v, None


def memory_problems(pilot_text: str, requested) -> list[str]:
    """`--full` must run at least the memory fraction the M0 probe passed at (more memory than
    was probed is covered, less is not). `requested` is the --mem-fraction value."""
    lines = parse_pilot(pilot_text)
    if sum(1 for d in lines if d["role"] == "M0") != 4:
        return ["the pilot evidence does not have the four M0 lines to take a memory fraction from"]
    probed, why = m0_fraction(lines)
    if why:
        return [why]
    try:
        req = float(requested)
    except (TypeError, ValueError):
        return [f"--mem-fraction {requested!r} is not a number; the M0 probe passed at {probed}"]
    if not 0.0 < req <= 1.0:
        return [f"--mem-fraction {req} is outside (0, 1]"]
    if req < probed:
        return [f"--mem-fraction {req} is below the {probed} the M0 memory probe passed at: the "
                "batch would run at a budget the probe never covered"]
    return []


def pilot_problems(text: str) -> list[str]:
    """The pilot file must hold the four planned P0 lines, the C3 line (the first P0 run
    repeated) and the four planned M0 lines (memory probe), each with flag ok, a 40-hex commit
    and backend gpu, all at one commit and one driver. P0 and C3 lines carry a win rate in
    [0, 1]; M0 lines carry none. The C3 line must say `repeats=exactly` or
    `repeats=approximately` (the comparison happened; it need not be exact)."""
    lines = parse_pilot(text)
    bad = []
    if any(ln.startswith("ABORT ") for ln in text.splitlines()):
        bad.append("pilot evidence records an ABORT line: the pilot did not finish")
    if any(d["role"] == "M0" for d in lines):
        bad.extend(m for m in [m0_fraction(lines)[1]] if m)
    p0 = [d for d in lines if d["role"] == "P0"]
    c3 = [d for d in lines if d["role"] == "C3"]
    m0 = [d for d in lines if d["role"] == "M0"]
    if len(p0) != 4:
        bad.append("pilot evidence does not have exactly 4 P0 lines")
    if len(c3) != 1:
        bad.append("pilot evidence does not have exactly 1 C3 line")
    if len(m0) != 4:
        bad.append("pilot evidence does not have exactly 4 M0 lines (memory probe)")
    plan = pilot_plan()
    if sorted(_ident(d) for d in p0) != sorted(_planned(plan, "P0")):
        bad.append("the P0 lines are not the four planned runs (method, scenario, seed, key), "
                   "or a run is repeated")
    if [_ident(d) for d in c3] != _planned(plan, "C3"):
        bad.append("the C3 line is not the first planned P0 run (method, scenario, seed, key)")
    if sorted(_ident(d) for d in m0) != sorted(_planned(m0_plan(), "M0")):
        bad.append("the M0 lines are not the four planned memory probes (method, scenario, "
                   "seed, key), or a probe is repeated")
    for d in lines:
        role = d["role"]
        if d.get("flag") != "ok":
            bad.append(f"pilot {role} line is flagged {d.get('flag')!r}, not ok")
        if HEX40.match(d.get("commit", "")) is None:
            bad.append(f"pilot {role} line has no 40-hex commit")
        if d.get("backend") != "gpu":
            bad.append(f"pilot {role} line has backend={d.get('backend')!r}, not gpu")
        if role == "M0":
            if "win_rate" in d:
                bad.append("pilot M0 line records a win rate (a probe is not a result)")
            continue
        try:
            wr = float(d["win_rate"])
            if not 0.0 <= wr <= 1.0:  # false for NaN as well
                bad.append(f"pilot {role} line has win_rate {d['win_rate']} outside [0, 1]")
        except (KeyError, TypeError, ValueError):
            bad.append(f"pilot {role} line has no parseable win_rate")
        if role == "C3" and d.get("repeats") not in C3_REPEATS_OK:
            bad.append(f"pilot C3 line has repeats={d.get('repeats')!r}: the determinism "
                       f"comparison must have run (one of {C3_REPEATS_OK})")
    if len({d.get("commit") for d in lines}) > 1:
        bad.append("pilot lines are from different commits")
    drivers = {d.get("driver") for d in lines}
    if len(drivers) != 1 or None in drivers or "" in drivers:
        bad.append(f"pilot lines do not share one driver: {sorted(map(str, drivers))}")
    return bad


def pilot_commit(text: str) -> str | None:
    lines = parse_pilot(text)
    return lines[0].get("commit") if lines else None


def hook_validation_problems(text: str, same_code) -> list[str]:
    """The hook-validation evidence must have a 40-hex commit on its first line, exactly one
    line `overall: PASS` (and no `overall:` line saying anything else), and `same_code(commit)`
    must be true: the harness supplies a callable saying that experiments/b code is unchanged
    between that commit and HEAD."""
    lines = text.splitlines()
    bad = []
    m = re.search(r"\bcommit ([0-9a-f]{40})\s*$", lines[0]) if lines else None
    if m is None:
        bad.append("hook validation file has no 40-hex commit at the end of its first line")
    if sum(1 for ln in lines if ln.strip() == "overall: PASS") != 1:
        bad.append("hook validation file does not have exactly one `overall: PASS` line")
    if any(ln.startswith("overall:") and ln.strip() != "overall: PASS" for ln in lines):
        bad.append("hook validation file has an `overall:` line that is not PASS")
    if m is not None and not same_code(m.group(1)):
        bad.append(f"experiments/b code changed since the hook validation commit {m.group(1)[:7]}")
    return bad


def frozen_driver(text: str) -> str | None:
    m = re.search(r"GPU and driver:[^\n]*?\bdriver\s+(\d+(?:\.\d+)*)", text)
    return m.group(1) if m else None


def pilot_estimate_per_run(pilot_text: str) -> float | None:
    m = re.search(r"^ESTIMATE\b.*?\bper_run_s=(\S+)", pilot_text, re.MULTILINE)
    try:
        return float(m.group(1)) if m else None
    except ValueError:
        return None


def pilot_frozen_problems(prereg_text: str, pilot_text: str) -> list[str]:
    """Cross-checks between the frozen values and the pilot evidence: the pilot ran on the frozen
    driver, and the frozen wall-clock per run agrees with the pilot's ESTIMATE line within one
    second (and is positive)."""
    bad = []
    drv = frozen_driver(prereg_text)
    seen = {d.get("driver") for d in parse_pilot(pilot_text)}
    if drv is None:
        bad.append("no driver version in the frozen GPU and driver line")
    elif seen != {drv}:
        bad.append(f"pilot driver {sorted(map(str, seen))} is not the frozen driver {drv}")
    est = pilot_estimate_per_run(pilot_text)
    raw = frozen_value(prereg_text, 3)
    try:
        wall = float(str(raw).rstrip("s"))
    except ValueError:
        wall = None
    if wall is None or not math.isfinite(wall) or not wall > 0:
        bad.append(f"frozen pilot wall-clock is not a positive number ({raw!r})")
    elif est is None:
        bad.append("pilot evidence has no ESTIMATE per_run_s to check the frozen wall-clock")
    elif not math.isfinite(est) or not est > 0:
        bad.append(f"pilot ESTIMATE per_run_s is not a finite positive number ({est})")
    elif abs(wall - est) > 1.0:
        bad.append(f"frozen pilot wall-clock {wall} disagrees with the pilot ESTIMATE {est} "
                   "by more than 1 second")
    return bad


def batch_estimate(p0_wallclock_s: Sequence[float], eval_s: Sequence[float]) -> dict:
    """Total-batch estimate from the pilot: 280 runs at the mean P0 wall-clock plus 14 C1
    evaluations at the mean evaluation-only time. 2s3z is a mid-size scenario; larger ones
    (27m_vs_30m) cost more, so treat this as a lower-end guess."""
    per_run = sum(p0_wallclock_s) / len(p0_wallclock_s)
    per_eval = sum(eval_s) / len(eval_s)
    total = TOTAL_RUNS * per_run + len(SCENARIOS) * per_eval
    return {"per_run_s": per_run, "per_c1_s": per_eval, "total_s": total,
            "total_h": total / 3600.0}


def freeze_problems(prereg_text: str, vendor_dir: Path, pilot_file: Path | None,
                    require_frozen: bool = True, require_pilot: bool = True,
                    hook_file: Path | None = None, same_code=None) -> list[str]:
    """Reasons `--full` must refuse (empty = may run). `--full` uses the defaults. Git-state
    checks (`tree_problems`, `dirty_problems`) are added by the harness, which can call git.
    The pilot evidence and the hook-validation evidence (`hook_file`, checked with
    `hook_validation_problems(text, same_code)`) are both required with `require_pilot`."""
    bad = []
    first = prereg_text.splitlines()[0] if prereg_text.strip() else ""
    if require_frozen and TITLE_RE.match(first) is None:
        bad.append("title is not `# B0: ... (FROZEN YYYY-MM-DD)`: not frozen")
    placeholders = PLACEHOLDER in prereg_text
    if placeholders:
        n = prereg_text.count(PLACEHOLDER)
        bad.append(f"{PLACEHOLDER} remains in the pre-registration ({n} occurrences)")
    elif require_frozen:
        bad.extend(frozen_values_problems(prereg_text))
    bad.extend(check_vendor(vendor_dir))
    if require_pilot:
        if hook_file is None or not Path(hook_file).is_file():
            bad.append("hook validation evidence does not exist")
        elif same_code is None:
            bad.append("hook validation cannot be checked against the code state")
        else:
            bad.extend(hook_validation_problems(
                Path(hook_file).read_text(encoding="utf-8"), same_code))
        if pilot_file is None or not Path(pilot_file).is_file() \
                or Path(pilot_file).stat().st_size == 0:
            bad.append("pilot evidence (P0 and C3) does not exist")
        else:
            ptext = Path(pilot_file).read_text(encoding="utf-8")
            bad.extend(pilot_problems(ptext))
            if require_frozen and not placeholders:
                bad.extend(pilot_frozen_problems(prereg_text, ptext))
    return bad


# ---------------------------------------------------------------- C4 per-episode sidecar

C4_COLUMNS = ("episode", "allies_alive", "enemies_alive", "episode_length", "ally_wall_dead",
              "enemy_wall_dead")


def c4_sidecar_name(method: str, scenario: str, seed: int, key: int) -> str:
    return f"{method}_{scenario}_seed{seed}_key{key}.csv"


def c4_csv(allies, enemies, length, ally_wall, enemy_wall) -> str:
    """Per-episode end states as CSV text (sequences of equal length)."""
    lines = [",".join(C4_COLUMNS)]
    for i, row in enumerate(zip(allies, enemies, length, ally_wall, enemy_wall)):
        lines.append(f"{i}," + ",".join(str(int(v)) for v in row))
    return "\n".join(lines) + "\n"


def outcome_counts(allies, enemies, finished) -> dict:
    """Win / loss / draw / timeout counts from end states (independent of the wrapper count).
    Win = all enemies dead and an ally alive (SMAX pays the won-battle bonus only then);
    draw = both teams dead; timeout = both alive (step limit)."""
    a, e, f = np.asarray(allies), np.asarray(enemies), np.asarray(finished, dtype=bool)
    return {
        "wins": int(np.sum((e == 0) & (a > 0) & f)), "losses": int(np.sum((a == 0) & (e > 0) & f)),
        "draws": int(np.sum((a == 0) & (e == 0) & f)),
        "timeouts": int(np.sum((a > 0) & (e > 0) & f)),
    }


C4_METHODS = METHODS + (CONTROL_METHOD,)
C4_LIST_KEYS = ("missing_sidecars", "mismatched_sidecars", "ignored_files")


def expected_c4_sidecars(rows: Sequence[Mapping]) -> dict[str, Mapping]:
    """The sidecars the results rows say must exist: name -> row, for every row with flag `ok`
    whose scenario is a C4 scenario, for the trained methods and the random control. The rows
    decide which sidecars count; a file on disk that no such row names is not evidence."""
    out = {}
    for r in rows:
        try:
            if r["crash_nan_flag"] != "ok" or r["scenario"] not in C4_SCENARIOS \
                    or r["method"] not in C4_METHODS:
                continue
            name = c4_sidecar_name(r["method"], r["scenario"], int(r["training_seed"]),
                                   int(r["evaluation_key"]))
        except (KeyError, TypeError, ValueError):
            continue
        out[name] = r
    return out


def _parse_sidecar(text: str) -> list[tuple[int, int, int, int]]:
    """(ally, enemy, ally_wall, enemy_wall) per episode; ValueError on any malformed content."""
    lines = text.strip().splitlines()
    if not lines or lines[0].split(",") != list(C4_COLUMNS):
        raise ValueError(f"columns are not {C4_COLUMNS}")
    eps = []
    for ln in lines[1:]:
        _, ally, enemy, _, aw, ew = (int(v) for v in ln.split(","))
        eps.append((ally, enemy, aw, ew))
    return eps


def c4_summary(rows: Sequence[Mapping], files: Mapping[str, str],
               on_disk: Sequence[str] | None = None,
               unreadable: Mapping[str, str] | None = None) -> dict:
    """Per scenario and method (the random control as its own method), pooled over the sidecar
    files the results rows expect (`expected_c4_sidecars`): episode counts, the outcome mix from
    end states (win: all enemies dead and an ally alive; loss; draw: both dead; timeout: both
    alive), the mix of wins by margin (allies left alive), the win rate recomputed from the
    sidecars, and the boundary proxy (units dead on the map boundary, which cannot tell a wall
    kill from a damage kill at the wall): mean per episode for each side and the number of wins
    with at least one enemy boundary death. Each expected file is checked against its row: its
    episode count must equal the row's `episodes` and its win count the row's `wins`. Never
    raises on a file problem. Besides the per-scenario entries (keys are strings, JSON-ready) it
    returns `missing_sidecars` (expected, not on disk), `mismatched_sidecars` (disagree with
    their row; excluded from the pooled numbers; reasons in `mismatch_detail`) and
    `ignored_files` (on disk, not expected: stale attempts or unknown names). `files` holds the
    text of the expected sidecars that could be read; `on_disk` is every sidecar name present
    (default: the keys of `files`), so a stale file is listed without ever being opened;
    `unreadable` maps an expected name to its read or decoding error, reported as a mismatch."""
    expected = expected_c4_sidecars(rows)
    on_disk = list(files) if on_disk is None else list(on_disk)
    unreadable = dict(unreadable or {})
    acc: dict = {}
    missing, mismatched, detail = [], [], {}
    for name in sorted(expected):
        if name in unreadable:
            mismatched.append(name)
            detail[name] = f"unreadable: {unreadable[name]}"
            continue
        if name not in files:
            missing.append(name)
            continue
        row = expected[name]
        try:
            eps = _parse_sidecar(files[name])
            want_n, want_w = int(row["episodes"]), int(row["wins"])
        except (ValueError, TypeError) as exc:
            mismatched.append(name)
            detail[name] = f"unreadable: {exc}"
            continue
        wins = sum(1 for ally, enemy, _, _ in eps if enemy == 0 and ally > 0)
        if len(eps) != want_n or wins != want_w:
            mismatched.append(name)
            detail[name] = (f"sidecar has {len(eps)} episodes and {wins} wins, the row says "
                            f"{want_n} and {want_w}")
            continue
        a = acc.setdefault(row["scenario"], {}).setdefault(row["method"], {
            "runs": 0, "episodes": 0, "wins": 0, "losses": 0, "draws": 0, "timeouts": 0,
            "win_margin_counts": {}, "ally_boundary_dead": 0, "enemy_boundary_dead": 0,
            "wins_with_enemy_boundary_death": 0})
        a["runs"] += 1
        for ally, enemy, aw, ew in eps:
            a["episodes"] += 1
            a["ally_boundary_dead"] += aw
            a["enemy_boundary_dead"] += ew
            if enemy == 0 and ally > 0:
                a["wins"] += 1
                k = str(ally)
                a["win_margin_counts"][k] = a["win_margin_counts"].get(k, 0) + 1
                a["wins_with_enemy_boundary_death"] += int(ew > 0)
            elif ally == 0 and enemy > 0:
                a["losses"] += 1
            elif ally == 0 and enemy == 0:
                a["draws"] += 1
            else:
                a["timeouts"] += 1
    out: dict = {}
    for scen, per in acc.items():
        for method, a in per.items():
            n = a["episodes"]
            wm = sum(int(k) * v for k, v in a["win_margin_counts"].items())
            out.setdefault(scen, {})[method] = {
                **a,
                "win_rate_from_sidecars": a["wins"] / n if n else 0.0,
                "mean_allies_left_in_wins": wm / a["wins"] if a["wins"] else None,
                "ally_boundary_dead_per_episode": a["ally_boundary_dead"] / n if n else 0.0,
                "enemy_boundary_dead_per_episode": a["enemy_boundary_dead"] / n if n else 0.0,
            }
    out["missing_sidecars"] = missing
    out["mismatched_sidecars"] = mismatched
    out["mismatch_detail"] = detail
    out["ignored_files"] = sorted(n for n in on_disk if n not in expected)
    return out


def to_jsonable(obj):
    """Plain-Python copy of a summary: numpy scalars and arrays become floats, ints and lists,
    tuples become lists, keys become strings, NaN and infinities become None."""
    if isinstance(obj, Mapping):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, np.ndarray):
        return to_jsonable(obj.tolist())
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, np.generic):
        return to_jsonable(obj.item())
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    return obj


def summary_json(summary: Mapping, c4: Mapping) -> str:
    """The `summarise` output plus the C4 summary, as JSON text with sorted keys."""
    return json.dumps(to_jsonable({"summary": summary, "c4": c4}), sort_keys=True, indent=2) + "\n"
