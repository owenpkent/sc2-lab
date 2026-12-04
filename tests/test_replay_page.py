"""replay_view page.py and the two-player render, on a synthetic JSONL (no game)."""
import importlib.util
import json
import re
from pathlib import Path

_D = Path(__file__).resolve().parents[1] / "scripts" / "replay_view"


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, _D / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


rr = _load("replay_render_p", "render.py")
pg = _load("replay_page", "page.py")

PLAYERS = [
    {"id": 1, "race": "Protoss", "result": "Victory", "type": "Participant", "difficulty": None,
     "ai_build": None, "name": "bot"},
    {"id": 2, "race": "Terran", "result": "Defeat", "type": "Computer", "difficulty": "MediumHard",
     "ai_build": "RandomBuild", "name": "Computer"},
]


def _frame(loop, i, units=True, lost=True):
    rows = [[3, "MINERALFIELD", 30.0, 30.0, 1.1, True, 1.0],
            [1, "NEXUS", 25.0, 25.0, 2.7, True, 1.0],
            [1, "PROBE", 27.0 + i, 27.0, 0.4, False, 1.0],
            [4, "MARINE", 41.0, 41.0, 0.4, False, 1.0]]
    st = {"minerals": 50, "vespene": 10, "food_used": 12 + i, "food_cap": 30,
          "food_workers": 12 + i, "food_army": 2 * i, "army_count": i, "idle_workers": 0,
          "collection_rate_minerals": 500 + i, "collection_rate_vespene": 100}
    if lost:
        st["lost_army_value"] = 25 * i
    return {"type": "frame", "loop": loop, "t": round(loop / 22.4, 2),
            "units": rows if units else [], "stats": st}


def _write(path, player_id=1, n=6, step=224, players=PLAYERS, replay="x.SC2Replay", dur=None,
           units=True, lost=True, stats_only=False, schema=2):
    meta = {"type": "meta", "replay": replay, "map_name": "Acropolis LE", "map_size": [64, 64],
            "playable_area": [8, 8, 56, 56], "schema": schema, "player_id": player_id,
            "game_duration_loops": dur or (n - 1) * step, "every_loops": 11, "result": "Victory",
            "stats_only": stats_only}
    if players is not None:
        meta["players"] = players
    recs = [meta] + [_frame(i * step, i, units, lost) for i in range(n)]
    recs.append({"type": "end", "loop": (n - 1) * step, "t": round((n - 1) * step / 22.4, 2),
                 "observed_result": "Victory", "frames": n})
    path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def _pair(tmp_path, **opp_kw):
    main = tmp_path / "g.jsonl"
    _write(main)
    kw = {"player_id": 2, "units": False, "stats_only": True}
    kw.update(opp_kw)
    _write(tmp_path / "g.opp.jsonl", **kw)
    return main


def test_matchup_and_difficulty_text():
    text = rr.matchup_text({"player_id": 1, "players": PLAYERS})
    assert text == "Protoss (our bot) vs Terran MediumHard"
    rush = [PLAYERS[0], dict(PLAYERS[1], ai_build="Rush")]
    assert rr.matchup_text({"player_id": 1, "players": rush}).endswith("Terran MediumHard Rush")
    assert "difficulty not recorded" in rr.matchup_text({"player_id": 1})


def test_opponent_pairing_accepted(tmp_path):
    main = _pair(tmp_path)
    st = rr.render_all(main, tmp_path / "out", video=False)
    assert st["opponent_stats"] is True
    md = (tmp_path / "out" / "g_stats.md").read_text(encoding="utf-8")
    assert "| Opponent difficulty | MediumHard |" in md and "| Opponent race | Terran |" in md
    assert "| Opponent AI build | RandomBuild |" in md
    assert (tmp_path / "out" / "g_stats.png").stat().st_size > 0


def test_explicit_opponent_path(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)
    other = tmp_path / "elsewhere.jsonl"
    _write(other, player_id=2, units=False, stats_only=True)
    st = rr.render_all(main, tmp_path / "o", video=False, page=False, opponent=other)
    assert st["opponent_stats"]


