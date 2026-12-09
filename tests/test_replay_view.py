"""replay_view render.py and stats, on a synthetic JSONL (no game, needs matplotlib and ffmpeg)."""
import asyncio
import importlib.util
import json
import os
import shutil
import types
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_view" / "render.py"
_spec = importlib.util.spec_from_file_location("replay_render", _P)
rr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rr)


_PE = Path(__file__).resolve().parents[1] / "scripts" / "replay_view" / "extract.py"
_spec_e = importlib.util.spec_from_file_location("replay_extract", _PE)
ex = importlib.util.module_from_spec(_spec_e)
_spec_e.loader.exec_module(ex)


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
             "playable_area": [8, 8, 56, 56], "schema": 2, "game_version": "4.9.2.74741", "player_id": 1,
             "result": "Victory"}]
    for i in range(n):
        enemy = [[4, "SCV", 40.0, 40.0, 0.4, False, 1.0]] if i == 1 else []
        if i >= enemy_from:
            enemy = [[4, "MARINE", 41.0, 41.0, 0.4, False, 0.5],
                     [4, "BARRACKS", 45.0, 45.0, 1.8, True, 1.0]]
        recs.append(_frame(i * step, 12 + 10 * i, 2 * i, enemy))
    recs.append({"type": "end", "loop": (n - 1) * step, "t": round((n - 1) * step / 22.4, 2),
                 "observed_result": "Victory", "frames": n})
    path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def test_stats_values(tmp_path):
    p = tmp_path / "s.jsonl"
    _write(p, n=5, step=2000)  # frames at 0, 89.3, 178.6, 267.9, 357.1 s
    meta, frames, end = rr.load_jsonl(p)
    st = rr.compute_stats(meta, frames, end)
    assert st["result"] == "Victory"
    assert st["peak_supply"] == 52 + 8 and st["peak_army"] == 8
    assert st["workers_at"][3] == {"workers": 32, "t": frames[2]["t"]}  # nearest to 180 s is 178.6 s
    assert st["workers_at"][5] == {"workers": 42, "t": frames[3]["t"]}  # nearest to 300 s is 267.9 s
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


def test_partial_capture_is_not_a_victory(tmp_path):
    p = tmp_path / "p.jsonl"
    _write(p, n=5, step=2000)
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text("\n".join(lines[:3]) + "\n", encoding="utf-8")  # meta + two frames, no end
    meta, frames, end = rr.load_jsonl(p)
    st = rr.compute_stats(meta, frames, end)
    assert st["complete"] is False and st["result"] is None
    md = rr.stats_markdown(meta, st)
    assert "PARTIAL" in md and "Victory" not in md and "not available" in md
    # an explicit truncated flag on an end record is also partial
    st2 = rr.compute_stats(meta, frames, {"type": "end", "t": 1.0, "observed_result": "Victory", "truncated": True})
    assert st2["complete"] is False and st2["result"] is None


def test_worker_milestone_shows_sample_time():
    meta = {"replay": "x"}
    frames = [_frame(2000, 30, 0), _frame(6000, 42, 0), _frame(12000, 50, 0)]  # 89 s, 268 s, 536 s
    st = rr.compute_stats(meta, frames, {"t": 536.0, "observed_result": "Victory"})
    assert st["workers_at"][3]["t"] == frames[1]["t"]
    assert "42 (sampled at 4:27)" in rr.stats_markdown(meta, st)


def test_contact_caption_direction():
    st = rr.compute_stats({}, [_frame(0, 12, 0)], {"t": 0, "observed_result": "Tie"})
    md = " ".join(rr.stats_markdown({"replay": "x"}, st).split())
    assert "lower bound" not in md and "may have been present earlier" in md


class _Img:
    def __init__(self, w, h, vals):
        self.size = types.SimpleNamespace(x=w, y=h)
        self.bits_per_pixel = 8
        self.data = bytes(vals)


