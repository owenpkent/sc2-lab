"""One tall results board PNG: A1 baseline, v5 development games, human benchmark, game lengths.

Usage: uv run python scripts/report/results_board.py --benchmark-csv <pvt_timings.csv> [--out FILE]

Reads experiments/LEARNINGS.md (finding 1), the A1 full summary (per-map splits), notes/plans/bot_v5_devgames.md (two 2026-12-04
sections) and the human benchmark CSV. No numbers are hardcoded. The benchmark rule matches
summarize_pvt_batch.py: status ok, observed race Protoss, median and inclusive quartiles.
"""
# ruff: noqa: E501
from __future__ import annotations

import argparse
import csv
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEARNINGS = ROOT / "experiments" / "LEARNINGS.md"
A1_SUMMARY = ROOT / "experiments" / "a" / "_evidence" / "a1_full_summary.txt"
DEVLOG = ROOT / "notes" / "plans" / "bot_v5_devgames.md"
DEFAULT_OUT = ROOT / "notes" / "figures" / "results_board_2026-12-04.png"

# okstudio arctic palette, as in scripts/replay_view/render.py
BG, PANEL, GRID, AXIS = "#0c1118", "#131c29", "#233245", "#5d7087"
INK, MUTED, ACCENT = "#e2ecf5", "#7f93a8", "#35c4d7"
LOSS, WARN, S1, S4 = "#ff6f85", "#ff9f43", "#5b9cff", "#a193ff"
LOSS_MUTED = "#8a3a4a"

LEVELS = {1: "VeryEasy", 2: "Easy", 3: "Medium", 4: "MediumHard", 5: "Hard", 6: "Harder", 7: "VeryHard"}
FLAG_ORDER = ["defense", "gas", "waves", "natural", "third"]


def parse_learnings(text: str) -> tuple[dict[int, tuple[int, int, float, float]], int]:
    """Finding 1: {level: (wins, games, lo, hi)} and the registered bar in wins."""
    start = text.index("### 1.")
    m = re.search(r"\n### \d+\.", text[start + 5:])
    body = text[start: start + 5 + m.start()] if m else text[start:]
    body = re.sub(r"\s+", " ", body)
    out: dict[int, tuple[int, int, float, float]] = {}
    for lv, w, n, lo, hi in re.findall(r"level (\d), (\d+)/(\d+) \[([\d.]+), ([\d.]+)\]", body):
        out.setdefault(int(lv), (int(w), int(n), float(lo), float(hi)))
    bar = re.search(r"(\d+)-win bar", body)
    return out, int(bar.group(1)) if bar else 32


def parse_map_split(text: str) -> tuple[dict[int, list[tuple[str, int, int, float, float]]], set[int]]:
    """Per-map splits from the A1 full summary: ({level: [(map, wins, games, lo, hi), ...]}, map-dependent levels).

    Reads lines like `level 4: pooled 35/50 [..]; Simple64 12/25 [..]; AcropolisLE 23/25 [..]; MAP-DEPENDENT`.
    AcropolisLE is listed first, whatever the source order. The flag is the source's own marker.
    """
    item = r"(\w+) (\d+)/(\d+) \[([\d.]+), ([\d.]+)\]"
    out: dict[int, list[tuple[str, int, int, float, float]]] = {}
    dep: set[int] = set()
    for line in text.splitlines():
        m = re.match(r"level (\d): pooled \d+/\d+ \[[\d.]+, [\d.]+\]; (.*)$", line.strip())
        if not m:
            continue
        maps = [(nm, int(w), int(n), float(lo), float(hi)) for nm, w, n, lo, hi in re.findall(item, m.group(2))]
        if not maps:
            continue
        out.setdefault(int(m.group(1)), sorted(maps, key=lambda t: t[0] != "AcropolisLE"))
        if "MAP-DEPENDENT" in m.group(2):
            dep.add(int(m.group(1)))
    return out, dep