def test_mismatches_abstain(tmp_path):
    cases = [dict(replay="other.SC2Replay"), dict(player_id=1), dict(dur=9999)]
    for kw in cases:
        d = tmp_path / str(len(kw)) / str(list(kw)[0])
        d.mkdir(parents=True)
        main = _pair(d, **kw)
        out = d / "out"
        try:
            rr.render_all(main, out, video=False)
        except rr.ReplayFormatError as e:
            assert "not drawn" in str(e)
        else:
            raise AssertionError(f"mismatch {kw} was drawn")
        assert not out.exists() or not any(out.iterdir())


def test_legacy_export_says_difficulty_not_recorded(tmp_path):
    main = tmp_path / "old.jsonl"
    _write(main, players=None, lost=False)
    st = rr.render_all(main, tmp_path / "o", video=False)
    assert st["opponent_stats"] is False
    md = (tmp_path / "o" / "old_stats.md").read_text(encoding="utf-8")
    assert "| Opponent difficulty | not recorded |" in md and "opponent stats not extracted" in md
    html = (tmp_path / "o" / "old.html").read_text(encoding="utf-8")
    assert "difficulty not recorded" in html
    assert (tmp_path / "o" / "old_stats.png").stat().st_size > 0


def test_missing_series_shows_note_not_a_line():
    frames = [_frame(0, 0, lost=False), _frame(224, 1, lost=False)]
    g = {x["id"]: x for x in rr.graph_data(frames, None)}
    assert g["lost"]["ours"] is None and g["army"]["ours"] == [0, 2]
    assert g["income"]["ours"] == [600, 601]


def test_page_written_with_both_series_and_no_urls(tmp_path):
    main = _pair(tmp_path)
    rr.render_all(main, tmp_path / "o", video=False)
    page = tmp_path / "o" / "g.html"
    html = page.read_text(encoding="utf-8")
    assert "Protoss (our bot) vs Terran MediumHard" in html
    assert not re.search(r"https?://", html)
    m = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
    data = json.loads(m.group(1).replace(r"<\/", "</"))
    by = {g["id"]: g for g in data["graphs"]}
    assert by["army"]["ours"] and by["army"]["opp"] and by["lost"]["opp"]
    assert data["has_opp"] is True and "could not see" in data["caption"]
    assert [n[0] for n in data["neutral"]] == ["MINERALFIELD"]
    assert any(t[0] == "MARINE" for t in data["types"]) and data["enemy"][0]
    assert not (tmp_path / "o" / "g.mp4").exists()


def test_no_page_flag_and_opponent_absent(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)
    rr.render_all(main, tmp_path / "o", video=False, page=False)
    assert not (tmp_path / "o" / "g.html").exists()
    rr.render_all(main, tmp_path / "o2", video=False)
    html = (tmp_path / "o2" / "g.html").read_text(encoding="utf-8")
    assert "opponent stats not extracted" in html


def test_sample_frames_about_one_per_second():
    frames = [_frame(i * 11, 0) for i in range(41)]  # 0.49 s apart
    s = pg.sample_frames(frames)
    assert 0.9 <= s[1]["t"] - s[0]["t"] <= 1.1 and s[-1] is frames[-1]


def _opp_with_units(path, n=6, step=224, dur=None):
    """Opponent export without --stats-only: its own units are alliance 1, ours alliance 4."""
    meta = {"type": "meta", "replay": "x.SC2Replay", "map_name": "Acropolis LE",
            "map_size": [64, 64], "playable_area": [8, 8, 56, 56], "schema": 2, "player_id": 2,
            "game_duration_loops": dur or (n - 1) * step, "every_loops": 11,
            "result": "Defeat", "stats_only": False, "players": PLAYERS}
    recs = [meta]
    for i in range(n):
        fr = _frame(i * step, i)
        fr["units"] = [
            [1, "MARINE", 41.0, 41.0, 0.4, False, 1.0], [1, "MARINE", 42.0, 41.0, 0.4, False, 1.0],
            [1, "BARRACKS", 45.0, 45.0, 1.8, True, 1.0], [1, "LARVA", 1.0, 1.0, 0.2, False, 1.0],
            [4, "PROBE", 27.0, 27.0, 0.4, False, 1.0],
            [3, "MINERALFIELD", 50.0, 50.0, 1.1, True, 1.0]]
        recs.append(fr)
    recs.append({"type": "end", "loop": (n - 1) * step, "t": round((n - 1) * step / 22.4, 2),
                 "observed_result": "Defeat", "frames": n})
    path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def _page_data(html):
    m = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1).replace(r"<\/", "</"))