def _unit(alliance, x, y, display=1, utype=1):
    return types.SimpleNamespace(alliance=alliance, display_type=display, unit_type=utype,
                                 pos=types.SimpleNamespace(x=x, y=y), radius=0.5, health=10, health_max=10)


def _obs(units, vis=None, loop=100):
    img = vis or _Img(4, 4, [2] * 16)
    return types.SimpleNamespace(
        game_loop=loop,
        raw_data=types.SimpleNamespace(units=units, map_state=types.SimpleNamespace(visibility=img)))


def test_hidden_and_fogged_enemies_dropped():
    vis = _Img(4, 4, [2, 2, 2, 2] + [1, 1, 1, 1] + [2] * 8)  # row y=1 is fogged
    units = [_unit(4, 0.5, 0.5, 1), _unit(4, 1.5, 0.5, 3), _unit(4, 1.5, 1.5, 2),
             _unit(4, 1.5, 1.5, 1), _unit(1, 1.5, 1.5, 2), _unit(3, 2.5, 2.5, 2)]
    kept = ex.visible_units(_obs(units, vis))
    assert [(int(u.alliance), u.pos.x, u.pos.y) for u in kept] == [(4, 0.5, 0.5), (1, 1.5, 1.5), (3, 2.5, 2.5)]


def _pb_result(player_id, result):
    """A real PlayerResult, so HasField behaves as it does on the wire."""
    from s2clientprotocol import sc2api_pb2 as sc_pb

    return sc_pb.PlayerResult(player_id=player_id, result=result)


class _FakeResp:
    def __init__(self, loop, done, units=(), status=None):
        self.status = status
        self.observation = types.SimpleNamespace(
            observation=types.SimpleNamespace(
                game_loop=loop, player_common=None, score=None,
                raw_data=types.SimpleNamespace(units=list(units), map_state=types.SimpleNamespace(
                    visibility=_Img(0, 0, [])))),
            player_result=[_pb_result(1, 2)] if done else [])


class _FakeServer:
    def __init__(self, script):
        self.script = list(script)

    async def _execute(self, **kw):
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def _run_capture(script, monkeypatch, header=4480):
    pytest.importorskip("s2clientprotocol")
    monkeypatch.setattr(ex, "frame_record", lambda obs, st: {"type": "frame", "loop": obs.game_loop})
    import io
    buf = io.StringIO()
    out = asyncio.run(ex.capture(_FakeServer(script), buf, 11, set(), header))
    return out, buf.getvalue()


def test_step_disconnect_propagates(monkeypatch):
    with pytest.raises(ConnectionError):
        _run_capture([_FakeResp(0, False), object(), _FakeResp(2240, False), ConnectionError("gone")],
                     monkeypatch)


def test_terminal_sentinel_not_recorded(monkeypatch):
    script = [_FakeResp(2000, False), object(), _FakeResp(ex.TERMINAL_LOOP, True)]
    (n, last, duration, res), text = _run_capture(script, monkeypatch, header=4480)
    assert (n, last, duration, res) == (1, 2000, 4480, "Defeat") and text.count("frame") == 1


def test_extract_refuses_input_path(tmp_path):
    rep = tmp_path / "a.SC2Replay"
    rep.write_bytes(b"replay")
    assert ex.same_file(rep, rep)
    assert ex.same_file(rep, tmp_path / "sub" / ".." / "a.SC2Replay")
    link = tmp_path / "link.jsonl"
    try:
        link.symlink_to(rep)
    except (OSError, NotImplementedError):
        os.link(rep, link)
    assert ex.same_file(rep, link)
    assert not ex.same_file(rep, tmp_path / "other.jsonl")
    assert ex.main.__module__  # CLI abstains before starting SC2
    import sys
    old = sys.argv
    sys.argv = ["extract.py", str(rep), str(link)]
    os.environ["SC2PATH"] = "x"
    try:
        assert ex.main() == 2
    finally:
        sys.argv = old
    assert rep.read_bytes() == b"replay"


