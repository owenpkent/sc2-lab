"""Interactive HTML page for one replay export (called from render.py, flag --no-page to skip).

One self-contained <stem>.html, opened over file:// with no network requests: the okstudio-style
tokens.css (vendored in vendor/okstudio/) is inlined, the data is embedded as JSON and the script is plain
JavaScript on canvas elements. Every control is a large click target and nothing needs the keyboard.

Embedded data is compact: neutral units (minerals, geysers) once with the sample range they were seen in,
then own and visible-enemy units per sample (about one per game second) as flat [type, x10, y10] runs.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

VENDOR = Path(__file__).resolve().parent / "vendor" / "okstudio"
NEUTRAL, ENEMY = 3, 4
SKIP = {"LARVA", "EGG"}
SAMPLE_S = 1.0


def tokens_css() -> str:
    """The vendored tokens.css with comments dropped (one holds a web-font link: no network use)."""
    css = (VENDOR / "tokens.css").read_text(encoding="utf-8")
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def sample_frames(frames: list[dict], every_s: float = SAMPLE_S) -> list[dict]:
    """About one frame per game second, always keeping the first and last."""
    if len(frames) < 2:
        return list(frames)
    dt = max(1e-9, frames[1]["t"] - frames[0]["t"])
    step = max(1, round(every_s / dt))
    out = frames[::step]
    if out[-1] is not frames[-1]:
        out.append(frames[-1])
    return out


def encode_units(sampled: list[dict], theirs: list[dict] | None = None, unseen_fn=None) -> dict:
    """Type table, neutral units once (with first and last sample index seen) and per-sample runs."""
    types: dict[str, int] = {}
    table: list[list] = []
    neutral: dict[tuple, list] = {}
    own, enemy, their, their_hidden = [], [], [], []

    def tid(name, radius, structure):
        if name not in types:
            types[name] = len(table)
            table.append([name, round(radius, 1), 1 if structure else 0])
        return types[name]

    for i, fr in enumerate(sampled):
        o, e = [], []
        for al, name, x, y, r, struct, _hp in fr["units"]:
            if name in SKIP:
                continue
            if al == NEUTRAL:
                if "MINERAL" in name or "GEYSER" in name:
                    key = (name, round(x, 1), round(y, 1))
                    if key in neutral:
                        neutral[key][5] = i
                    else:
                        neutral[key] = [name, round(x, 1), round(y, 1), round(r, 1), i, i]
                continue
            run = e if al == ENEMY else o
            run += [tid(name, r, struct), round(x * 10), round(y * 10)]
        own.append(o)
        enemy.append(e)
        t, hid = [], []
        if theirs is not None:  # the opponent's own units (alliance 1 in its export); nothing else is used
            rows = [u for u in theirs[i]["units"] if u[0] == 1 and u[1] not in SKIP]
            hidden = unseen_fn(fr, rows) if unseen_fn else rows
            for run, group in ((t, rows), (hid, hidden)):
                for _al, name, x, y, r, struct, _hp in group:
                    run += [tid(name, r, struct), round(x * 10), round(y * 10)]
        their.append(t)
        their_hidden.append(hid)
    return {"types": table, "neutral": list(neutral.values()), "own": own, "enemy": enemy,
            "their": their, "their_hidden": their_hidden}


def build_data(meta, sampled, stats, matchup, graphs, has_opp, caption, theirs=None, legend=(),
               not_extracted="", unseen_fn=None) -> dict:
    x0, y0, x1, y1 = meta.get("playable_area") or [0, 0, *meta["map_size"]]
    data = {
        "title": meta.get("map_name", ""),
        "matchup": matchup,
        "result": stats["result"] or ("partial capture, no result" if not stats["complete"]
                                      else "result not available"),
        "length": stats["length_s"],
        "complete": bool(stats["complete"]),
        "replay": meta.get("replay", ""),
        "area": [x0, y0, max(x1 - x0, y1 - y0)],
        "t": [fr["t"] for fr in sampled],
        "has_opp": has_opp,
        "caption": caption,
        "graphs": graphs,
        "has_their_units": theirs is not None,
        "legend": list(legend),
        "their_note": not_extracted,
    }
    data.update(encode_units(sampled, theirs, unseen_fn))
    return data


def write_page(out: Path, meta: dict, frames: list[dict], stats: dict, matchup: str, graph_data_fn,
               opp_frames: list[dict] | None, caption: str, opp_units: bool = False, align_fn=None,
               legend=(), not_extracted: str = "their units not extracted", unit_orders=None,
               unseen_fn=None) -> Path:
    """Write the page and return its path. graph_data_fn is render.graph_data, align_fn is
    render.exact_opponent (same-loop opponent frames, or None: then no unit overlay), unseen_fn is
    render.unseen_rows (opponent rows the bot did not see, the only ones drawn on the map)."""
    sampled = sample_frames(frames)
    graphs = graph_data_fn(sampled, opp_frames)
    theirs = align_fn(sampled, opp_frames) if opp_units and align_fn else None
    if opp_units and theirs is None:
        not_extracted = ("their units not drawn: the two exports were sampled at different loops, "
                         "re-extract with the same --every-loops")
    data = build_data(meta, sampled, stats, matchup, graphs, opp_frames is not None, caption, theirs,
                      legend, not_extracted, unseen_fn)
    data["order_own"], data["order_their"] = unit_orders or ([], [])
    blob = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
    html = (TEMPLATE.replace("/*TOKENS*/", tokens_css()).replace("/*DATA*/", blob)
            .replace("/*TITLE*/", _esc(f"{data['title']} {matchup}")))
    out = Path(out)
    out.write_text(html, encoding="utf-8")
    return out


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>/*TITLE*/</title>
<style>
/*TOKENS*/
body.ax { margin: 0; padding: 16px; }
.wrap { max-width: 1500px; margin: 0 auto; }
.top { margin-bottom: 12px; }
.top .meta { font: 14px var(--ax-font-mono); color: var(--ax-muted); margin-top: 8px; display: flex; flex-wrap: wrap; gap: 8px 24px; }
.top .meta b { color: var(--ax-ink); font-weight: 500; }
.cols { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 12px; align-items: start; }
@media (max-width: 1000px) { .cols { grid-template-columns: 1fr; } }
canvas { display: block; width: 100%; background: var(--ax-bg); }
#map { aspect-ratio: 1 / 1; cursor: default; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; align-items: center; }
.controls .ax-btn { min-height: 48px; min-width: 56px; justify-content: center; font-size: 14px; padding: 10px 16px; }
.controls .ax-btn[aria-pressed="true"] { background: var(--ax-accent); color: var(--ax-on-accent); border-color: var(--ax-accent); }
.controls .lab { font: 13px var(--ax-font-mono); color: var(--ax-muted); }
.scrub { display: flex; gap: 12px; align-items: center; margin-top: 10px; }
.scrub input[type=range] { height: 48px; margin: 0; cursor: pointer; }
.clock { font: 500 22px var(--ax-font-mono); color: var(--ax-accent); min-width: 150px; text-align: right; }
.gcard { padding: 10px 12px 8px; margin-bottom: 10px; }
.ghead { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.ro { font: 14px var(--ax-font-mono); color: var(--ax-muted); }
.ro .o { color: var(--ax-accent); }
.ro .e { color: var(--ax-s2); }
.gcanvas { height: 132px; cursor: pointer; }
.legend { display: flex; gap: 20px; font: 14px var(--ax-font-mono); margin-bottom: 10px; }
.legend span::before { content: ""; display: inline-block; width: 14px; height: 14px; margin-right: 8px; vertical-align: -2px; background: var(--c); }
.cap { font: 13px/1.4 var(--ax-font-mono); color: var(--ax-muted); margin: 6px 0 0; max-width: none; }
.units { margin-top: 12px; max-height: 360px; overflow-y: auto; }
.units table { font-size: 14px; }
.hint { font: 13px var(--ax-font-mono); color: var(--ax-muted); margin-top: 8px; }
</style>
</head>
<body class="ax">
<div class="wrap">
<div class="ax-panel top">
  <h1 id="h-title"></h1>
  <div class="meta" id="h-meta"></div>
</div>
<div class="cols">
  <div>
    <div class="ax-panel">
      <canvas id="map" width="760" height="760"></canvas>
      <div class="controls" id="controls">
        <button class="ax-btn primary" id="play" type="button">Play</button>
        <button class="ax-btn" id="back" type="button">-10 s</button>
        <button class="ax-btn" id="fwd" type="button">+10 s</button>
        <span class="lab">speed (game s per s)</span>
        <span id="speeds" style="display:contents"></span>
      </div>
      <div class="scrub">
        <input class="ax-range" id="slider" type="range" min="0" value="0" step="1" aria-label="Game time">
        <div class="clock" id="clock">0:00</div>
      </div>
      <div class="hint">Click a graph to jump to that time.</div>
      <div class="legend" id="maplegend" style="flex-wrap:wrap;margin:8px 0 0"></div>
    </div>
    <div class="ax-panel units">
      <h2>Our units at this time</h2>
      <table><thead><tr><th>Type</th><th class="num">Ours</th><th class="num">Enemy seen</th></tr></thead><tbody id="ut"></tbody></table>
    </div>
    <div class="ax-panel units">
      <h2>Their units at this time</h2>
      <p class="cap" id="their-note"></p>
      <table><thead><tr><th>Type</th><th class="num">Count</th></tr></thead><tbody id="tt"></tbody></table>
    </div>
  </div>
  <div>
    <div class="legend"><span style="--c:var(--ax-accent)">ours</span><span style="--c:var(--ax-s2)" id="leg-opp">opponent</span></div>
    <div id="graphs"></div>
    <p class="cap" id="cap"></p>
  </div>
</div>
</div>
<script id="data" type="application/json">/*DATA*/</script>
<script>
"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const NOT_REC = "not recorded, re-extract";
const css = getComputedStyle(document.documentElement);
const C = {
  accent: css.getPropertyValue("--ax-accent").trim() || "#35c4d7",
  enemy: css.getPropertyValue("--ax-s2").trim() || "#ff6f85",
  grid: css.getPropertyValue("--ax-grid").trim() || "#233245",
  muted: css.getPropertyValue("--ax-muted").trim() || "#7f93a8",
  ink: css.getPropertyValue("--ax-ink").trim() || "#e2ecf5",
  panel: css.getPropertyValue("--ax-panel").trim() || "#131c29",
  bg: css.getPropertyValue("--ax-bg").trim() || "#0c1118",
};
const N = D.t.length;
const T_END = D.t[N - 1];
function fmt(t) { t = Math.max(0, Math.floor(t)); return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0"); }
function fmtNum(v) { return v === null || v === undefined ? "n/a" : (Math.abs(v) >= 100 ? Math.round(v).toString() : (Math.round(v * 10) / 10).toString()); }

document.getElementById("h-title").textContent = D.title;
const meta = document.getElementById("h-meta");
[["Matchup", D.matchup], ["Result (our bot)", D.result], [D.complete ? "Game length" : "Captured up to", fmt(D.length)], ["Replay", D.replay]].forEach(function (kv) {
  const s = document.createElement("span");
  s.append(kv[0] + ": ");
  const b = document.createElement("b");
  b.textContent = kv[1];
  s.append(b);
  meta.append(s);
});
document.getElementById("cap").textContent = D.caption;
const ml = document.getElementById("maplegend");
D.legend.forEach(function (txt) {
  const sp = document.createElement("span");
  let c = "var(--ax-muted)";
  if (txt.indexOf("cyan") === 0) c = "var(--ax-accent)";
  else if (txt.indexOf("solid") === 0) c = "var(--ax-s2)";
  else if (txt.indexOf("faded") === 0) c = "rgba(255,111,133,0.55)";
  sp.style.setProperty("--c", c);
  sp.textContent = txt;
  ml.append(sp);
});
document.getElementById("their-note").textContent = D.has_their_units ? "" : D.their_note;
if (!D.has_opp) document.getElementById("leg-opp").textContent = "opponent (not extracted)";

// state
let time = 0, idx = 0, playing = false, speed = 4, hoverT = null, last = null;
function indexAt(t) {
  let lo = 0, hi = N - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (D.t[m] <= t) lo = m; else hi = m - 1; }
  return lo;
}

// ---- map ----
const map = document.getElementById("map");
const mctx = map.getContext("2d");
const [AX, AY, SPAN] = D.area;
function px(x) { return (x - AX) / SPAN * map.width; }
function py(y) { return map.height - (y - AY) / SPAN * map.height; }
const scale = map.width / SPAN;
function drawRun(run, colourUnit, colourStruct) {
  for (let k = 0; k < run.length; k += 3) {
    const ty = D.types[run[k]];
    const x = px(run[k + 1] / 10), y = py(run[k + 2] / 10);
    const r = Math.max(2.2, ty[1] * scale);
    mctx.fillStyle = ty[2] ? colourStruct : colourUnit;
    if (ty[2]) mctx.fillRect(x - r, y - r, 2 * r, 2 * r);
    else { mctx.beginPath(); mctx.arc(x, y, r, 0, 6.2832); mctx.fill(); }
  }
}
function drawMap() {
  mctx.fillStyle = C.panel;
  mctx.fillRect(0, 0, map.width, map.height);
  for (const n of D.neutral) {
    if (idx < n[4] || idx > n[5]) continue;
    mctx.fillStyle = n[0].indexOf("GEYSER") >= 0 ? "#3f6b5f" : "#4a6a80";
    const r = Math.max(2, n[3] * scale);
    mctx.fillRect(px(n[1]) - r, py(n[2]) - r, 2 * r, 2 * r);
  }
  if (D.has_their_units) {
    mctx.globalAlpha = 0.55;
    drawRun(D.their_hidden[idx], C.enemy, "#ff9f43");
    mctx.globalAlpha = 1;
  }
  drawRun(D.enemy[idx], C.enemy, "#ff9f43");
  drawRun(D.own[idx], "#8fe8f2", C.accent);
}

// ---- graphs ----
const gwrap = document.getElementById("graphs");
const G = D.graphs.map(function (g) {
  const card = document.createElement("div");
  card.className = "ax-panel gcard";
  const head = document.createElement("div");
  head.className = "ghead";
  const h = document.createElement("h2");
  h.textContent = g.title;
  const ro = document.createElement("span");
  ro.className = "ro";
  head.append(h, ro);
  const cv = document.createElement("canvas");
  cv.className = "gcanvas";
  card.append(head, cv);
  gwrap.append(card);
  const o = { g: g, cv: cv, ro: ro, ctx: cv.getContext("2d"), ymax: 1, L: 46, R: 8, Tp: 6, B: 18 };
  let m = 0;
  [g.ours, g.opp].forEach(function (s) { if (s) for (const v of s) if (v !== null && v > m) m = v; });
  o.ymax = m > 0 ? m * 1.08 : 1;
  cv.addEventListener("mousemove", function (e) { hoverT = timeAt(o, e); drawAll(); });
  cv.addEventListener("mouseleave", function () { hoverT = null; drawAll(); });
  cv.addEventListener("click", function (e) { seek(timeAt(o, e)); });
  return o;
});
function timeAt(o, e) {
  const r = o.cv.getBoundingClientRect();
  const x = (e.clientX - r.left) / r.width * o.cv.width;
  return Math.min(T_END, Math.max(0, (x - o.L) / (o.cv.width - o.L - o.R) * T_END));
}
function sizeCanvases() {
  const dpr = window.devicePixelRatio || 1;
  for (const o of G) {
    o.cv.width = Math.round(o.cv.clientWidth * dpr);
    o.cv.height = Math.round(o.cv.clientHeight * dpr);
    o.L = 46 * dpr; o.R = 8 * dpr; o.Tp = 6 * dpr; o.B = 18 * dpr; o.dpr = dpr;
  }
}
function drawGraph(o) {
  const ctx = o.ctx, w = o.cv.width, h = o.cv.height, dpr = o.dpr || 1;
  const x0 = o.L, x1 = w - o.R, y0 = h - o.B, y1 = o.Tp;
  ctx.fillStyle = C.bg; ctx.fillRect(0, 0, w, h);
  ctx.font = (11 * dpr) + "px ui-monospace, Menlo, monospace";
  ctx.lineWidth = 1; ctx.strokeStyle = C.grid; ctx.fillStyle = C.muted;
  ctx.textAlign = "right"; ctx.textBaseline = "middle";
  for (let k = 0; k <= 3; k++) {
    const y = y0 - (y0 - y1) * k / 3;
    ctx.beginPath(); ctx.moveTo(x0, y); ctx.lineTo(x1, y); ctx.stroke();
    ctx.fillText(fmtNum(o.ymax * k / 3), x0 - 4 * dpr, y);
  }
  ctx.textAlign = "center"; ctx.textBaseline = "top";
  const step = T_END > 1200 ? 300 : 120;
  for (let t = 0; t <= T_END; t += step) {
    const x = x0 + (x1 - x0) * t / T_END;
    ctx.fillText(fmt(t), x, y0 + 3 * dpr);
  }
  function line(series, colour) {
    ctx.strokeStyle = colour; ctx.lineWidth = 2 * dpr; ctx.beginPath();
    let pen = false;  // a null value is a gap: no line is drawn through it
    for (let i = 0; i < N; i++) {
      if (series[i] === null) { pen = false; continue; }
      const x = x0 + (x1 - x0) * D.t[i] / T_END, y = y0 - (y0 - y1) * series[i] / o.ymax;
      if (!pen) { ctx.moveTo(x, y); pen = true; } else ctx.lineTo(x, y);
    }
    ctx.stroke();
  }
  ctx.textAlign = "center"; ctx.textBaseline = "middle";
  if (o.g.ours) line(o.g.ours, C.accent);
  else { ctx.fillStyle = C.muted; ctx.fillText("ours: " + NOT_REC, (x0 + x1) / 2, (y0 + y1) / 2); }
  if (o.g.opp) line(o.g.opp, C.enemy);
  else if (D.has_opp) { ctx.fillStyle = C.enemy; ctx.fillText("opponent: " + NOT_REC, (x0 + x1) / 2, (y0 + y1) / 2 + (o.g.ours ? 0 : 18 * dpr)); }
  function cursor(t, colour, dash) {
    const x = x0 + (x1 - x0) * t / T_END;
    ctx.strokeStyle = colour; ctx.lineWidth = dpr; ctx.setLineDash(dash ? [4 * dpr, 4 * dpr] : []);
    ctx.beginPath(); ctx.moveTo(x, y1); ctx.lineTo(x, y0); ctx.stroke(); ctx.setLineDash([]);
  }
  cursor(time, C.ink, false);
  if (hoverT !== null) cursor(hoverT, C.muted, true);
  // readout: values at the hovered time, else at the playhead (also shown without any hover)
  const t = hoverT !== null ? hoverT : time, i = indexAt(t);
  o.ro.textContent = "";
  const tt = document.createElement("span"); tt.textContent = fmt(D.t[i]) + "  ";
  const a = document.createElement("span"); a.className = "o";
  a.textContent = "ours " + (o.g.ours ? fmtNum(o.g.ours[i]) : "n/a");
  const b = document.createElement("span"); b.className = "e";
  b.textContent = "  opp " + (o.g.opp ? (o.g.opp[i] === null ? "not captured" : fmtNum(o.g.opp[i])) : "n/a");
  o.ro.append(tt, a, b);
}

// ---- unit table ----
const ut = document.getElementById("ut");
let lastTableIdx = -1;
function drawTable(force) {
  if (!force && lastTableIdx === idx) return;
  lastTableIdx = idx;
  const ours = {}, en = {};
  function count(run, into) { for (let k = 0; k < run.length; k += 3) { const n = D.types[run[k]][0]; into[n] = (into[n] || 0) + 1; } }
  count(D.own[idx], ours); count(D.enemy[idx], en);
  const th = {};
  if (D.has_their_units) count(D.their[idx], th);
  // fixed order (army, workers, structures; first appearance): rows never re-sort, zero counts are hidden
  function ordered(order, a, b) {
    const seen = new Set(order), names = order.slice();
    for (const n of Object.keys(a).concat(Object.keys(b || {}))) if (!seen.has(n)) { seen.add(n); names.push(n); }
    return names.filter(function (n) { return a[n] || (b && b[n]); });
  }
  function fill(tbody, names, cols) {
    tbody.textContent = "";
    for (const n of names) {
      const tr = document.createElement("tr");
      const c0 = document.createElement("td"); c0.textContent = n; tr.append(c0);
      for (const col of cols) { const c = document.createElement("td"); c.className = "num"; c.textContent = col[n] || ""; tr.append(c); }
      tbody.append(tr);
    }
  }
  fill(ut, ordered(D.order_own, ours, en), [ours, en]);
  fill(document.getElementById("tt"), ordered(D.order_their, th, null), [th]);
}

// ---- controls ----
const slider = document.getElementById("slider");
slider.max = N - 1;
const clock = document.getElementById("clock");
const playBtn = document.getElementById("play");
let lastTableWall = 0;
const TABLE_MIN_MS = 500;  // while playing, the unit panels refresh at most twice per second
function drawAll(immediate) {
  idx = indexAt(time);
  drawMap();
  for (const o of G) drawGraph(o);
  const now = performance.now();
  if (immediate || !playing) { drawTable(!!immediate); lastTableWall = now; }
  else if (now - lastTableWall >= TABLE_MIN_MS) { drawTable(true); lastTableWall = now; }
  slider.value = idx;
  clock.textContent = fmt(time) + " / " + fmt(T_END);
}
function seek(t) { time = Math.min(T_END, Math.max(0, t)); drawAll(true); }
function setPlaying(p) {
  playing = p; last = null;
  playBtn.textContent = p ? "Pause" : "Play";
  if (!p) drawAll(true);
  if (p) requestAnimationFrame(tick);
}
function tick(ts) {
  if (!playing) return;
  if (last !== null) time = Math.min(T_END, time + (ts - last) / 1000 * speed);
  last = ts;
  drawAll();
  if (time >= T_END) { setPlaying(false); return; }
  requestAnimationFrame(tick);
}
playBtn.addEventListener("click", function () { if (!playing && time >= T_END) time = 0; setPlaying(!playing); });
document.getElementById("back").addEventListener("click", function () { seek(time - 10); });
document.getElementById("fwd").addEventListener("click", function () { seek(time + 10); });
slider.addEventListener("input", function () { seek(D.t[+slider.value]); });
const speeds = document.getElementById("speeds");
[1, 2, 4, 8, 16, 32].forEach(function (s) {
  const b = document.createElement("button");
  b.type = "button"; b.className = "ax-btn"; b.textContent = s + "x";
  b.setAttribute("aria-pressed", s === speed ? "true" : "false");
  b.addEventListener("click", function () {
    speed = s;
    for (const x of speeds.children) x.setAttribute("aria-pressed", x === b ? "true" : "false");
  });
  speeds.append(b);
});
window.addEventListener("resize", function () { sizeCanvases(); drawAll(); });
sizeCanvases();
drawAll();
</script>
</body>
</html>
"""