def test_their_rows_use_only_their_own_units():
    fr = {"units": [[1, "MARINE", 1, 1, 0.4, False, 1.0], [4, "PROBE", 1, 1, 0.4, False, 1.0],
                    [3, "MINERALFIELD", 1, 1, 1, True, 1.0], [1, "LARVA", 1, 1, 0.2, False, 1.0]]}
    assert [u[1] for u in rr.their_rows(fr)] == ["MARINE"]


def test_opponent_units_reach_the_page(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)
    _opp_with_units(tmp_path / "g.opp.jsonl")
    st = rr.render_all(main, tmp_path / "o", video=False)
    assert st["opponent_units"] is True
    data = _page_data((tmp_path / "o" / "g.html").read_text(encoding="utf-8"))
    assert data["has_their_units"] is True
    names = {data["types"][k][0] for run in data["their"] for k in run[::3]}
    assert names == {"MARINE", "BARRACKS"}  # not our PROBE, not the neutral field, not LARVA
    assert len(data["their"]) == len(data["own"]) and len(data["their"][0]) == 9
    assert rr.LEGEND_FADED in data["legend"] and rr.LEGEND_SEEN in data["legend"]
    assert "could not see" in data["caption"]


def test_stats_only_opponent_says_not_extracted(tmp_path):
    main = _pair(tmp_path)
    st = rr.render_all(main, tmp_path / "o", video=False)
    assert st["opponent_units"] is False
    data = _page_data((tmp_path / "o" / "g.html").read_text(encoding="utf-8"))
    assert data["has_their_units"] is False and data["their_note"] == "their units not extracted"
    assert rr.LEGEND_FADED not in data["legend"]
    assert not any(data["their"])


def test_list_cap_adds_more_line():
    from collections import Counter

    counts = Counter({f"UNIT{i:02d}": 20 - i for i in range(15)})
    lines = rr.list_lines("THEIR UNITS", counts)
    assert len(lines) == 1 + 12 + 1 and lines[-1] == "+3 more"
    assert rr.list_lines("X", Counter({"A": 1}))[-1].strip().endswith("1")


def test_video_with_opponent_units(tmp_path):
    import shutil

    if shutil.which("ffmpeg") is None:
        return
    main = tmp_path / "g.jsonl"
    _write(main, n=4, step=22)
    _opp_with_units(tmp_path / "g.opp.jsonl", n=4, step=22)
    st = rr.render_all(main, tmp_path / "o", seconds_per_frame=1.0, fps=5, page=False)
    assert st["video_frames"] >= 2 and (tmp_path / "o" / "g.mp4").stat().st_size > 0


def _row(name, struct=False):
    return [1, name, 1.0, 1.0, 0.5, struct, 1.0]


def test_unit_order_is_category_then_first_appearance():
    frames = [[_row("PROBE"), _row("NEXUS", True)], [_row("ZEALOT"), _row("PYLON", True)],
              [_row("STALKER"), _row("GATEWAY", True)]]
    assert rr.unit_order(frames) == ["ZEALOT", "STALKER", "PROBE", "NEXUS", "PYLON", "GATEWAY"]


def test_rows_stay_put_when_counts_cross_and_zero_hides():
    from collections import Counter

    order = ["ZEALOT", "STALKER", "PROBE"]
    a = rr.list_lines("X", Counter({"ZEALOT": 5, "STALKER": 2, "PROBE": 9}), order=order)
    b = rr.list_lines("X", Counter({"ZEALOT": 1, "STALKER": 8, "PROBE": 9}), order=order)  # cross
    assert [x.split()[0] for x in a[1:]] == [x.split()[0] for x in b[1:]] == order
    gone = rr.list_lines("X", Counter({"ZEALOT": 1, "STALKER": 0, "PROBE": 3}), order=order)
    assert [x.split()[0] for x in gone[1:]] == ["ZEALOT", "PROBE"]
    back = rr.list_lines("X", Counter({"ZEALOT": 1, "STALKER": 4, "PROBE": 3}), order=order)
    assert [x.split()[0] for x in back[1:]] == order  # same slot on return


