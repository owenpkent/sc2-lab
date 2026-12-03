"""replay_view render.py and stats, on a synthetic JSONL (no game, needs matplotlib and ffmpeg)."""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_view" / "render.py"
_spec = importlib.util.spec_from_file_location("replay_render", _P)
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)


def _frame(loop, workers, army, enemy=(), minerals=50):
    units = [
        [3, "MINERALFIELD", 30.0, 30.0, 1.1, True, 1.0],
        [3, "VESPENEGEYSER", 34.0, 30.0, 1.5, True, 1.0],
        [1, "NEXUS", 25.0, 25.0, 2.7, True, 1.0],
        [1, "PROBE", 27.0, 27.0, 0.4, False, 1.0],
    ] + [list(e) for e in enemy]
    return {"type": "frame", "loop": loop, "t": round(loop / 22.4, 2), "units": units,
            "stats": {"minerals": minerals, "vespene": 10, "food_used": workers + army,
                      "food_cap": 30, "food_workers": workers, "food_army": army, "army_count": army,
                      "idle_workers": 0}}


def _write(path, n=5, step=2000, enemy_from=3):
    recs = [{"type": "meta", "replay": "x.SC2Replay", "map_name": "Test LE", "map_size": [64, 64],
             "playable_area": [8, 8, 56, 56], "game_version": "4.9.2.74741", "player_id": 1,
             "result": "Victory"}]
    for i in range(n):
        enemy = [[4, "SCV", 40.0, 40.0, 0.4, False, 1.0]] if i == 1 else []
        if i >= enemy_from:
            enemy = [[4, "MARINE", 41.0, 41.0, 0.4, False, 0.5],
                     [4, "BARRACKS", 45.0, 45.0, 1.8, True, 1.0]]
        recs.append(_frame(i * step, 12 + 10 * i, 2 * i, enemy))
    recs.append({"type": "end", "loop": (n - 1) * step, "t": round((n - 1) * step / 22.4, 2),
                 "result": "Victory", "frames": n})
    path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def test_stats_values(tmp_path):
    p = tmp_path / "s.jsonl"
    _write(p, n=5, step=2000)  # frames at 0, 89.3, 178.6, 267.9, 357.1 s
    meta, frames, end = rr.load_jsonl(p)
    st = rr.compute_stats(meta, frames, end)
    assert st["result"] == "Victory"
    assert st["peak_supply"] == 52 + 8 and st["peak_army"] == 8
    assert st["workers_at"][3] == 42  # first frame at or after 180 s is index 3
    assert st["workers_at"][5] == 52
    assert st["workers_at"][8] is None
    assert st["contact"]["any_enemy_t"] == frames[1]["t"]  # a scouting SCV counts as seen
    assert st["contact"]["enemy_army_t"] == frames[3]["t"]
    assert st["contact"]["enemy_army_type"] == "MARINE"
    md = rr.stats_markdown(meta, st)
    assert "| Workers at 8 min | game ended earlier |" in md and "5:57" in md


def test_contact_none_when_no_enemy():
    f = [_frame(0, 12, 0), _frame(100, 13, 0)]
    c = rr.first_enemy_contact(f)
    assert c == {"any_enemy_t": None, "enemy_army_t": None, "enemy_army_type": None}


def test_load_fails_closed(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text(json.dumps({"type": "frame", "loop": 0}) + "\n", encoding="utf-8")
    with pytest.raises(rr.ReplayFormatError):
        rr.load_jsonl(p)
    p.write_text(json.dumps({"type": "meta"}) + "\n", encoding="utf-8")
    with pytest.raises(rr.ReplayFormatError):
        rr.load_jsonl(p)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not on PATH")
def test_render_all_outputs(tmp_path):
    p = tmp_path / "synthetic.jsonl"
    _write(p, n=4, step=22)
    st = rr.render_all(p, tmp_path, seconds_per_frame=1.0, fps=5)
    assert st["video_frames"] >= 2
    for name in ("synthetic.mp4", "synthetic_stats.png", "synthetic_stats.md"):
        assert (tmp_path / name).stat().st_size > 0