def test_value_three_cell_is_hidden():
    vis = _Img(2, 1, [3, 2])  # 3 = FullHidden, 2 = Visible
    units = [_unit(4, 0.5, 0.5, 1), _unit(4, 1.5, 0.5, 1)]
    kept = ex.visible_units(_obs(units, vis))
    assert [u.pos.x for u in kept] == [1.5]


def test_staging_file_is_unique_and_never_the_source(tmp_path):
    rep = tmp_path / "a.SC2Replay"
    rep.write_bytes(b"replay")
    out = tmp_path / "o.jsonl"
    os.link(rep, tmp_path / "o.jsonl.partial")  # the old fixed sibling name, linked to the replay
    p1, f1 = ex.staging_file(out)
    p2, f2 = ex.staging_file(out)
    f1.write("x")
    f1.close()
    f2.close()
    assert p1 != p2 and p1.name != "o.jsonl.partial" and p1.parent == tmp_path
    assert rep.read_bytes() == b"replay"


def test_delayed_result_after_ended_status_is_kept(monkeypatch):
    script = [_FakeResp(2000, False), object(), _FakeResp(4480, False, status=5),
              _FakeResp(4480, True, status=5)]  # ended, result lags one observation; no step in between
    (n, last, duration, res), _ = _run_capture(script, monkeypatch, header=4480)
    assert (n, last, duration, res) == (2, 4480, 4480, "Defeat")


def test_end_short_of_header_is_partial():
    meta = {"replay": "x", "schema": 2, "game_duration_loops": 12292, "result": "Victory"}
    frames = [_frame(0, 12, 0), _frame(11, 12, 0)]
    st = rr.compute_stats(meta, frames, {"type": "end", "loop": 11, "t": 0.49, "observed_result": "Victory"})
    assert st["complete"] is False and st["result"] is None
    ok = rr.compute_stats(meta, frames, {"type": "end", "loop": 12292, "t": 548.7, "observed_result": "Victory"})
    assert ok["complete"] is True and ok["result"] == "Victory"


@pytest.mark.parametrize("with_sentinel", [False, True])
def test_legacy_export_is_refused_and_writes_nothing(tmp_path, with_sentinel):
    p = tmp_path / "old.jsonl"
    recs = [{"type": "meta", "replay": "x", "map_name": "M", "map_size": [64, 64], "result": "Victory"},
            _frame(0, 12, 0), _frame(2000, 20, 1)]
    if with_sentinel:
        recs.append(_frame(4294967295, 20, 1))
    recs.append({"type": "end", "loop": 2000, "t": 89.3, "result": "Victory"})
    p.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(rr.ReplayFormatError, match="legacy or unknown export: re-extract with extract.py"):
        rr.render_all(p, out, video=False)
    assert not out.exists() or not any(out.iterdir())
    import sys
    old = sys.argv
    sys.argv = ["render.py", str(p), "--out-dir", str(out), "--no-video"]
    try:
        assert rr.main() != 0
    finally:
        sys.argv = old
    assert not out.exists() or not any(out.iterdir())


def test_schema2_frame_beyond_game_is_corrupt(tmp_path):
    for bad in (4294967295, 13000):
        p = tmp_path / "c.jsonl"
        _write(p, n=3, step=1000)
        lines = p.read_text(encoding="utf-8").splitlines()
        meta = json.loads(lines[0])
        meta["game_duration_loops"] = 12292
        bad_frame = json.dumps(_frame(bad, 20, 1))
        p.write_text("\n".join([json.dumps(meta)] + lines[1:-1] + [bad_frame, lines[-1]]) + "\n", encoding="utf-8")
        with pytest.raises(rr.ReplayFormatError, match="corrupt export"):
            rr.load_jsonl(p)