def test_cap_cuts_structures_before_army():
    from collections import Counter

    army = [f"ARMY{i:02d}" for i in range(8)]
    structs = [f"BUILD{i:02d}" for i in range(8)]
    order = rr.unit_order([[_row(n) for n in army] + [_row(n, True) for n in structs]])
    lines = rr.list_lines("OUR UNITS", Counter({n: 1 for n in order}), order=order)
    shown = [x.split()[0] for x in lines[1:-1]]
    assert shown == army + structs[:4] and lines[-1] == "+4 more"


def test_unit_text_hold_flags():
    flags = rr.text_refresh_flags(25, 10, 1.0)
    assert [k for k, f in enumerate(flags) if f] == [0, 10, 20, 24]  # every 10th, plus last
    assert all(rr.text_refresh_flags(5, 10, 0.0))  # hold 0: every frame
    assert rr.text_refresh_flags(1, 10, 1.0) == [True]


def test_page_carries_unit_order(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)
    _opp_with_units(tmp_path / "g.opp.jsonl")
    rr.render_all(main, tmp_path / "o", video=False)
    data = _page_data((tmp_path / "o" / "g.html").read_text(encoding="utf-8"))
    assert data["order_own"] == ["PROBE", "NEXUS"] and data["order_their"] == ["MARINE", "BARRACKS"]


def test_partial_opponent_capture_abstains(tmp_path):
    """Main frames to loop 1120, opponent frames only to 224 with the same header duration."""
    main = tmp_path / "g.jsonl"
    _write(main)
    _write(tmp_path / "g.opp.jsonl", player_id=2, n=2, dur=1120, units=False, stats_only=True)
    out = tmp_path / "o"
    try:
        rr.render_all(main, out, video=False)
    except rr.ReplayFormatError as e:
        assert "partial capture" in str(e) and "not drawn" in str(e)
    else:
        raise AssertionError("a partial opponent export was accepted")
    assert not out.exists() or not any(out.iterdir())


def test_exact_opponent_needs_every_loop():
    main = [{"loop": 0}, {"loop": 22}, {"loop": 44}]
    assert rr.exact_opponent(main, [{"loop": 0}, {"loop": 22}, {"loop": 44}]) is not None
    assert rr.exact_opponent(main, [{"loop": 0}, {"loop": 66}]) is None


def test_unit_overlay_not_drawn_when_loops_differ(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)  # loops 0, 224, ... 1120
    _opp_with_units(tmp_path / "g.opp.jsonl", n=8, step=160, dur=1120)  # loops 0, 160, ... 1120
    st = rr.render_all(main, tmp_path / "o", video=False)
    assert st["opponent_stats"] is True and st["opponent_units"] is False
    assert st["their_note"] == rr.THEIR_LOOP_MISMATCH
    data = _page_data((tmp_path / "o" / "g.html").read_text(encoding="utf-8"))
    assert data["has_their_units"] is False and data["their_note"] == rr.THEIR_LOOP_MISMATCH
    assert not any(data["their"]) and not any(data["their_hidden"])
    assert rr.LEGEND_FADED not in data["legend"]
    assert data["graphs"][0]["opp"] is not None  # stat curves still use the nearest sample
    assert rr.THEIR_LOOP_MISMATCH in (tmp_path / "o" / "g_stats.md").read_text(encoding="utf-8")


def test_unit_overlay_drawn_when_loops_match(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)
    _opp_with_units(tmp_path / "g.opp.jsonl")
    st = rr.render_all(main, tmp_path / "o", video=False)
    assert st["opponent_units"] is True


def test_seen_unit_is_not_drawn_again_as_faded():
    main_fr = {"units": [[4, "MARINE", 41.0, 41.0, 0.4, False, 1.0]]}
    theirs = [[1, "MARINE", 41.0, 41.0, 0.4, False, 1.0],
              [1, "MARINE", 42.0, 41.0, 0.4, False, 1.0]]
    assert rr.unseen_rows(main_fr, theirs) == [theirs[1]]
    assert rr.unseen_rows({"units": []}, theirs) == theirs