def mmss_to_s(t: str) -> float | None:
    m = re.fullmatch(r"(\d+):(\d{2})", t.strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _rows(section: str) -> list[list[str]]:
    rows = []
    for line in section.splitlines():
        if re.match(r"\|\s*\d+\s*\|", line):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
    return rows


def parse_devlog(text: str) -> dict[int, dict]:
    """Games from the 2026-12-04 sections: flags, map, seed, result, length_s, natural, probes."""
    games: dict[int, dict] = {}
    for title in ("## Combat fixes (2026-12-04)", "## Economy switches (2026-12-04)"):
        i = text.index(title)
        j = text.find("\n## ", i + 5)
        sec = text[i: j if j > 0 else len(text)]
        for c in _rows(sec):
            n = int(c[0])
            if len(c) >= 12:
                mp = re.match(r"(.+?)\s+(\d+)$", c[2])
                res, ln = [x.strip() for x in c[3].split("/")]
                games[n] = {
                    "n": n,
                    "flags": [f.strip() for f in c[1].split("+")] if c[1] != "none" else [],
                    "map": mp.group(1), "seed": int(mp.group(2)),
                    "result": res, "length_s": mmss_to_s(ln),
                    "section": "combat" if "Combat" in title else "economy",
                }
        for c in _rows(sec):
            if len(c) == 6:
                g = games[int(c[0])]
                nat = [mmss_to_s(x) for x in c[1].split("/")]
                g["nat_start"], g["nat_done"] = nat[0], (nat[1] if len(nat) > 1 else None)
                pr = c[3].split(" / ")[0]
                g["probes"] = [None if p.strip() == "n/a" else int(p) for p in pr.split(",")]
    return games


def flag_label(flags: list[str]) -> str:
    return " + ".join(flags) if flags else "no flags"


# --- human benchmark, same rules as summarize_pvt_batch.py ---
NAN = float("nan")
BENCH_KEYS = ["natural_start_t", "natural_complete_t", "workers_3min", "workers_5min", "workers_8min"]
BENCH_COLUMNS = ["stratum", "status", "observed_race", *BENCH_KEYS]


def quartiles(vals: list[float]) -> tuple[float, float, float]:
    """Inclusive quartiles; an empty group is (nan, nan, nan), drawn as absent with n=0."""
    if not vals:
        return NAN, NAN, NAN
    q = statistics.quantiles(vals, n=4, method="inclusive") if len(vals) > 1 else [vals[0]] * 3
    return q[0], statistics.median(vals), q[2]


def read_benchmark(csv_path: Path) -> list[dict]:
    """Read the CSV once into memory. Raises ValueError if not the timings format."""
    with csv_path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in BENCH_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{csv_path.name} is not the PvT timings format, missing columns: {', '.join(missing)}")
        return list(reader)


def _usable(r: dict, s: str) -> bool:
    return r["stratum"] == s and r["status"] == "ok" and r.get("observed_race") == "Protoss"


def human_stats(rows: list[dict], name: str = "benchmark CSV") -> dict[str, dict[str, tuple[float, float, float, int]]]:
    """Benchmark quartiles per stratum and metric, from rows already read."""
    out: dict[str, dict] = {}
    for s in ("A", "B"):
        ok = [r for r in rows if _usable(r, s)]
        out[s] = {}
        for k in BENCH_KEYS:
            try:
                v = [float(r[k]) for r in ok if (r.get(k) or "").strip() != ""]
            except ValueError as e:
                raise ValueError(f"{name} column {k} has a non-numeric value: {e}") from e
            out[s][k] = (*quartiles(v), len(v))
    return out


def rows_used(rows: list[dict]) -> int:
    """Rows that enter a stratum (status ok, observed Protoss, stratum A or B)."""
    return sum(_usable(r, "A") or _usable(r, "B") for r in rows)


def v5_stats(games: dict[int, dict], natural: bool) -> dict[str, tuple[float, float, float, int]]:
    gs = [g for g in games.values() if g["section"] == "economy" and ("natural" in g["flags"]) == natural]
    cols = {
        "natural_start_t": [g.get("nat_start") for g in gs],
        "natural_complete_t": [g.get("nat_done") for g in gs],
        "workers_3min": [g.get("probes", [None] * 3)[0] for g in gs],
        "workers_5min": [g.get("probes", [None] * 3)[1] for g in gs],
        "workers_8min": [g.get("probes", [None] * 3)[2] for g in gs],
    }
    out = {}
    for k, v in cols.items():
        v = [float(x) for x in v if x is not None]
        out[k] = (*quartiles(v), len(v))
    return out


def wilson_center(w: int, n: int) -> float:
    return w / n


def draw(learn, bar, games, human, v5off, v5on, out: Path, split=None, bench_label="benchmark CSV", map_dep=None) -> None:
    split = split or {}
    map_dep = map_dep or set()
    import random

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": AXIS,
                         "font.size": 14})
    fig = plt.figure(figsize=(24, 13.5), dpi=100, facecolor=BG)
    gs = fig.add_gridspec(2, 2, width_ratios=[1, 1.08], left=0.05, right=0.985, top=0.9,
                          bottom=0.085, wspace=0.16, hspace=0.42)

    def title(spec, t, sub, x=None):
        pos = spec.get_position(fig) if hasattr(spec, "colspan") else spec.get_position()
        x0 = pos.x0 if x is None else x
        fig.text(x0, pos.y1 + 0.043, t, fontsize=22, fontweight="bold", color=INK, va="bottom")
        fig.text(x0, pos.y1 + 0.012, sub, fontsize=14, color=MUTED, va="bottom")

    def style(ax):
        ax.set_facecolor(PANEL)
        for sp in ax.spines.values():
            sp.set_color(GRID)
        ax.tick_params(colors=INK, labelsize=14)

    # ---- panel 1 (top left)
    ax = fig.add_subplot(gs[0, 0])
    style(ax)
    ax.grid(axis="y", color=GRID, lw=1)
    lv = sorted(learn)
    games_per = learn[lv[0]][1]
    for i in lv:
        w, n, lo, hi = learn[i]
        col = ACCENT if w >= bar else LOSS
        ax.vlines(i, lo, hi, color=col, lw=5, zorder=3)
        ax.plot([i], [w / n], "o", ms=14, color=col, mec=BG, mew=2, zorder=4)
        # pooled label above the interval; the per-map numbers sit in two rows at the top
        ax.text(i, hi + 0.025, f"{w}/{n}", color=INK, fontsize=15, fontweight="bold",
                ha="center", va="bottom", zorder=6, bbox={"fc": PANEL, "ec": "none", "pad": 1.5})
    # per-map split at every level: thin line per map, small marker with its Wilson interval
    for si, (row_y, mname) in enumerate(((1.26, "AcropolisLE"), (1.17, "Simple64"))):
        xs, ys = [], []
        for i in lv:
            part = {m[0]: m for m in split.get(i, [])}.get(mname)
            if part is None:
                continue
            _, mw, mn, mlo, mhi = part
            x = i + (-0.2 if si == 0 else 0.2)
            mcol = ACCENT if mw / mn >= bar / n else LOSS
            ax.vlines(x, mlo, mhi, color=mcol, lw=2.5, alpha=0.8, zorder=3)
            ax.plot([x], [mw / mn], "D" if si == 0 else "s", ms=7, color=mcol, mec=BG, mew=1.2, zorder=4)
            ax.text(i, row_y, f"{mw}/{mn}", color=MUTED, fontsize=13, ha="center", va="center")
            xs.append(x)
            ys.append(mw / mn)
        if xs:
            ax.plot(xs, ys, color=AXIS, lw=1, ls="-" if si == 0 else ":", zorder=2)
            ax.text(0.32, row_y, mname.replace("LE", ""), color=MUTED, fontsize=13, ha="right", va="center")
    ax.axhline(bar / games_per, color=WARN, ls="--", lw=2.5, zorder=2)
    ax.text(7.55, bar / games_per + 0.025, f"bar {bar}/{games_per}", color=WARN, fontsize=14,
            ha="right", va="bottom")
    ax.set_xticks(lv, [f"{i}\n{LEVELS[i]}" for i in lv])
    ax.set_xlim(-0.55, 7.6)
    ax.set_ylim(0, 1.32 if split else 1.08)
    ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    ax.set_ylabel("win rate", fontsize=14)
    note = "; map split per level" + "".join(f", map-dependent at level {i}" for i in sorted(map_dep))
    title(gs[0, 0], "Banked: v4 vs built-in Terran (A1)", f"{games_per} games per level, 95% Wilson{note}")

    # ---- panel 2 (top right): grid
    ax = fig.add_subplot(gs[0, 1])
    ax.set_facecolor(BG)
    for sp in ax.spines.values():
        sp.set_visible(False)
    colkey = [("Acropolis", 321), ("Simple64", 642), ("Simple64", 643)]

    def mapkey(g):
        return ("Acropolis" if g["map"].lower().startswith("acropolis") else g["map"], g["seed"])

    groups = []
    for sec, name in (("combat", "combat switches (37 to 60)"), ("economy", "economy switches (61 to 73)")):
        order: list[str] = []
        by: dict[str, list[dict]] = {}
        for g in sorted(games.values(), key=lambda g: g["n"]):
            if g["section"] != sec:
                continue
            k = flag_label(g["flags"])
            if k not in by:
                by[k] = []
                order.append(k)
            by[k].append(g)
        groups.append((name, [(k, by[k]) for k in order]))
    nrows = sum(len(r) for _, r in groups) + len(groups)
    ax.set_xlim(-4.3, 3)
    ax.set_ylim(nrows + 0.1, -1.6)
    ax.set_xticks([])
    ax.set_yticks([])
    for j, (m, sd) in enumerate(colkey):
        ax.text(j + 0.5, -0.05, f"{m}\n{sd}", ha="center", va="bottom", fontsize=14,
                fontweight="bold", color=INK)
    y = 0.0
    for name, rows in groups:
        ax.text(-4.25, y + 0.5, name, fontsize=15, fontweight="bold", color=ACCENT, va="center")
        ax.hlines(y + 0.98, -4.3, 3, color=ACCENT, lw=2)
        y += 1
        for label, gl in rows:
            ax.text(-0.08, y + 0.5, label, ha="right", va="center", fontsize=14, color=INK)
            for g in gl:
                j = colkey.index(mapkey(g))
                res = g["result"]
                col = ACCENT if res == "Victory" else (LOSS_MUTED if res == "Defeat" else AXIS)
                ax.add_patch(Rectangle((j + 0.03, y + 0.06), 0.94, 0.88, fc=col, ec=BG, lw=2))
                t = g["length_s"]
                ax.text(j + 0.5, y + 0.5, f"#{g['n']} {int(t) // 60}:{int(t) % 60:02d}",
                        ha="center", va="center", fontsize=14,
                        color=BG if res == "Victory" else INK,
                        fontweight="bold" if res == "Victory" else "normal")
            y += 1
    gl_all = list(games.values())
    wins = sum(g["result"] == "Victory" for g in gl_all)
    crashes = sum(g["result"] not in ("Victory", "Defeat") for g in gl_all)
    title(gs[0, 1], f"v5 games {min(games)} to {max(games)} vs VeryHard Terran",
          f"Dev seeds, single games: {wins} win in {len(gl_all)}"
          + (f", {crashes} crashed" if crashes else "") + ". Red = defeat, cyan = victory.")

    # ---- panel 3 (bottom left): small multiples
    sub = gs[1, 0].subgridspec(3, 3, hspace=0.7, wspace=0.12, height_ratios=[0.22, 1, 1])
    metrics = [("natural_start_t", "Natural started (min)", True),
               ("natural_complete_t", "Natural done (min)", True),
               ("workers_3min", "Probes 3:00", False),
               ("workers_5min", "Probes 5:00", False),
               ("workers_8min", "Probes 8:00", False)]
    series = [("Human A", human["A"], S1), ("Human B", human["B"], S4),
              ("v5 late", v5off, LOSS), ("v5 early", v5on, ACCENT)]
    for idx, (key, name, is_t) in enumerate(metrics):
        r, c = divmod(idx, 3)
        a = fig.add_subplot(sub[r + 1, c])
        style(a)
        a.grid(axis="x", color=GRID, lw=1)
        sc = 1 / 60 if is_t else 1
        for yi, (lab, d, col) in enumerate(series):
            q1, med, q3, n = d[key]
            if n == 0:
                continue  # absent group: no mark, n=0 label below
            a.hlines(yi, q1 * sc, q3 * sc, color=col, lw=7, zorder=3)
            a.plot([med * sc], [yi], "o", ms=13, color=col, mec=BG, mew=2, zorder=4)
        vals = [v * sc for _, d, _ in series if d[key][3] > 0 for v in d[key][:3]]
        lo, hi = (min(vals), max(vals)) if vals else (0.0, 1.0)
        pad = (hi - lo) * 0.1 or 1
        a.set_xlim(lo - pad, hi + pad * 4.5)
        for yi, (lab, d, col) in enumerate(series):
            a.text(0.99, yi, f"n={d[key][3]}", transform=a.get_yaxis_transform(), ha="right",
                   va="center", fontsize=13, color=MUTED)
        a.set_ylim(3.6, -0.6)
        if c == 0:
            a.set_yticks(range(4), [s[0] for s in series], fontsize=14)
        else:
            a.set_yticks([])
        a.set_title(name, loc="left", fontsize=15, fontweight="bold", color=INK, pad=5)
        a.tick_params(axis="x", labelsize=13)
    lg = fig.add_subplot(sub[2, 2])
    lg.axis("off")
    lg.text(0.0, 0.95, "A: Acropolis LE\nB: other maps\nlate: natural off\nearly: natural on",
            fontsize=14, color=MUTED, va="top")
    title(gs[1, 0], "Economy: v5 vs human Protoss (MMR 4500+)",
          "Dot = median, bar = interquartile range")

    # ---- panel 4 (bottom right): strip
    ax = fig.add_subplot(gs[1, 1])
    style(ax)
    ax.grid(axis="x", color=GRID, lw=1)
    cats = [("combat", lambda g: g["section"] == "combat"),
            ("economy,\nnatural off", lambda g: g["section"] == "economy" and "natural" not in g["flags"]),
            ("economy,\nnatural on", lambda g: g["section"] == "economy" and "natural" in g["flags"])]
    rnd = random.Random(7)
    for yi, (lab, f) in enumerate(cats):
        sel = [g for g in games.values() if f(g)]
        for g in sel:
            yy = yi + rnd.uniform(-0.22, 0.22)
            x = g["length_s"] / 60
            if g["result"] == "Victory":
                ax.plot([x], [yy], "*", ms=28, color=ACCENT, mec=BG, mew=1.5, zorder=5)
            else:
                ax.plot([x], [yy], "o", ms=12, color=LOSS, mec=BG, mew=1.5, alpha=0.9, zorder=4)
        ax.text(0.99, yi + 0.38, f"n={len(sel)}", transform=ax.get_yaxis_transform(), ha="right",
                va="center", fontsize=13, color=MUTED)
    ax.set_yticks(range(3), [c[0] for c in cats], fontsize=14)
    ax.set_ylim(2.6, -0.6)
    ax.set_xlabel("game length (minutes)", fontsize=14)
    ax.legend(handles=[Line2D([], [], marker="*", ls="", ms=20, color=ACCENT, label="Victory"),
                       Line2D([], [], marker="o", ls="", ms=10, color=LOSS, label="Defeat")],
              loc="upper right", bbox_to_anchor=(0.9, 0.97), frameon=False, fontsize=14,
              labelcolor=INK)
    title(gs[1, 1], f"Game length, games {min(games)} to {max(games)}", "One mark per game")

    fig.text(0.05, 0.012, f"Sources: LEARNINGS.md finding 1, bot_v5_devgames.md, {bench_label}. "
             "Generated by scripts/report/results_board.py.", fontsize=13, color=MUTED, va="bottom")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=100, facecolor=BG)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--benchmark-csv", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    a = ap.parse_args()
    if not a.benchmark_csv.is_file():
        print(f"abstain: benchmark CSV not found: {a.benchmark_csv}", file=sys.stderr)
        return 2
    learn, bar = parse_learnings(LEARNINGS.read_text(encoding="utf-8"))
    if sorted(learn) != list(range(1, 8)):
        print(f"abstain: expected levels 1 to 7 in finding 1, got {sorted(learn)}", file=sys.stderr)
        return 2
    games = parse_devlog(DEVLOG.read_text(encoding="utf-8"))
    if sorted(games) != list(range(37, 74)):
        print("abstain: expected games 37 to 73 in the development log", file=sys.stderr)
        return 2
    try:
        rows = read_benchmark(a.benchmark_csv)
        human = human_stats(rows, a.benchmark_csv.name)
    except (ValueError, UnicodeDecodeError, csv.Error) as e:
        print(f"abstain: {e}", file=sys.stderr)
        return 2
    try:
        split, map_dep = parse_map_split(A1_SUMMARY.read_text(encoding="utf-8"))
    except OSError as e:
        print(f"abstain: A1 summary not readable: {e}", file=sys.stderr)
        return 2
    if sorted(split) != sorted(learn):
        print(f"abstain: A1 summary map splits cover levels {sorted(split)}, finding 1 has {sorted(learn)}", file=sys.stderr)
        return 2
    draw(learn, bar, games, human, v5_stats(games, False), v5_stats(games, True), a.out,
         split=split, map_dep=map_dep,
         bench_label=f"{a.benchmark_csv.name} ({len(rows)} rows read, {rows_used(rows)} used)")
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
