"""One tall results board PNG: A1 baseline, v5 development games, human benchmark, game lengths.

Usage: uv run python scripts/report/results_board.py --benchmark-csv <pvt_timings.csv> [--out FILE]

Reads experiments/LEARNINGS.md (finding 1), notes/plans/bot_v5_devgames.md (two 2026-12-04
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
def quartiles(vals: list[float]) -> tuple[float, float, float]:
    q = statistics.quantiles(vals, n=4, method="inclusive") if len(vals) > 1 else [vals[0]] * 3
    return q[0], statistics.median(vals), q[2]


def human_stats(csv_path: Path) -> dict[str, dict[str, tuple[float, float, float, int]]]:
    with csv_path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    keys = ["natural_start_t", "natural_complete_t", "workers_3min", "workers_5min", "workers_8min"]
    out: dict[str, dict] = {}
    for s in ("A", "B"):
        ok = [r for r in rows if r["stratum"] == s and r["status"] == "ok"
              and r.get("observed_race") == "Protoss"]
        out[s] = {}
        for k in keys:
            v = [float(r[k]) for r in ok if r[k] != ""]
            out[s][k] = (*quartiles(v), len(v))
    return out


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


def draw(learn, bar, games, human, v5off, v5on, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch, Rectangle

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": INK,
                         "xtick.color": INK, "ytick.color": INK, "axes.edgecolor": AXIS,
                         "font.size": 15})

    W, H = 16, 38
    fig = plt.figure(figsize=(W, H), dpi=100, facecolor=BG)
    gs = fig.add_gridspec(4, 1, height_ratios=[6.2, 11.5, 12.5, 6.0], hspace=0.3,
                          left=0.17, right=0.96, top=0.93, bottom=0.045)

    def title(ax, t, sub):
        y1 = (ax.get_position(fig) if hasattr(ax, "get_position") and not hasattr(ax, "plot") else ax.get_position()).y1
        fig.text(0.04, y1 + 0.0125, t, fontsize=25, fontweight="bold", color=INK, va="bottom")
        fig.text(0.04, y1 + 0.004, sub, fontsize=16, color=MUTED, va="bottom")

    def style(ax):
        ax.set_facecolor(PANEL)
        for s in ax.spines.values():
            s.set_color(GRID)
        ax.tick_params(colors=INK, labelsize=15)

    fig.text(0.04, 0.985, "StarCraft II bot results, 2026-12-04", fontsize=32, fontweight="bold",
             color=ACCENT, va="center")

    # ---- panel 1
    ax = fig.add_subplot(gs[0])
    style(ax)
    ax.grid(axis="y", color=GRID, lw=1)
    lv = sorted(learn)
    for i in lv:
        w, n, lo, hi = learn[i]
        p = w / n
        passed = w >= bar
        col = ACCENT if passed else LOSS
        ax.vlines(i, lo, hi, color=col, lw=5, zorder=3)
        ax.plot([i], [p], "o", ms=16, color=col, mec=BG, mew=2, zorder=4)
        ax.text(i + 0.14, p, f"{w}/{n}", color=INK, fontsize=17, fontweight="bold", va="center")
    ax.axhline(bar / learn[lv[0]][1], color=WARN, ls="--", lw=2.5, zorder=2)
    ax.text(7.55, bar / learn[lv[0]][1] + 0.025, f"bar {bar}/{learn[lv[0]][1]}", color=WARN,
            fontsize=16, ha="right", va="bottom")
    ax.set_xticks(lv, [f"{i}\n{LEVELS[i]}" for i in lv])
    ax.set_xlim(0.5, 7.6)
    ax.set_ylim(0, 1.08)
    ax.set_ylabel("win rate", fontsize=16)
    title(ax, "Banked: v4 bot vs built-in Terran (A1)",
          "50 games per level, 95% Wilson. The only banked result.")

    # ---- panel 2: grid
    ax = fig.add_subplot(gs[1])
    ax.set_facecolor(BG)
    for s in ax.spines.values():
        s.set_visible(False)
    cols = [("Acropolis", 321), ("Simple64", 642), ("Simple64", 643)]
    colkey = [(m, s) for m, s in cols]

    def mapkey(g):
        return ("Acropolis" if g["map"].lower().startswith("acropolis") else g["map"], g["seed"])

    groups: list[tuple[str, list[tuple[str, list[dict]]]]] = []
    for sec, name in (("combat", "combat switches (games 37 to 60)"),
                      ("economy", "economy switches (games 61 to 73)")):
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
    ax.set_xlim(-4.6, 3)
    ax.set_ylim(nrows + 0.2, -1.5)
    ax.set_xticks([])
    ax.set_yticks([])
    for j, (m, s) in enumerate(colkey):
        ax.text(j + 0.5, -0.1, f"{m}\nseed {s}", ha="center", va="bottom", fontsize=17,
                fontweight="bold", color=INK)
    y = 0.0
    for name, rows in groups:
        ax.text(-4.55, y + 0.5, name, fontsize=19, fontweight="bold", color=ACCENT, va="center")
        ax.hlines(y + 0.98, -4.6, 3, color=ACCENT, lw=2)
        y += 1
        for label, gl in rows:
            ax.text(-0.08, y + 0.5, label,
                    ha="right", va="center", fontsize=14, color=INK)
            for g in gl:
                j = colkey.index(mapkey(g))
                res = g["result"]
                col = ACCENT if res == "Victory" else (LOSS_MUTED if res == "Defeat" else AXIS)
                ax.add_patch(Rectangle((j + 0.03, y + 0.06), 0.94, 0.88, fc=col, ec=BG, lw=2))
                tc = BG if res == "Victory" else INK
                t = g["length_s"]
                ax.text(j + 0.5, y + 0.5, f"#{g['n']} {int(t) // 60}:{int(t) % 60:02d}",
                        ha="center", va="center", fontsize=15, color=tc,
                        fontweight="bold" if res == "Victory" else "normal")
            y += 1
    gl_all = list(games.values())
    wins = sum(g["result"] == "Victory" for g in gl_all)
    crashes = sum(g["result"] not in ("Victory", "Defeat") for g in gl_all)
    title(ax, f"v5 development games {min(games)} to {max(games)} vs VeryHard Terran",
          f"Exploratory single games on development seeds. {wins} win in {len(gl_all)}."
          + (f" {crashes} crashed." if crashes else ""))
    ax.legend(handles=[Patch(fc=ACCENT, label="Victory"), Patch(fc=LOSS_MUTED, label="Defeat"),
                       Patch(fc=AXIS, label="Crash")], loc="lower center",
              bbox_to_anchor=(0.6, -0.04), ncol=3, frameon=False, fontsize=15,
              labelcolor=INK)

    # ---- panel 3: small multiples
    sub = gs[2].subgridspec(4, 2, hspace=0.75, wspace=0.45, height_ratios=[0.12, 1, 1, 1])
    metrics = [("natural_start_t", "Natural Nexus started (min)", True),
               ("natural_complete_t", "Natural Nexus complete (min)", True),
               ("workers_3min", "Probes at 3:00", False),
               ("workers_5min", "Probes at 5:00", False),
               ("workers_8min", "Probes at 8:00", False)]
    series = [("Human A", human["A"], S1), ("Human B", human["B"], S4),
              ("v5 late", v5off, LOSS), ("v5 early", v5on, ACCENT)]
    for idx, (key, name, is_t) in enumerate(metrics):
        a = fig.add_subplot(sub[1 + idx // 2, idx % 2])
        style(a)
        a.grid(axis="x", color=GRID, lw=1)
        for yi, (lab, d, col) in enumerate(series):
            q1, med, q3, n = d[key]
            sc = 1 / 60 if is_t else 1
            a.hlines(yi, q1 * sc, q3 * sc, color=col, lw=8, zorder=3)
            a.plot([med * sc], [yi], "o", ms=15, color=col, mec=BG, mew=2, zorder=4)
        a.set_yticks(range(4), [f"{s[0]}  n={s[1][key][3]}" for s in series], fontsize=13)
        a.set_ylim(3.6, -0.6)
        a.set_title(name, loc="left", fontsize=17, fontweight="bold", color=INK, pad=8)
        a.tick_params(axis="x", labelsize=14)
        vals = [v for _, d, _ in series for v in d[key][:3]]
        lo, hi = min(vals) * (1 / 60 if is_t else 1), max(vals) * (1 / 60 if is_t else 1)
        pad = (hi - lo) * 0.12 or 1
        a.set_xlim(lo - pad, hi + pad)
    lg = fig.add_subplot(sub[3, 1])
    lg.axis("off")
    lg.text(0, 0.95, "Dot = median, bar = interquartile range.\nOnly games that reached the\n"
            "milestone count (n shown).\nv5 late = natural flag off.\nv5 early = natural flag on.\nHuman A = Acropolis LE,\nB = other maps.",
            fontsize=15, color=MUTED, va="top")
    title(gs[2], "Economy: v5 vs human Protoss (4.9.2, MMR 4500+)",
          "Human: all played games per stratum, never pooled. v5: development games 61 to 73.")

    # ---- panel 4: strip
    ax = fig.add_subplot(gs[3])
    style(ax)
    ax.grid(axis="x", color=GRID, lw=1)
    cats = [("combat\nswitches", lambda g: g["section"] == "combat"),
            ("economy,\nnatural off", lambda g: g["section"] == "economy" and "natural" not in g["flags"]),
            ("economy,\nnatural on", lambda g: g["section"] == "economy" and "natural" in g["flags"])]
    import random
    rnd = random.Random(7)
    for yi, (lab, f) in enumerate(cats):
        sel = [g for g in games.values() if f(g)]
        for g in sel:
            yy = yi + rnd.uniform(-0.22, 0.22)
            x = g["length_s"] / 60
            if g["result"] == "Victory":
                ax.plot([x], [yy], "*", ms=30, color=ACCENT, mec=BG, mew=1.5, zorder=5)
            else:
                ax.plot([x], [yy], "o", ms=13, color=LOSS, mec=BG, mew=1.5, alpha=0.9, zorder=4)
        ax.text(0.99, yi + 0.35, f"n={len(sel)}", transform=ax.get_yaxis_transform(), ha="right",
                va="center", fontsize=14, color=MUTED)
    ax.set_yticks(range(3), [c[0] for c in cats], fontsize=15)
    ax.set_ylim(2.6, -0.6)
    ax.set_xlabel("game length (minutes)", fontsize=16)
    ax.legend(handles=[Line2D([], [], marker="*", ls="", ms=22, color=ACCENT, label="Victory"),
                       Line2D([], [], marker="o", ls="", ms=11, color=LOSS, label="Defeat")],
              loc="upper right", bbox_to_anchor=(0.9, 0.97), frameon=False, fontsize=15, labelcolor=INK)
    title(ax, f"Game length vs VeryHard, games {min(games)} to {max(games)}",
          "Each mark is one game. Short games after an early natural are early losses.")

    fig.text(0.04, 0.008,
             "Sources: experiments/LEARNINGS.md (finding 1), notes/plans/bot_v5_devgames.md, "
             "pvt_timings_2026-12-04.csv and pvt_benchmark_summary_2026-12-04.md.\n"
             "Generated by scripts/report/results_board.py.", fontsize=12, color=MUTED, va="bottom")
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
    draw(learn, bar, games, human_stats(a.benchmark_csv), v5_stats(games, False),
         v5_stats(games, True), a.out)
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