def test_result_comes_only_from_the_observation():
    frames = [_frame(0, 12, 0)]
    end = {"t": 0, "loop": 0, "observed_result": "Defeat"}
    st = rr.compute_stats({"replay": "x", "schema": 2}, frames, end)  # metadata winner missing
    assert st["result"] == "Defeat"
    st = rr.compute_stats({"replay": "x", "schema": 2, "result": "Victory"}, frames, end)
    assert st["result"] is None
    md = rr.stats_markdown({"replay": "x"}, st)
    assert "not available (conflict" in md and "Victory | " not in md.replace("metadata Victory", "")
    st = rr.compute_stats({"replay": "x", "schema": 2, "result": "Victory"}, frames, {"t": 0, "loop": 0})
    assert st["result"] is None
    assert "| Result (our bot) | not available (" in rr.stats_markdown({"replay": "x"}, st)
    # the old end-record "result" key (copied from metadata) is not an observation
    st = rr.compute_stats({"replay": "x", "schema": 2}, frames, {"t": 0, "loop": 0, "result": "Victory"})
    assert st["result"] is None


def test_unsampled_worker_milestone_not_game_ended_earlier():
    meta = {"replay": "x", "schema": 2}
    frames = [_frame(2000, 30, 0), _frame(4023, 40, 0)]  # last sample 179.6 s
    st = rr.compute_stats(meta, frames, {"loop": 4035, "t": 180.1, "observed_result": "Victory"})
    md = rr.stats_markdown(meta, st)
    assert "game ended earlier" not in md.split("Workers at 3 min")[1].splitlines()[0]
    assert "milestone unsampled" in md


def test_header_only_capture_never_reports_header_result(tmp_path):
    p = tmp_path / "h.jsonl"
    _write(p, n=5, step=2000)
    lines = p.read_text(encoding="utf-8").splitlines()
    p.write_text(chr(10).join(lines[:3]) + chr(10), encoding="utf-8")
    meta, frames, end = rr.load_jsonl(p)
    meta["game_duration_loops"] = 12292
    md = rr.stats_markdown(meta, rr.compute_stats(meta, frames, end))
    assert "Victory" not in md and "PARTIAL" in md


def test_unset_protobuf_result_is_not_victory():
    # proto2: an unset enum field reads back as its first value, Victory; it must count as no result
    from s2clientprotocol import sc2api_pb2 as sc_pb

    unset = sc_pb.PlayerResult(player_id=1)
    defeat = sc_pb.PlayerResult(player_id=1, result=sc_pb.Defeat)
    assert int(unset.result) == sc_pb.Victory  # the trap itself
    assert ex.result_name(unset) is None
    assert ex.observed_result([unset], 1) is None
    assert ex.observed_result([defeat], 1) == "Defeat"


def test_header_without_winner_gives_no_metadata_result():
    from s2clientprotocol import sc2api_pb2 as sc_pb

    info = sc_pb.ResponseReplayInfo()
    no_result = info.player_info.add()
    no_result.player_info.player_id = 1
    empty_result = info.player_info.add()
    empty_result.player_info.player_id = 2
    empty_result.player_result.player_id = 2  # PlayerResult present, result unset
    assert ex.metadata_result(no_result) is None
    assert ex.metadata_result(empty_result) is None
    # so render reports the observed Defeat, not a conflict with a phantom Victory
    meta = {"result": ex.metadata_result(no_result)}
    assert rr.resolve_result(meta, {"observed_result": "Defeat"}, True) == ("Defeat", None)


def _pi(player_id, **fields):
    from s2clientprotocol import sc2api_pb2 as sc_pb

    pi = sc_pb.ResponseReplayInfo().player_info.add()
    pi.player_info.player_id = player_id
    for k, v in fields.items():
        setattr(pi.player_info, k, v)
    return pi


def test_player_meta_unset_enums_are_none():
    from s2clientprotocol import sc2api_pb2 as sc_pb

    unset = ex.player_meta(_pi(1))
    # proto2 trap: unset type reads Participant, difficulty VeryEasy, ai_build RandomBuild
    assert unset["type"] is None and unset["difficulty"] is None and unset["ai_build"] is None
    assert unset["name"] is None
    ai = ex.player_meta(_pi(2, type=sc_pb.Computer, difficulty=sc_pb.MediumHard, ai_build=sc_pb.Rush,
                            player_name="Computer"))
    assert ai["type"] == "Computer" and ai["difficulty"] == "MediumHard" and ai["ai_build"] == "Rush"
    assert ai["name"] == "Computer" and ai["id"] == 2
    bot = ex.player_meta(_pi(1, type=sc_pb.Participant))
    assert bot["type"] == "Participant" and bot["difficulty"] is None


