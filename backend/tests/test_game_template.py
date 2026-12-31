from __future__ import annotations

from pathlib import Path

import pytest

from backend.base.game import GameRegistry
from backend.base.rooms import RoomError
from backend.games._template import TEMPLATE_GAME_ID, TemplateGameDefinition
from tests.helpers import FakeConnection, make_manager


async def test_template_game_runs_through_room_base(tmp_path: Path) -> None:
    manager, clock = make_manager(
        tmp_path,
        games=GameRegistry([TemplateGameDefinition()]),
        codes=["ABCD"],
        tokens=["host-token", "anna-token"],
    )
    room = manager.create_room()

    with pytest.raises(RoomError) as bad_settings:
        manager.configure_room(room, TEMPLATE_GAME_ID, {"seconds": 1})
    assert bad_settings.value.code == "invalid_seconds"

    manager.configure_room(room, TEMPLATE_GAME_ID, {"seconds": 10})
    assert room.phase == "lobby"

    _, anna = await manager.join("ABCD", "Аня")
    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    assert host.last_state()["view"]["lobby"] == {"title": "Шаблон", "seconds": 10}

    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    assert room.phase == "playing"

    player = FakeConnection()
    player_conn = await manager.connect_player("ABCD", anna.token, player.send, player.close)
    await manager.handle_player_message(player_conn, {"type": "game.tap"}, clock.value)
    assert host.last_state()["view"]["game"]["leaderboard"] == [
        {"player_id": "p1", "name": "Аня", "score": 1}
    ]
    assert player.last_state()["view"]["game"]["your_score"] == 1

    await manager.tick(clock.value + 10)
    assert room.phase == "finished"
    assert player.last_state()["view"]["game"]["phase"] == "finished"

    await manager.handle_host_message(host_conn, {"type": "room.play_again"}, clock.value)
    assert room.phase == "lobby"
    assert host.last_state()["view"]["lobby"] == {"title": "Шаблон", "seconds": 10}
