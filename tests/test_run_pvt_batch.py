"""run_pvt_batch.py skip, resume, failure recording and stop rules, extraction faked (no game)."""
import csv
import importlib.util
import json
from pathlib import Path

import pytest

_P = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "run_pvt_batch.py"
_spec = importlib.util.spec_from_file_location("run_pvt_batch", _P)
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)


def _sample(n):
    return [{"stratum": "A" if i < n // 2 else "B", "replay": f"id{i:02d}", "map": "Acropolis LE",
             "protoss_mmr": "5000", "terran_mmr": "4800", "protoss_player_id": "1",
             "protoss_result": "Win", "duration": "600"} for i in range(n)]


def _write_export(path, race="Protoss", every=11):
    meta = {"type": "meta", "replay": f"{path.stem}.SC2Replay", "map_name": "M", "schema": 2,
            "player_id": 1, "players": [{"id": 1, "race": race}], "every_loops": every,
            "result": "Victory"}
    frames = [{"type": "frame", "loop": int(t * 22.4), "t": float(t),
               "units": [[1, "NEXUS", 25.0, 25.0, 2.7, True, 1.0]],
               "stats": {"food_workers": 12 + t // 10, "food_army": 0, "food_used": 12}}
              for t in range(0, 200, 10)]
    end = {"type": "end", "loop": 4400, "t": 200.0, "observed_result": "Victory",
           "truncated": False}
    path.write_text("\n".join(json.dumps(r) for r in [meta, *frames, end]) + "\n", encoding="utf-8")


class Fake:
    def __init__(self, fail_ids=(), error="boom"):
        self.calls, self.fail_ids, self.error = [], set(fail_ids), error

    def __call__(self, replay, out, player_id):
        self.calls.append(replay.name)
        assert player_id == 1
        if replay.stem in self.fail_ids:
            raise rb.ExtractError(self.error)
        _write_export(out)


def _run(tmp_path, sample, fake, **kw):
    return rb.run_batch(sample, tmp_path / "rep", tmp_path / "out", tmp_path / "t.csv", fake,
                        log=lambda m: None, free_fn=lambda: 500.0, **kw)


def _rows(tmp_path):
    return list(csv.DictReader((tmp_path / "t.csv").open(encoding="utf-8")))


def test_plays_all_and_records_rows(tmp_path):
    fake = Fake()
    s = _run(tmp_path, _sample(4), fake)
    assert s["played"] == 4 and s["ok_total"] == 4 and s["failed_total"] == 0
    rows = _rows(tmp_path)
    assert [r["replay"] for r in rows] == ["id00", "id01", "id02", "id03"]
    assert rows[0]["status"] == "ok" and rows[0]["observed_race"] == "Protoss"
    assert rows[0]["workers_3min"] == "30"
    assert rows[0]["stratum"] == "A" and rows[3]["stratum"] == "B"
    assert rows[0]["natural_start_t"] == ""  # never expanded: empty value, reason in missing
    assert "natural_start_t" in rows[0]["missing"]


def test_resume_skips_done_and_complete_exports(tmp_path):
    sample = _sample(4)
    _run(tmp_path, sample[:2], Fake())
    fake = Fake()
    s = _run(tmp_path, sample, fake)
    assert fake.calls == ["id02.SC2Replay", "id03.SC2Replay"]
    assert s["played"] == 2 and s["ok_total"] == 4
    again = Fake()
    assert _run(tmp_path, sample, again)["played"] == 0 and again.calls == []


def test_complete_export_without_row_is_reused_not_replayed(tmp_path):
    (tmp_path / "out").mkdir()
    _write_export(tmp_path / "out" / "id00.jsonl")
    fake = Fake()
    s = _run(tmp_path, _sample(2), fake)
    assert fake.calls == ["id01.SC2Replay"] and s["reused"] == 1 and s["ok_total"] == 2


def test_incomplete_export_is_replayed(tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "id00.jsonl").write_text('{"type":"meta"}\n', encoding="utf-8")
    fake = Fake()
    _run(tmp_path, _sample(1), fake)
    assert fake.calls == ["id00.SC2Replay"] and _rows(tmp_path)[0]["status"] == "ok"


def test_failure_recorded_counted_and_not_retried(tmp_path):
    sample = _sample(3)
    fake = Fake(fail_ids={"id01"}, error="no map\nsecond line")
    s = _run(tmp_path, sample, fake)
    assert s["failed_total"] == 1 and s["ok_total"] == 2
    r = _rows(tmp_path)[1]
    assert r["status"] == "failed" and r["error"] == "no map second line"
    assert r["workers_3min"] == ""
    again = Fake()
    _run(tmp_path, sample, again)
    assert again.calls == []  # a recorded failure is not replayed
    ok = Fake()
    _run(tmp_path, sample, ok, retry_failed=True)
    assert ok.calls == ["id01.SC2Replay"] and _rows(tmp_path)[1]["status"] == "ok"


def test_unusable_export_is_a_failure(tmp_path):
    def bad(replay, out, pid):
        out.write_text(json.dumps({"type": "meta", "schema": 1}) + "\n"
                       + json.dumps({"type": "end"}) + "\n", encoding="utf-8")
    _run(tmp_path, _sample(1), bad)
    r = _rows(tmp_path)[0]
    assert r["status"] == "failed" and "export unusable" in r["error"]


def test_error_text_has_no_home_path():
    assert str(Path.home()) not in rb.clean(f"failed at {Path.home()}/x/y")


def test_stop_on_same_error_repeated(tmp_path):
    fake = Fake(fail_ids={f"id{i:02d}" for i in range(10)}, error="same")
    with pytest.raises(rb.Stop, match="same error 5 times"):
        _run(tmp_path, _sample(10), fake)
    assert len(fake.calls) == 5 and len(_rows(tmp_path)) == 5  # saved before stopping


def test_stop_on_too_many_failures(tmp_path):
    class Varied(Fake):
        def __call__(self, replay, out, pid):
            self.calls.append(replay.name)
            raise rb.ExtractError(f"err {replay.stem}")
    with pytest.raises(rb.Stop, match="more than 2 failures"):
        _run(tmp_path, _sample(10), Varied(), max_failures=2)


def test_stop_on_low_disk(tmp_path):
    fake = Fake()
    with pytest.raises(rb.Stop, match="free disk"):
        rb.run_batch(_sample(2), tmp_path / "rep", tmp_path / "out", tmp_path / "t.csv", fake,
                     log=lambda m: None, free_fn=lambda: 5.0)
    assert fake.calls == []


def test_validated_result_columns_and_fixed_metric_order(tmp_path):
    _run(tmp_path, _sample(1), Fake())
    r = _rows(tmp_path)[0]
    assert r["result"] == "Victory" and r["result_reason"] == ""
    assert r["observed_result"] == "Victory"
    assert rb.TIMING_COLS == rb.timings.METRICS


def test_timings_csv_aliasing_the_sample_is_refused(tmp_path, monkeypatch):
    sample = tmp_path / "s.csv"
    with sample.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rb.SAMPLE_COLUMNS)
        w.writeheader()
        w.writerows(_sample(2))
    before = sample.read_bytes()
    monkeypatch.setenv("SC2PATH", str(tmp_path))
    monkeypatch.setattr("sys.argv", ["r", str(sample), str(tmp_path / "rep"), str(tmp_path / "out"),
                                     str(sample)])
    with pytest.raises(SystemExit, match="same file"):
        rb.main()
    assert sample.read_bytes() == before


def test_save_never_touches_a_sample_named_like_the_staging_file(tmp_path):
    sample_bytes = b"stratum,replay\nA,id00\n"
    (tmp_path / "t.csv.tmp").write_bytes(sample_bytes)  # the old fixed staging name
    _run(tmp_path, _sample(1), Fake())
    assert (tmp_path / "t.csv.tmp").read_bytes() == sample_bytes
    assert _rows(tmp_path)[0]["status"] == "ok"
    assert sorted(p.name for p in tmp_path.iterdir() if p.name.startswith("t.csv")) == [
        "t.csv", "t.csv.tmp"]  # no staging file is left behind


def test_old_format_checkpoint_is_refused_and_unchanged(tmp_path):
    old = tmp_path / "t.csv"
    old.write_bytes(b"stratum,replay,map,status\nA,id00,M,ok\n")
    before = old.read_bytes()
    fake = Fake()
    with pytest.raises(SystemExit, match="different column header"):
        _run(tmp_path, _sample(2), fake)
    assert old.read_bytes() == before and fake.calls == []


def _export_for_player(out, player_id, result, race="Protoss"):
    _write_export(out, race=race)
    recs = [json.loads(ln) for ln in out.read_text(encoding="utf-8").splitlines()]
    recs[0].update({"player_id": player_id, "result": result})
    recs[0]["players"] = [{"id": player_id, "race": race, "result": result}]
    recs[-1]["observed_result"] = result
    out.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def test_cached_export_of_the_other_player_is_not_reused(tmp_path):
    (tmp_path / "out").mkdir()
    _export_for_player(tmp_path / "out" / "id00.jsonl", 2, "Defeat", race="Terran")
    fake = Fake()  # re-extracts player 1, which wins
    s = _run(tmp_path, _sample(1), fake)
    assert fake.calls == ["id00.SC2Replay"] and s["reused"] == 0 and s["played"] == 1
    r = _rows(tmp_path)[0]
    assert r["status"] == "ok" and r["observed_race"] == "Protoss" and r["result"] == "Victory"


def test_wrong_perspective_after_extraction_is_a_failure_without_a_result(tmp_path):
    def wrong(replay, out, pid):
        _export_for_player(out, 2, "Defeat", race="Terran")  # the opposite result and race
    _run(tmp_path, _sample(1), wrong)
    r = _rows(tmp_path)[0]
    assert r["status"] == "failed" and "player 2" in r["error"] and r["result"] == ""


def test_observed_non_protoss_is_never_ok(tmp_path):
    def terran(replay, out, pid):
        _write_export(out, race="Terran")  # right player_id, wrong race
    _run(tmp_path, _sample(1), terran)
    r = _rows(tmp_path)[0]
    assert r["status"] == "failed" and "not Protoss" in r["error"] and r["result"] == ""


def _seed_checkpoint(tmp_path, statuses):
    """Run three replays, then rewrite the checkpoint with the given statuses (a failure row has no
    result columns), as the previous run would have left it."""
    _run(tmp_path, _sample(3), Fake())
    rows = _rows(tmp_path)
    for r, st in zip(rows, statuses):
        r["status"] = st
        if st == "failed":
            r["error"] = "boom"
    rb.save(tmp_path / "t.csv", rows)
    return rows


def test_limit_retry_keeps_the_other_checkpoint_rows(tmp_path):
    _seed_checkpoint(tmp_path, ["failed", "ok", "ok"])
    before = _rows(tmp_path)
    fake = Fake()
    _run(tmp_path, _sample(3), fake, limit=1, retry_failed=True)
    after = _rows(tmp_path)
    assert fake.calls == []  # the complete export is cached
    assert [r["replay"] for r in after] == ["id00", "id01", "id02"]
    assert after[0]["status"] == "ok"
    assert after[1:] == before[1:]


def test_checkpoint_of_a_different_sample_is_refused_and_unchanged(tmp_path):
    _run(tmp_path, _sample(3), Fake())
    before = (tmp_path / "t.csv").read_bytes()
    fake = Fake()
    other = _sample(2)[1:] + [dict(_sample(1)[0], replay="zz99")]  # id01 in common, zz99 new
    with pytest.raises(SystemExit, match="different sample"):
        _run(tmp_path, other, fake)
    assert (tmp_path / "t.csv").read_bytes() == before and fake.calls == []


def test_limit_failure_rules_count_only_the_selected_rows(tmp_path):
    _seed_checkpoint(tmp_path, ["failed", "failed", "failed"])
    rows = _rows(tmp_path)
    rows += [dict(rows[0], replay="id03", status="failed", error="boom")]
    rb.save(tmp_path / "t.csv", rows)
    for rid in ("id00", "id01"):
        (tmp_path / "out" / f"{rid}.jsonl").unlink()  # so the retry extracts, and fails again
    fake = Fake(fail_ids={"id00", "id01"}, error="e")
    s = _run(tmp_path, _sample(4), fake, limit=2, retry_failed=True, max_failures=2, max_repeat=9)
    assert fake.calls == ["id00.SC2Replay", "id01.SC2Replay"]  # the second retry still ran
    assert s["failed_total"] == 2 and s["ok_total"] == 0 and s["total"] == 2


def test_limit_summary_counts_use_the_selected_rows(tmp_path):
    _run(tmp_path, _sample(4), Fake())
    s = _run(tmp_path, _sample(4), Fake(), limit=1)
    assert s["ok_total"] == 1 and s["total"] == 1 and s["failed_total"] == 0


def test_checkpoint_ok_stats_only_export_is_re_extracted(tmp_path):
    (tmp_path / "out").mkdir()
    _stats_only_export(tmp_path / "out" / "id00.jsonl")
    row = rb.base_row(_sample(1)[0])
    row.update({"status": "ok", "observed_race": "Protoss"})  # the previous implementation's row
    rb.save(tmp_path / "t.csv", [row])
    fake = Fake()
    _run(tmp_path, _sample(1), fake)
    r = _rows(tmp_path)[0]
    assert fake.calls == ["id00.SC2Replay"] and r["status"] == "ok"
    assert r["workers_3min"] == "30"


def test_checkpoint_ok_row_with_a_missing_export_is_reprocessed(tmp_path):
    _run(tmp_path, _sample(1), Fake())
    (tmp_path / "out" / "id00.jsonl").unlink()
    fake = Fake()
    _run(tmp_path, _sample(1), fake)
    assert fake.calls == ["id00.SC2Replay"] and _rows(tmp_path)[0]["status"] == "ok"


def test_ok_row_that_differs_from_its_usable_export_is_rewritten_without_extraction(tmp_path):
    _run(tmp_path, _sample(2), Fake())
    rows = _rows(tmp_path)
    good = dict(rows[0])
    rows[0]["result"] = ""
    rows[0]["workers_3min"] = "7"  # an interrupted repair left stale values beside the new export
    rows[0]["extract_s"] = "12.5"
    rb.save(tmp_path / "t.csv", rows)
    logs, fake = [], Fake()
    s = rb.run_batch(_sample(2), tmp_path / "rep", tmp_path / "out", tmp_path / "t.csv", fake,
                     log=logs.append, free_fn=lambda: 500.0)
    after = _rows(tmp_path)
    assert fake.calls == [] and s["refreshed_from_cache"] == 1 and s["reused"] == 0
    assert after[0] == dict(good, extract_s="12.5") and after[1] == rows[1]
    assert any("id00" in m and "workers_3min" in m for m in logs)


def test_ok_row_equal_to_its_export_is_left_byte_identical_and_not_written(tmp_path, monkeypatch):
    _run(tmp_path, _sample(2), Fake())
    before = (tmp_path / "t.csv").read_bytes()
    writes = []
    monkeypatch.setattr(rb, "save", lambda *a, **k: writes.append(a))
    fake = Fake()
    s = _run(tmp_path, _sample(2), fake)
    assert fake.calls == [] and writes == [] and s["refreshed_from_cache"] == 0
    assert (tmp_path / "t.csv").read_bytes() == before


def _measured_ok_checkpoint(tmp_path):
    """An ok row with measured values and no cache and no replay."""
    row = rb.base_row(_sample(1)[0])
    row.update({"status": "ok", "observed_race": "Protoss", "result": "Victory",
                "observed_result": "Victory", "workers_5min": "67", "extract_s": "30.1",
                "game_length_s": "812.5", "jsonl_bytes": "123456"})
    rb.save(tmp_path / "t.csv", [row])
    return row


def test_failed_refresh_keeps_measured_values_and_marks_the_row_unverified(tmp_path):
    old = _measured_ok_checkpoint(tmp_path)
    fake = Fake(fail_ids={"id00"}, error="replay file not found: id00.SC2Replay")
    s = _run(tmp_path, _sample(1), fake)
    r = _rows(tmp_path)[0]
    assert r["status"] == "unverified" and "not found" in r["error"]
    assert {k: v for k, v in r.items() if k not in ("status", "error")} == {
        k: v for k, v in old.items() if k not in ("status", "error")}
    assert s["unverified_total"] == 1 and s["failed_total"] == 1 and s["ok_total"] == 0
    # a normal resume skips it; --retry-failed tries again and keeps the values while it fails
    again = Fake(fail_ids={"id00"})
    _run(tmp_path, _sample(1), again)
    assert again.calls == [] and _rows(tmp_path)[0]["status"] == "unverified"
    _run(tmp_path, _sample(1), Fake(fail_ids={"id00"}), retry_failed=True)
    r = _rows(tmp_path)[0]
    assert r["status"] == "unverified" and r["workers_5min"] == "67" and r["result"] == "Victory"
    ok = Fake()  # the replay is available again
    _run(tmp_path, _sample(1), ok, retry_failed=True)
    r = _rows(tmp_path)[0]
    assert ok.calls == ["id00.SC2Replay"] and r["status"] == "ok" and r["error"] == ""
    assert r["workers_5min"] == ""  # the new measurement replaces the old one


def test_unverified_row_counts_toward_the_stop_rules(tmp_path):
    _run(tmp_path, _sample(3), Fake())
    for i in range(3):
        (tmp_path / "out" / f"id{i:02d}.jsonl").unlink()
    fake = Fake(fail_ids={"id00", "id01", "id02"}, error="gone")
    with pytest.raises(rb.Stop, match="same error 2 times"):
        _run(tmp_path, _sample(3), fake, max_repeat=2)
    assert [r["status"] for r in _rows(tmp_path)] == ["unverified", "unverified", "ok"]


def test_checkpoint_ok_row_with_other_sample_columns_is_reprocessed(tmp_path):
    _run(tmp_path, _sample(1), Fake())
    changed = [dict(_sample(1)[0], stratum="Z")]
    fake = Fake()
    s = _run(tmp_path, changed, fake)  # rebuilt from the usable cached export
    assert fake.calls == [] and s["reused"] == 1 and _rows(tmp_path)[0]["stratum"] == "Z"


def test_cached_export_at_another_interval_is_re_extracted(tmp_path):
    (tmp_path / "out").mkdir()
    _write_export(tmp_path / "out" / "id00.jsonl", every=44)
    fake = Fake()
    s = _run(tmp_path, _sample(1), fake)
    assert fake.calls == ["id00.SC2Replay"] and s["reused"] == 0
    assert rb.export_interval(tmp_path / "out" / "id00.jsonl") == 11


def test_checkpoint_ok_row_with_an_export_at_another_interval_is_re_extracted(tmp_path):
    _run(tmp_path, _sample(1), Fake())
    _write_export(tmp_path / "out" / "id00.jsonl", every=44)
    fake = Fake()
    _run(tmp_path, _sample(1), fake)
    assert fake.calls == ["id00.SC2Replay"]


def test_extraction_at_another_interval_is_never_ok(tmp_path):
    _run(tmp_path, _sample(1), lambda replay, out, pid: _write_export(out, every=44))
    r = _rows(tmp_path)[0]
    assert r["status"] == "failed" and "every 44 loops" in r["error"] and r["result"] == ""


def test_cached_export_without_an_interval_or_of_another_replay_is_not_reused(tmp_path):
    (tmp_path / "out").mkdir()
    p = tmp_path / "out" / "id00.jsonl"
    _write_export(p)
    recs = [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines()]
    del recs[0]["every_loops"]
    p.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")
    assert not rb.usable_cache(p, 1, "id00")
    _write_export(p)
    assert rb.usable_cache(p, 1, "id00") and not rb.usable_cache(p, 1, "id01")


def test_extractor_command_passes_the_interval(tmp_path, monkeypatch):
    seen = {}

    class P:
        returncode = 0

        def __init__(self, cmd, **kw):
            seen["cmd"] = cmd

        def communicate(self, timeout=None):
            return "", None

        def poll(self):
            return 0
    monkeypatch.setattr(rb.subprocess, "Popen", P)
    (tmp_path / "x.SC2Replay").write_bytes(b"")
    rb.make_extractor("py", 5)(tmp_path / "x.SC2Replay", tmp_path / "x.jsonl", 1)
    assert seen["cmd"][-2:] == ["--every-loops", "11"]


def test_legacy_ok_row_of_the_wrong_race_is_reprocessed(tmp_path):
    (tmp_path / "out").mkdir()
    _export_for_player(tmp_path / "out" / "id00.jsonl", 2, "Defeat", race="Terran")
    row = rb.base_row(_sample(1)[0])
    row.update({"status": "ok", "observed_race": "Terran"})  # same header, previous revision
    rb.save(tmp_path / "t.csv", [row])
    fake = Fake()
    _run(tmp_path, _sample(1), fake)  # no --retry-failed: an ok row still gets rechecked
    r = _rows(tmp_path)[0]
    assert fake.calls == ["id00.SC2Replay"]
    assert r["status"] == "ok" and r["observed_race"] == "Protoss"


def _stats_only_export(path):
    _write_export(path)
    recs = [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines()]
    recs[0]["stats_only"] = True
    for r in recs[1:-1]:
        r["units"] = []
    path.write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")


def test_cached_stats_only_export_is_re_extracted(tmp_path):
    (tmp_path / "out").mkdir()
    _stats_only_export(tmp_path / "out" / "id00.jsonl")
    fake = Fake()
    s = _run(tmp_path, _sample(1), fake)
    assert fake.calls == ["id00.SC2Replay"] and s["reused"] == 0
    assert _rows(tmp_path)[0]["status"] == "ok"


def test_stats_only_after_extraction_is_never_ok(tmp_path):
    _run(tmp_path, _sample(1), lambda replay, out, pid: _stats_only_export(out))
    r = _rows(tmp_path)[0]
    assert r["status"] == "failed" and "stats-only" in r["error"] and r["result"] == ""


def test_sample_at_a_derived_export_path_is_refused_untouched(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    sample = out / "id00.jsonl"
    with sample.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rb.SAMPLE_COLUMNS)
        w.writeheader()
        w.writerows(_sample(2))
    before = sample.read_bytes()
    fake = Fake()
    with pytest.raises(SystemExit, match="same file"):
        rb.run_batch(rb.load_sample(sample), tmp_path / "rep", out, tmp_path / "t.csv", fake,
                     log=lambda m: None, free_fn=lambda: 500.0, sample_path=sample)
    assert fake.calls == [] and sample.read_bytes() == before and not (tmp_path / "t.csv").exists()


def _summarizer():
    p = Path(__file__).resolve().parents[1] / "scripts" / "replay_data" / "summarize_pvt_batch.py"
    spec = importlib.util.spec_from_file_location("summarize_pvt_batch", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_unverified_row_takes_its_sample_columns_from_the_current_sample(tmp_path):
    _run(tmp_path, _sample(1), Fake())  # id00: stratum A, Win, ok
    old = _rows(tmp_path)[0]
    (tmp_path / "out" / "id00.jsonl").unlink()
    moved = [dict(_sample(1)[0], stratum="B", protoss_result="Loss", protoss_mmr="5200",
                  terran_mmr="4900", map="Other LE")]
    _run(tmp_path, moved, Fake(fail_ids={"id00"}, error="gone"))
    r = _rows(tmp_path)[0]
    assert r["status"] == "unverified" and r["workers_3min"] == old["workers_3min"]
    assert (r["stratum"], r["protoss_result"], r["protoss_mmr"], r["terran_mmr"], r["map"]) == (
        "B", "Loss", "5200", "4900", "Other LE")
    text = _summarizer().summary(_rows(tmp_path))
    assert "## Stratum B" in text and "## Stratum A" not in text
    assert "0 wins, 1 losses" in text.split("## Stratum B")[1]


def test_held_row_skipped_without_retry_still_takes_the_current_sample_columns(tmp_path):
    _seed_checkpoint(tmp_path, ["failed", "ok", "ok"])
    moved = _sample(3)
    moved[0] = dict(moved[0], stratum="B", protoss_result="Loss")
    fake = Fake()
    _run(tmp_path, moved, fake)  # no --retry-failed: not retried, but not left in a stale group
    r = _rows(tmp_path)[0]
    assert fake.calls == [] and r["status"] == "failed" and r["error"] == "boom"
    assert (r["stratum"], r["protoss_result"]) == ("B", "Loss")


def _break_frames(path):
    """Keep the meta and the end record, drop every frame: passes the reuse test, builds no row."""
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([lines[0], lines[-1]]) + "\n", encoding="utf-8")


def test_retry_re_extracts_when_the_cache_cannot_build_a_row(tmp_path):
    _run(tmp_path, _sample(1), Fake())
    good = _rows(tmp_path)[0]
    cache = tmp_path / "out" / "id00.jsonl"
    _break_frames(cache)
    assert rb.usable_cache(cache, 1, "id00")  # header and end record look fine
    _run(tmp_path, _sample(1), Fake())  # a normal resume: kept, but unverified
    assert _rows(tmp_path)[0]["status"] == "unverified"
    fake = Fake()
    s = _run(tmp_path, _sample(1), fake, retry_failed=True)
    r = _rows(tmp_path)[0]
    assert fake.calls == ["id00.SC2Replay"] and r["status"] == "ok" and s["ok_total"] == 1
    assert {k: v for k, v in r.items() if k != "extract_s"} == {
        k: v for k, v in good.items() if k != "extract_s"}


def test_retry_keeps_the_prior_measurements_when_extraction_also_fails(tmp_path):
    _run(tmp_path, _sample(1), Fake())
    good = _rows(tmp_path)[0]
    _break_frames(tmp_path / "out" / "id00.jsonl")
    fake = Fake(fail_ids={"id00"}, error="gone")
    _run(tmp_path, _sample(1), fake, retry_failed=True)
    r = _rows(tmp_path)[0]
    assert fake.calls == ["id00.SC2Replay"] and r["status"] == "unverified"
    assert "gone" in r["error"] and r["workers_3min"] == good["workers_3min"]


def _edit_last_frame(path, drop=(), **set_):
    lines = path.read_text(encoding="utf-8").splitlines()
    fr = json.loads(lines[-2])
    for k in drop:
        fr.pop(k)
    fr.update(set_)
    lines[-2] = json.dumps(fr)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.mark.parametrize("edit", [{"drop": ["t"]}, {"t": "late"}])
def test_malformed_frame_is_an_unusable_cache_not_an_abort(tmp_path, edit):
    _run(tmp_path, _sample(1), Fake())
    good = _rows(tmp_path)[0]
    cache = tmp_path / "out" / "id00.jsonl"
    _edit_last_frame(cache, **edit)
    assert rb.usable_cache(cache, 1, "id00")  # header and end record look fine
    _run(tmp_path, _sample(1), Fake())  # a normal resume must not abort or stay ok
    r = _rows(tmp_path)[0]
    assert r["status"] == "unverified" and "malformed record" in r["error"]
    fake = Fake()
    _run(tmp_path, _sample(1), fake, retry_failed=True)
    r = _rows(tmp_path)[0]
    assert fake.calls == ["id00.SC2Replay"] and r["status"] == "ok"
    assert {k: v for k, v in r.items() if k != "extract_s"} == {
        k: v for k, v in good.items() if k != "extract_s"}


@pytest.mark.parametrize("bad", ["not json", "[1, 2]", "5", '{"type": "frame", "t": 1'])
def test_malformed_record_in_the_middle_never_aborts_and_is_never_ok(tmp_path, bad):
    _run(tmp_path, _sample(1), Fake())
    cache = tmp_path / "out" / "id00.jsonl"
    lines = cache.read_text(encoding="utf-8").splitlines()
    lines.insert(3, bad)
    cache.write_text("\n".join(lines) + "\n", encoding="utf-8")
    _run(tmp_path, _sample(1), Fake())
    assert _rows(tmp_path)[0]["status"] == "unverified"
    fake = Fake()
    _run(tmp_path, _sample(1), fake, retry_failed=True)
    assert fake.calls == ["id00.SC2Replay"] and _rows(tmp_path)[0]["status"] == "ok"


def test_end_record_that_is_not_an_object_is_an_incomplete_export(tmp_path):
    cache = tmp_path / "e.jsonl"
    _write_export(cache)
    lines = cache.read_text(encoding="utf-8").splitlines()
    cache.write_text("\n".join(lines[:-1] + ["[1]"]) + "\n", encoding="utf-8")
    assert rb.is_complete(cache) is False