def _score_obs(loop=100):
    return types.SimpleNamespace(
        game_loop=loop,
        player_common=types.SimpleNamespace(minerals=1, vespene=2, food_used=3, food_cap=4, food_workers=5,
                                            food_army=6, army_count=7, idle_worker_count=8),
        score=types.SimpleNamespace(score_details=types.SimpleNamespace(
            collection_rate_minerals=9, collection_rate_vespene=10, collected_minerals=11,
            collected_vespene=12, spent_minerals=13, spent_vespene=14,
            lost_minerals=types.SimpleNamespace(army=300), lost_vespene=types.SimpleNamespace(army=125))),
        raw_data=types.SimpleNamespace(player=types.SimpleNamespace(upgrade_ids=[86, 999999]), units=[
            _unit(1, 1.5, 1.5)], map_state=types.SimpleNamespace(
            visibility=_Img(4, 4, [2] * 16))))


def test_lost_army_value_and_stats_only_frames():
    full = ex.frame_record(_score_obs(), set())
    assert full["stats"]["lost_army_value"] == 425 and len(full["units"]) == 1
    assert full["stats"]["collection_rate_minerals"] == 9  # existing fields kept
    lean = ex.frame_record(_score_obs(), set(), stats_only=True)
    assert lean["units"] == [] and lean["stats"] == full["stats"]
    assert (full["stats"]["vespene_collected"], full["stats"]["vespene_spent"]) == (12, 14)
    assert full["upgrades"] == lean["upgrades"] == ["CHARGE", "UNKNOWN_999999"]


def test_capture_stats_only_writes_no_units(monkeypatch):
    pytest.importorskip("s2clientprotocol")
    seen = []
    monkeypatch.setattr(ex, "frame_record", lambda obs, st, **kw: seen.append(kw) or
                        {"type": "frame", "loop": obs.game_loop})
    import io

    asyncio.run(ex.capture(_FakeServer([_FakeResp(0, False), object(), _FakeResp(ex.TERMINAL_LOOP, True)]),
                           io.StringIO(), 11, set(), 4480, 1, True))
    assert seen == [{"stats_only": True}]


def test_extract_cli_has_stats_only_flag():
    import sys

    old = sys.argv
    sys.argv = ["extract.py", "/nonexistent.SC2Replay", "o.jsonl", "--stats-only", "--player-id", "2"]
    try:
        assert ex.main() == 2  # abstains on the missing replay, after accepting the flag
    finally:
        sys.argv = old


def test_resource_rows_show_unspent_totals_and_upgrades():
    frames = [_frame(0, 12, 0), _frame(6720, 22, 30, minerals=75), _frame(10752, 22, 20, minerals=40)]
    for fr, ups in zip(frames, ([], ["CHARGE"], ["CHARGE"])):
        fr["upgrades"] = ups
        fr["stats"].update(minerals_collected=900.0, vespene_collected=500.0, minerals_spent=860.0,
                           vespene_spent=100.0)
    rows = dict(rr.resource_rows(rr.resource_stats(frames)))
    assert rows["Unspent minerals / gas at 5 min"] == "75 / 10 (sampled at 5:00)"
    assert rows["Gas collected / spent / left"] == "500 / 100 / 10"
    assert rows["Upgrades finished"] == "CHARGE 5:00"


def test_resource_rows_on_an_older_export():
    rows = dict(rr.resource_rows(rr.resource_stats([_frame(0, 12, 0), _frame(6720, 22, 30)])))
    assert rows["Upgrades finished"] == "not recorded in this export"
    assert rows["Minerals collected / spent / left"] == "not recorded in this export"
    assert rows["Unspent minerals / gas at 8 min"] == "no sample that late"
