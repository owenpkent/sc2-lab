"""Per-game resource record and batch tables: no StarCraft II needed."""
import asyncio
import json
from types import SimpleNamespace

import pytest

from bots.protoss_v5 import ProtossV5
from scripts import batch_summary, game_log, run_local


class _Halls(list):
    amount = property(len)


def _bot(time, gas=0, upgrades=()):
    score = SimpleNamespace(**dict.fromkeys(
        ("collection_rate_minerals", "collection_rate_vespene", "collected_minerals",
         "collected_vespene", "spent_minerals", "spent_vespene", "lost_minerals_army",
         "lost_vespene_army", "killed_minerals_army", "killed_vespene_army"), 10.0))
    names = [SimpleNamespace(name=u) for u in upgrades]
    units = [SimpleNamespace(type_id=SimpleNamespace(name=n)) for n in ("PROBE", "ZEALOT")]
    return SimpleNamespace(
        structures=[SimpleNamespace(type_id=SimpleNamespace(name="WARPGATE"))],
        time=time, minerals=50, vespene=gas, units=units, supply_workers=22, supply_army=2,
        supply_used=24, supply_cap=31, townhalls=_Halls([SimpleNamespace(energy=60.0)]),
        state=SimpleNamespace(score=score, upgrades=names))


def _record(result, arm, end, gas, upgrades=()):
    log = game_log.GameLog()
    for t in range(0, end + 1, 10):
        log.step(_bot(t, gas, upgrades if t >= 100 else ()))
    return log.record(result=result, arm=arm)


def test_samples_every_thirty_seconds_and_upgrades_once():
    r = _record("Defeat", "x", 120, 400, ("CHARGE",))
    assert [s["t"] for s in r["samples"]] == [0, 30, 60, 90, 120]
    assert r["upgrades"] == [{"name": "CHARGE", "t": 100}]
    assert r["end"]["gas"] == 400 and r["end"]["units"] == {"ZEALOT": 1}
    assert "unspent 50/400" in game_log.one_line(r) and "CHARGE 100s" in game_log.one_line(r)


def test_attach_runs_the_bot_step_first():
    log, calls = game_log.GameLog(), []
    bot = _bot(5)

    async def on_step(iteration):
        calls.append((iteration, log.last))

    bot.on_step = on_step
    asyncio.run(game_log.attach(bot, log).on_step(3))
    assert calls == [(3, None)] and log.last["t"] == 5


def test_game_with_no_step_is_reported():
    record = game_log.GameLog().record(result="Defeat", arm=None)
    assert "no step" in game_log.one_line(record)
    assert "losses (1)" in batch_summary.table([record])


def test_batch_table_groups_by_arm_and_result():
    md = batch_summary.table([_record("Defeat", "a", 330, 400, ("CHARGE",)),
                              _record("Victory", "b", 200, 90)])
    assert "| a losses (1) | b wins (1) |" in md
    assert "| Unspent gas at 5:00 | 400 (n=1) | - |" in md
    assert "| Upgrade CHARGE | 1/1, 100 s | 0/1 |" in md


def test_batch_summary_abstains_without_files(tmp_path):
    assert batch_summary.main([str(tmp_path)]) == 2
    assert batch_summary.main([str(tmp_path / "none")]) == 2


def test_switches():
    assert run_local.parse_switches(["UPGRADES=off"], ProtossV5) == {"UPGRADES": False}
    for bad in ("NOPE=on", "UPGRADES=maybe", "UPGRADES", "UPGRADES=on,UPGRADES=off"):
        with pytest.raises(ValueError):
            run_local.parse_switches(bad.split(","), ProtossV5)


def test_ties_and_crashes_are_not_losses():
    md = batch_summary.table([_record(r, "a", 200, 90) for r in
                              ("Defeat", "Tie", "Undecided", "Crash", "Victory")])
    assert "| a crashes (1) | a draws (2) | a losses (1) | a wins (1) |" in md


def _write(tmp_path, name, record):
    game_log.write(tmp_path / f"{name}.summary.json", record)


def test_batch_summary_abstains_on_a_wrong_game_count(tmp_path, capsys):
    for i in range(3):
        _write(tmp_path, f"g{i}", _record("Victory", "a", 200, 90))
    assert batch_summary.main(["--expect", "3", str(tmp_path)]) == 0
    assert batch_summary.main(["--expect", "4", str(tmp_path)]) == 2
    assert "3 games, expected 4" in capsys.readouterr().err
    assert batch_summary.main(["--expect"]) == 2


@pytest.mark.parametrize("arm", ["a", None])
def test_batch_summary_abstains_when_an_arm_mixes_switches(tmp_path, capsys, arm):
    for i, on in enumerate((True, False)):
        record = {**_record("Victory", arm, 200, 90), "switches": {"UPGRADES": on}}
        _write(tmp_path, f"g{i}", record)
    assert batch_summary.main([str(tmp_path)]) == 2
    assert f"mixed setups in arm {arm or 'all'}" in capsys.readouterr().err


def test_a_crashed_game_still_leaves_a_summary(tmp_path, monkeypatch):
    monkeypatch.setattr(run_local, "ROOT", tmp_path)
    monkeypatch.setattr(run_local.maps, "get", lambda name: name)

    def crash(*args, **kwargs):
        raise ConnectionError("SC2 went away")

    monkeypatch.setattr(run_local, "run_game", crash)
    with pytest.raises(ConnectionError):
        run_local.main(["--bot", "v5", "--arm", "x", "--switch", "UPGRADES=off"])
    (summary,) = (tmp_path / "replays").glob("*.summary.json")
    record = json.loads(summary.read_text(encoding="utf-8"))
    assert record["result"] == "Crash" and record["arm"] == "x"
    assert record["switches"] == {"UPGRADES": False} and "went away" in record["error"]
