"""Resource and upgrade record of one game, sampled from the bot's own observations.

run_local.py attaches a GameLog to the bot and writes <replay stem>.summary.json beside the replay.
Only our side: the opponent's resources need a replay extraction (scripts/replay_view/extract.py).
"""
from __future__ import annotations

import json
from pathlib import Path

SAMPLE_SECONDS = 30


def sample(bot) -> dict:
    """One row: what the bot holds, earns, has spent and has lost at this moment."""
    score = bot.state.score
    units: dict[str, int] = {}
    for unit in bot.units:
        if unit.type_id.name != "PROBE":
            units[unit.type_id.name] = units.get(unit.type_id.name, 0) + 1
    return {
        "t": round(bot.time, 1),
        "minerals": bot.minerals,
        "gas": bot.vespene,
        "mineral_rate": round(score.collection_rate_minerals),
        "gas_rate": round(score.collection_rate_vespene),
        "minerals_collected": round(score.collected_minerals),
        "gas_collected": round(score.collected_vespene),
        "minerals_spent": round(score.spent_minerals),
        "gas_spent": round(score.spent_vespene),
        "army_lost": round(score.lost_minerals_army + score.lost_vespene_army),
        "army_killed": round(score.killed_minerals_army + score.killed_vespene_army),
        "workers": round(bot.supply_workers),
        "army_supply": round(bot.supply_army),
        "supply": round(bot.supply_used),
        "supply_cap": round(bot.supply_cap),
        "bases": bot.townhalls.amount,
        "energy": round(sum(n.energy for n in bot.townhalls)),
        "gateways": sum(s.type_id.name in ("GATEWAY", "WARPGATE") for s in bot.structures),
        "units": units,
    }


class GameLog:
    def __init__(self) -> None:
        self.samples: list[dict] = []
        self.upgrades: list[dict] = []
        self.last: dict | None = None
        self.events: list[dict] = []

    def step(self, bot) -> None:
        known = {u["name"] for u in self.upgrades}
        for name in sorted(u.name for u in bot.state.upgrades):
            if name not in known:
                self.upgrades.append({"name": name, "t": round(bot.time, 1)})
        self.events = list(getattr(bot, "events", []))
        self.last = sample(bot)
        if not self.samples or bot.time - self.samples[-1]["t"] >= SAMPLE_SECONDS:
            self.samples.append(self.last)

    def record(self, **game) -> dict:
        return {**game, "upgrades": self.upgrades, "events": self.events, "end": self.last,
                "samples": self.samples}


def attach(bot, log: GameLog):
    """Record after every step of `bot`, leaving its own on_step unchanged."""
    play = bot.on_step

    async def on_step(iteration: int):
        await play(iteration)
        log.step(bot)

    bot.on_step = on_step
    return bot


def one_line(record: dict) -> str:
    end = record["end"]
    if end is None:
        return "summary: no step was recorded"
    ups = ", ".join(f"{u['name']} {u['t']:.0f}s" for u in record["upgrades"]) or "none"
    return (f"summary: {end['t']:.0f}s bases {end['bases']} workers {end['workers']} | unspent "
            f"{end['minerals']}/{end['gas']} of {end['minerals_collected']}/{end['gas_collected']} "
            f"collected (minerals/gas) | army lost {end['army_lost']} killed {end['army_killed']} "
            f"| upgrades: {ups}")


def write(path: Path, record: dict) -> None:
    path.write_text(json.dumps(record, separators=(",", ":")) + "\n", encoding="utf-8")