def test_page_map_marks_skip_seen_units_but_list_keeps_them(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)
    _opp_with_units(tmp_path / "g.opp.jsonl")
    rr.render_all(main, tmp_path / "o", video=False)
    data = _page_data((tmp_path / "o" / "g.html").read_text(encoding="utf-8"))
    assert len(data["their"][0]) == 9  # two marines and a barracks, all counted in the list
    marks = [(data["types"][k][0], x, y) for run in [data["their_hidden"][0]]
             for k, x, y in zip(run[::3], run[1::3], run[2::3])]
    assert ("MARINE", 410, 410) not in marks and ("MARINE", 420, 410) in marks


def test_partial_capture_page_says_captured_up_to(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main, n=3, dur=1120)  # capture stops at loop 448 of a 1120 loop game
    st = rr.render_all(main, tmp_path / "o", video=False)
    assert st["complete"] is False
    html = (tmp_path / "o" / "g.html").read_text(encoding="utf-8")
    assert _page_data(html)["complete"] is False
    assert "Captured up to" in html and '"Game length"' in html
    assert 'D.complete ? "Game length" : "Captured up to"' in html
    main2 = tmp_path / "h.jsonl"
    _write(main2)
    rr.render_all(main2, tmp_path / "o2", video=False)
    assert _page_data((tmp_path / "o2" / "h.html").read_text(encoding="utf-8"))["complete"] is True


def _sentinel_opponent(tmp_path):
    """Opponent sampled to loop 224 only, with a valid terminal record at the game's 1120 (the
    shape extract.capture writes for a terminal sentinel: end.loop is the duration)."""
    p = tmp_path / "g.opp.jsonl"
    _write(p, player_id=2, n=2, dur=1120, units=False, stats_only=True)
    lines = p.read_text(encoding="utf-8").splitlines()
    end = json.loads(lines[-1])
    end.update({"loop": 1120, "t": round(1120 / 22.4, 2), "last_frame_loop": 224})
    p.write_text("\n".join(lines[:-1] + [json.dumps(end)]) + "\n", encoding="utf-8")
    return p


def test_opponent_curve_has_a_gap_past_its_last_sample(tmp_path):
    main = tmp_path / "g.jsonl"
    _write(main)  # loops 0, 224, ... 1120
    _sentinel_opponent(tmp_path)
    st = rr.render_all(main, tmp_path / "o", video=False)  # accepted: the end record is valid
    assert st["opponent_stats"] is True
    data = _page_data((tmp_path / "o" / "g.html").read_text(encoding="utf-8"))
    for g in data["graphs"]:
        # samples at 0 and 224 only; a gap from the first main loop after 224 (448 onward)
        assert g["opp"][2:] == [None] * 4 and None not in g["opp"][:2]
    meta, frames, _ = rr.load_jsonl(main)
    al = rr.align_opponent(frames, rr.load_jsonl(tmp_path / "g.opp.jsonl")[1])
    assert [a is None for a in al] == [False, False, True, True, True, True]
    assert (tmp_path / "o" / "g_stats.png").stat().st_size > 0


def _fr(loop):
    return {"loop": loop, "t": loop / 22.4, "stats": {}}


def test_align_opponent_gap_outside_the_observed_endpoints():
    main = [_fr(int(t * 22.4)) for t in range(0, 101, 10)]  # every 10 s to 1:40
    opp = [_fr(0), _fr(int(60 * 22.4))]  # samples at 0:00 and 1:00 only
    al = rr.align_opponent(main, opp)
    assert [a is None for a in al] == [False] * 7 + [True] * 4  # 1:10, 1:20, 1:30, 1:40
    assert al[6] is opp[1]  # 1:00 is the real last sample
    assert rr.align_opponent([_fr(50)], [_fr(100), _fr(200)]) == [None]  # before the first sample


def test_align_opponent_same_sampling_has_no_gap_at_the_final_frame():
    loops = list(range(0, 1121, 224))
    main = [_fr(n) for n in loops]
    al = rr.align_opponent(main, [_fr(n) for n in loops])
    assert None not in al and al[-1]["loop"] == 1120
