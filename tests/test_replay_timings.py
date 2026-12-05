"""replay_view timings.py on synthetic frames (no game)."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_view" / "timings.py"
_spec = importlib.util.spec_from_file_location("replay_timings", _P)
tm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tm)
render = tm.render

MAIN = [1, "NEXUS", 25.0, 25.0, 2.7, True, 1.0]
NAT_X = (60.0, 60.0)


def _row(kind, x, y, hp=1.0, struct=True, al=1):
    return [al, kind, x, y, 1.0, struct, hp]


def _frame(t, workers=12, army=0, extra=()):
    units = [list(MAIN), [3, "MINERALFIELD", 30.0, 30.0, 1.1, True, 1.0]] + [list(e) for e in extra]
    return {"type": "frame", "loop": int(t * 22.4), "t": t, "units": units,
            "stats": {"food_workers": workers, "food_army": army, "food_used": workers + army}}


def _meta(race="Protoss", **kw):
    m = {"type": "meta", "replay": "r.SC2Replay", "map_name": "Test LE", "schema": 2,
         "player_id": 1, "every_loops": 11,
         "players": [{"id": 1, "race": race}, {"id": 2, "race": "Terran"}]}
    m.update(kw)
    return m


def _game(until=400, step=10):
    """Protoss: natural starts 100 s, full health 170 s; gases 60 s and 120 s; enemy seen 200 s."""
    frames = []
    t = 0
    while t <= until:
        extra = []
        if t >= 60:
            extra.append(_row("ASSIMILATOR", 20, 20))
        if t >= 120:
            extra.append(_row("ASSIMILATOR", 30, 20))
        if t >= 100:
            extra.append(_row("NEXUS", *NAT_X, hp=min(1.0, 0.1 + 0.9 * (t - 100) / 70)))
        if t >= 200:
            extra.append(_row("SCV", 80, 80, struct=False, al=4))
        if t >= 220:
            extra.append(_row("MARINE", 81, 80, struct=False, al=4))
        frames.append(_frame(t, workers=12 + t // 10, army=t // 20, extra=extra))
        t += step
    end = {"type": "end", "loop": int(until * 22.4), "t": until, "observed_result": "Victory"}
    return _meta(), frames, end


def v(tim, k):
    return tim[k]["value"]


def test_full_game():
    tim = tm.compute_timings(*_game())
    assert v(tim, "workers_3min") == 12 + 18
    assert v(tim, "workers_5min") == 12 + 30
    assert v(tim, "workers_8min") is None and "ends before 8" in tim["workers_8min"]["reason"]
    assert v(tim, "peak_workers") == 12 + 40
    assert v(tim, "natural_start_t") == 100
    assert v(tim, "natural_complete_t") == 170  # hp reaches 1.0 at 170 s
    assert v(tim, "second_gas_t") == 120
    assert v(tim, "army_4min") == 12 and v(tim, "army_5min") == 15 and v(tim, "army_6min") == 18
    assert v(tim, "contact_any_t") == 200 and v(tim, "army_at_contact_any") == 10
    assert v(tim, "contact_army_t") == 220 and v(tim, "contact_army_type") == "MARINE"
    assert v(tim, "army_at_contact_army") == 11
    assert all(d["reason"] is None for d in tim.values() if d["value"] is not None)
    assert all(d["reason"] for d in tim.values() if d["value"] is None)


def test_no_expansion_no_gas_no_contact():
    meta, frames, end = _game()
    for fr in frames:
        main = fr["units"][0]
        fr["units"] = [u for u in fr["units"] if u is main or u[1] not in ("NEXUS", "ASSIMILATOR")]
        fr["units"] = [u for u in fr["units"] if u[0] != 4]
    tim = tm.compute_timings(meta, frames, end)
    for k in ("natural_start_t", "natural_complete_t"):
        assert v(tim, k) is None and "no second townhall" in tim[k]["reason"]
    assert v(tim, "second_gas_t") is None and "fewer than two" in tim["second_gas_t"]["reason"]
    assert v(tim, "contact_any_t") is None and v(tim, "army_at_contact_any") is None
    assert v(tim, "workers_3min") is not None


def test_one_gas_is_not_second_gas():
    meta, frames, end = _game()
    for fr in frames:
        fr["units"] = [u for u in fr["units"] if not (u[1] == "ASSIMILATOR" and u[2] == 30.0)]
    assert v(tm.compute_timings(meta, frames, end), "second_gas_t") is None


def test_game_ends_before_milestones():
    meta, frames, end = _game(until=130)
    tim = tm.compute_timings(meta, frames, end)
    assert v(tim, "workers_3min") is None and v(tim, "army_4min") is None
    assert v(tim, "peak_workers") == 12 + 13
    assert v(tim, "natural_start_t") == 100
    nc = tim["natural_complete_t"]
    assert nc["value"] is None and "never reached full health" in nc["reason"]
    assert v(tim, "second_gas_t") == 120


def test_never_complete_when_destroyed_early():
    meta, frames, end = _game()
    for fr in frames:  # natural dies at 60 percent health and is never seen again
        if fr["t"] >= 140:
            fr["units"] = [u for u in fr["units"] if not (u[1] == "NEXUS" and u[2] == 60.0)]
    tim = tm.compute_timings(meta, frames, end)
    assert v(tim, "natural_start_t") == 100 and v(tim, "natural_complete_t") is None


def test_townhall_types_per_race():
    for race, main, nat in (("Terran", "COMMANDCENTER", "ORBITALCOMMAND"),
                            ("Zerg", "HATCHERY", "LAIR")):
        meta, frames, end = _game()
        meta["players"][0]["race"] = race
        for fr in frames:
            for u in fr["units"]:
                if u[1] == "NEXUS":
                    u[1] = main if u[2] == 25.0 else nat
                if u[1] == "ASSIMILATOR":
                    u[1] = "REFINERY" if race == "Terran" else "EXTRACTOR"
        tim = tm.compute_timings(meta, frames, end)
        assert v(tim, "natural_start_t") == 100, race
        assert v(tim, "second_gas_t") == 120, race


def test_wrong_race_types_are_ignored():
    meta, frames, end = _game()
    meta["players"][0]["race"] = "Zerg"  # NEXUS is not a Zerg townhall
    tim = tm.compute_timings(meta, frames, end)
    assert v(tim, "natural_start_t") is None


def test_race_missing_and_stats_only():
    meta, frames, end = _game()
    meta["players"] = []
    tim = tm.compute_timings(meta, frames, end)
    ns = tim["natural_start_t"]
    assert ns["value"] is None and "race not recorded" in ns["reason"]
    assert v(tim, "workers_3min") == 30  # stats do not need the race
    meta, frames, end = _game()
    meta["stats_only"] = True
    for fr in frames:
        fr["units"] = []
    tim = tm.compute_timings(meta, frames, end)
    assert "stats-only" in tim["second_gas_t"]["reason"] and v(tim, "army_5min") == 15


def test_legacy_export_abstains_and_old_stats_give_none(tmp_path):
    p = tmp_path / "old.jsonl"
    meta, frames, end = _game()
    meta.pop("schema")
    p.write_text("\n".join(json.dumps(r) for r in [meta, *frames, end]) + "\n", encoding="utf-8")
    with pytest.raises(render.ReplayFormatError):
        render.load_jsonl(p)
    meta, frames, end = _game()
    for fr in frames:  # a schema 2 export from before food_army was recorded
        del fr["stats"]["food_army"]
    tim = tm.compute_timings(meta, frames, end)
    assert v(tim, "army_4min") is None and "not recorded" in tim["army_4min"]["reason"]
    assert v(tim, "army_at_contact_any") is None and v(tim, "contact_any_t") == 200
    assert v(tim, "workers_3min") == 30


def test_cli_table_and_csv(tmp_path, capsys, monkeypatch):
    meta, frames, end = _game()
    p = tmp_path / "g.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in [meta, *frames, end]) + "\n", encoding="utf-8")
    out = tmp_path / "o.csv"
    monkeypatch.setattr("sys.argv", ["timings.py", str(p), "--csv", str(out)])
    assert tm.main() == 0
    text = capsys.readouterr().out
    assert "natural_start_t" in text and "1:40" in text and "workers_8min" in text
    assert "None (" in text
    monkeypatch.setattr("sys.argv", ["timings.py", str(p), "--csv", str(out)])
    assert tm.main() == 0
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert len(rows) == 2 and rows[0]["natural_start_t"] == "100"
    assert rows[0]["workers_8min"] == "" and "workers_8min" in rows[0]["missing"]


def test_cli_abstains_on_legacy(tmp_path, capsys, monkeypatch):
    p = tmp_path / "old.jsonl"
    p.write_text(json.dumps({"type": "meta", "schema": 1}) + "\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["timings.py", str(p)])
    assert tm.main() == 2
    assert "abstain" in capsys.readouterr().err


def _jsonl(path, meta, frames, end):
    path.write_text("\n".join(json.dumps(r) for r in [meta, *frames, end]) + "\n", encoding="utf-8")


def _stats_only_export(tmp_path):
    meta, frames, end = _game()
    meta["stats_only"] = True
    for fr in frames:
        fr["units"] = []
    p = tmp_path / "s.jsonl"
    _jsonl(p, meta, frames, end)
    return p


def test_column_order_is_fixed_for_both_append_orders(tmp_path, monkeypatch):
    full = tmp_path / "f.jsonl"
    _jsonl(full, *_game())
    stats_only = _stats_only_export(tmp_path)
    for name, order in (("a.csv", (stats_only, full)), ("b.csv", (full, stats_only))):
        out = tmp_path / name
        for p in order:
            monkeypatch.setattr("sys.argv", ["timings.py", str(p), "--csv", str(out)])
            assert tm.main() == 0
        rows = list(csv.DictReader(out.open(encoding="utf-8")))
        assert list(rows[0]) == tm.CSV_HEAD
        by = {("stats" if "unit rows" in r["missing"] else "full"): r for r in rows}
        assert by["full"]["contact_army_t"] == "220" and by["full"]["army_at_contact_any"] == "10"
        assert by["full"]["contact_army_type"] == "MARINE"
        assert by["stats"]["contact_army_t"] == "" and by["stats"]["contact_army_type"] == ""
    for p in (full, stats_only):
        meta, frames, end = render.load_jsonl(p)
        assert list(tm.compute_timings(meta, frames, end)) == tm.METRICS


def test_misaligned_existing_header_is_refused(tmp_path, monkeypatch, capsys):
    full = tmp_path / "f.jsonl"
    _jsonl(full, *_game())
    out = tmp_path / "o.csv"
    out.write_text("replay,map\nx,y\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["timings.py", str(full), "--csv", str(out)])
    assert tm.main() == 2 and "header differs" in capsys.readouterr().err
    assert out.read_text(encoding="utf-8") == "replay,map\nx,y\n"


def _row_of(meta, frames, end):
    head, row = tm.csv_row(meta, end, tm.compute_timings(meta, frames, end))
    return dict(zip(head, row))


def test_result_column_is_validated():
    meta, frames, end = _game()
    meta["result"] = "Victory"
    r = _row_of(meta, frames, end)
    assert r["result"] == "Victory" and r["result_reason"] == ""
    assert r["observed_result"] == "Victory"
    meta["result"] = "Defeat"  # header disagrees with the terminal observation
    r = _row_of(meta, frames, end)
    assert r["result"] == "" and "conflict" in r["result_reason"]
    assert r["observed_result"] == "Victory"
    meta, frames, end = _game()
    meta["result"] = "Victory"
    end["truncated"] = True  # a truncated end record carrying a result
    r = _row_of(meta, frames, end)
    assert r["result"] == "" and r["result_reason"] == "truncated end record"
    assert r["observed_result"] == "Victory"
    meta, frames, end = _game()
    meta["result"] = "Victory"
    meta["game_duration_loops"] = end["loop"] + 30  # observation ends a little before the header
    r = _row_of(meta, frames, end)
    assert r["result"] == "Victory" and r["end_shortfall_loops"] == 30
    meta["game_duration_loops"] = end["loop"] + 7000  # no loop rule: the shortfall is audit only
    r = _row_of(meta, frames, end)
    assert r["result"] == "Victory" and r["end_shortfall_loops"] == 7000
    meta, frames, end = _game()
    meta["result"] = "Victory"
    assert _row_of(meta, frames, end)["result"] == "Victory"
    meta.pop("result")
    r = _row_of(meta, frames, end)
    assert r["result"] == "" and r["result_reason"] == "no header result"
    meta, frames, end = _game()
    meta["result"] = "Victory"
    end.pop("observed_result")
    r = _row_of(meta, frames, end)
    assert r["result"] == "" and r["result_reason"] == "no observation result"
