"""B0 pure logic: run plan, key separation, stratified bootstrap, results schema, freeze gate.

numpy only (plus the standard library), so it imports on Windows without jax. The harness
`b0_smax_ippo_vs_mappo.py` and the unit tests use it. Spec: b0_smax_ippo_vs_mappo.md.
"""
from __future__ import annotations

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
MARGIN = 0.05  # registered practical margin for D: 5 points of win rate
K2_SCENARIO = "2s3z"  # K2 is judged on this scenario only (registration, kill criteria)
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
    wholly inside [-margin, margin], whatever the PoI test says. `meaningful_difference`: H1
    holds and the interval lies wholly outside it. Otherwise `small_or_uncertain`."""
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
    if not str(row["head_commit"]).strip():
        bad.append("head_commit is empty")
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


def summarise(rows: Sequence[Mapping]) -> dict:
    """Registered primary and descriptive quantities from a complete results file, plus the kill
    criteria K1 and K2 (K3 needs the replay audit). Call once, after the last run."""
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
        "below_half": {  # descriptive: below 50 per cent is a failure to learn on SMAX
            "ippo": [s for s, v in zip(SCENARIOS, mi) if v < 0.5],
            "mappo": [s for s, v in zip(SCENARIOS, mm) if v < 0.5],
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
    if abs(e - tr) > HOOK_TOL:
        return f"|eval {e:.3f} - train {tr:.3f}| > {HOOK_TOL}"
    return None


def pilot_line(role: str, **kw) -> str:
    """One evidence line: ROLE key=value ... (no spaces inside values)."""
    return role + " " + " ".join(f"{k}={v}" for k, v in kw.items())


def parse_pilot(text: str) -> list[dict]:
    out = []
    for line in text.splitlines():
        parts = line.split()
        if parts and parts[0] in ("P0", "C3"):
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


def pilot_problems(text: str) -> list[str]:
    """The pilot file must hold 4 P0 lines and one C3 line, each with flag ok and a 40-hex
    commit, all at one commit. The C3 line must say `repeats=exactly` or `repeats=approximately`
    (the comparison happened; it need not be exact)."""
    lines = parse_pilot(text)
    bad = []
    if sum(1 for d in lines if d["role"] == "P0") != 4:
        bad.append("pilot evidence does not have exactly 4 P0 lines")
    if sum(1 for d in lines if d["role"] == "C3") != 1:
        bad.append("pilot evidence does not have exactly 1 C3 line")
    for d in lines:
        if d.get("flag") != "ok":
            bad.append(f"pilot {d['role']} line is flagged {d.get('flag')!r}, not ok")
        if HEX40.match(d.get("commit", "")) is None:
            bad.append(f"pilot {d['role']} line has no 40-hex commit")
        if d["role"] == "C3" and d.get("repeats") not in C3_REPEATS_OK:
            bad.append(f"pilot C3 line has repeats={d.get('repeats')!r}: the determinism "
                       f"comparison must have run (one of {C3_REPEATS_OK})")
    if len({d.get("commit") for d in lines}) > 1:
        bad.append("pilot lines are from different commits")
    return bad


def pilot_commit(text: str) -> str | None:
    lines = parse_pilot(text)
    return lines[0].get("commit") if lines else None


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
                    require_frozen: bool = True, require_pilot: bool = True) -> list[str]:
    """Reasons `--full` must refuse (empty = may run). `--full` uses the defaults. Git-state
    checks (`tree_problems`, `dirty_problems`) are added by the harness, which can call git."""
    bad = []
    first = prereg_text.splitlines()[0] if prereg_text.strip() else ""
    if require_frozen and TITLE_RE.match(first) is None:
        bad.append("title is not `# B0: ... (FROZEN YYYY-MM-DD)`: not frozen")
    if PLACEHOLDER in prereg_text:
        n = prereg_text.count(PLACEHOLDER)
        bad.append(f"{PLACEHOLDER} remains in the pre-registration ({n} occurrences)")
    elif require_frozen:
        bad.extend(frozen_values_problems(prereg_text))
    bad.extend(check_vendor(vendor_dir))
    if require_pilot:
        if pilot_file is None or not Path(pilot_file).is_file() \
                or Path(pilot_file).stat().st_size == 0:
            bad.append("pilot evidence (P0 and C3) does not exist")
        else:
            bad.extend(pilot_problems(Path(pilot_file).read_text(encoding="utf-8")))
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
