"""Ladder entry glue (AI Arena layout): parse the ladder arguments and join the hosted game.

Mirrors the stock python-sc2 ladder helper. Not exercised locally: it needs a ladder server.
"""
from __future__ import annotations

import argparse
import asyncio

import aiohttp
import sc2.main
from sc2.client import Client
from sc2.portconfig import Portconfig
from sc2.protocol import ConnectionAlreadyClosedError


async def join_ladder_game(
    host, port, players, realtime, portconfig, save_replay_as=None, game_time_limit=None
):
    """Join a game already hosted by the ladder server and play it with players[0]."""
    ws_url = f"ws://{host}:{port}/sc2api"
    session = aiohttp.ClientSession()
    try:
        ws = await session.ws_connect(ws_url, timeout=120)
        client = Client(ws)
        result = await sc2.main._play_game(
            players[0], client, realtime, portconfig, game_time_limit
        )
        if save_replay_as is not None:
            await client.save_replay(save_replay_as)
        return result
    except ConnectionAlreadyClosedError:
        print("Connection was closed before the game ended")
        return None
    finally:
        await session.close()


def run_ladder_game(bot):
    parser = argparse.ArgumentParser()
    parser.add_argument("--GamePort", type=int, nargs="?", help="Game port")
    parser.add_argument("--StartPort", type=int, nargs="?", help="Start port")
    parser.add_argument("--LadderServer", type=str, nargs="?", help="Ladder server")
    parser.add_argument("--ComputerOpponent", type=str, nargs="?", help="Computer opponent")
    parser.add_argument("--ComputerRace", type=str, nargs="?", help="Computer race")
    parser.add_argument("--ComputerDifficulty", type=str, nargs="?", help="Computer difficulty")
    parser.add_argument("--OpponentId", type=str, nargs="?", help="Opponent ID")
    args, _unknown = parser.parse_known_args()

    host = args.LadderServer or "127.0.0.1"
    start = args.StartPort
    portconfig = Portconfig()
    portconfig.shared = start + 1
    portconfig.server = [start + 2, start + 3]
    portconfig.players = [[start + 4, start + 5]]

    result = asyncio.run(join_ladder_game(host, args.GamePort, [bot], True, portconfig))
    return result, args.OpponentId
