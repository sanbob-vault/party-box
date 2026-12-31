from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.base.rooms import RoomError, normalize_name
from tests.helpers import FakeConnection, make_manager, write_pack


async def test_create_room_defaults_and_settings(tmp_path: Path) -> None:
    write_pack(tmp_path, count=3)
    manager, _ = make_manager(tmp_path, codes=["abcd"])

    room = manager.create_room("quiz", {"pack_id": "test"})

    assert room.code == "ABCD"
    assert room.settings.rounds == 3
    assert room.settings.question_seconds == 20
    assert room.phase == "lobby"
    assert room.host_token
    assert manager.get_room("abcd") is room

    manager_with_codes, _ = make_manager(tmp_path, codes=["efgh"])
    room2 = manager_with_codes.create_room(
        "quiz", {"pack_id": "test", "rounds": 2, "question_seconds": 15}
    )
    assert (room2.settings.rounds, room2.settings.question_seconds) == (2, 15)


async def test_create_room_errors(tmp_path: Path) -> None:
    write_pack(tmp_path, count=2)
    manager, _ = make_manager(tmp_path)

    with pytest.raises(RoomError) as missing:
        manager.create_room("quiz", {"pack_id": "nope"})
    assert missing.value.code == "pack_not_found"
    assert missing.value.status == 404

    for rounds in (0, 3, True):
        with pytest.raises(RoomError) as bad_rounds:
            manager.create_room("quiz", {"pack_id": "test", "rounds": rounds})
        assert bad_rounds.value.code == "invalid_rounds"
        assert bad_rounds.value.status == 422

    for seconds in (9, 61, True):
        with pytest.raises(RoomError) as bad_seconds:
            manager.create_room("quiz", {"pack_id": "test", "question_seconds": seconds})
        assert bad_seconds.value.code == "invalid_seconds"
        assert bad_seconds.value.status == 422


async def test_create_room_skips_code_collisions(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, _ = make_manager(tmp_path, codes=["AAAA", "AAAA", "BBBB"])

    first = manager.create_room("quiz", {"pack_id": "test"})
    second = manager.create_room("quiz", {"pack_id": "test"})

    assert first.code == "AAAA"
    assert second.code == "BBBB"


async def test_lobby_join_broadcast_and_safe_views(tmp_path: Path) -> None:
    write_pack(tmp_path, count=4, title="Название набора")
    manager, clock = make_manager(
        tmp_path,
        codes=["WXYZ"],
        tokens=["host-secret", "player-1-secret", "player-2-secret"],
    )
    room = manager.create_room("quiz", {"pack_id": "test", "rounds": 3, "question_seconds": 25})

    host = FakeConnection()
    host_conn = await manager.connect_host(room.code, room.host_token, host.send, host.close)
    assert host_conn.role == "host"
    initial = host.last_state()
    assert initial["revision"] == 0
    assert initial["view"] == {
        "room": {
            "phase": "lobby",
            "code": "WXYZ",
            "game_id": "quiz",
            "min_players": 2,
            "players": [],
        },
        "lobby": {
            "title": "Название набора",
            "question_count": 4,
            "settings": {"rounds": 3, "question_seconds": 25},
        },
        "game": None,
    }
    assert "host-secret" not in json.dumps(initial)

    _, anna = await manager.join("wxyz", "  Аня  ")
    assert anna.name == "Аня"
    assert anna.token == "player-1-secret"
    assert host.last_state()["revision"] == 1
    assert host.last_state()["view"]["room"]["players"] == [{"id": "p1", "name": "Аня"}]

    anna_conn_fake = FakeConnection()
    anna_conn = await manager.connect_player(
        "WXYZ", anna.token, anna_conn_fake.send, anna_conn_fake.close
    )
    anna_state = anna_conn_fake.last_state()
    assert anna_state["revision"] == 1
    assert anna_state["view"]["room"]["you"] == {"id": "p1", "name": "Аня"}
    assert anna_state["view"]["room"]["players"] == [{"id": "p1", "name": "Аня"}]
    assert anna_state["view"]["room"]["min_players"] == 2
    serialized = json.dumps(anna_conn_fake.messages, ensure_ascii=False)
    assert "player-1-secret" not in serialized
    assert "host-secret" not in serialized

    _, boris = await manager.join("WXYZ", "Борис")
    assert boris.id == "p2"
    assert host.last_state()["revision"] == 2
    assert anna_conn_fake.last_state()["revision"] == 2
    assert anna_conn_fake.last_state()["view"]["room"]["players"] == [
        {"id": "p1", "name": "Аня"},
        {"id": "p2", "name": "Борис"},
    ]
    assert [m["type"] for m in host.messages] == ["state", "state", "state"]

    boris_fake = FakeConnection()
    await manager.connect_player("WXYZ", boris.token, boris_fake.send, boris_fake.close)
    assert boris_fake.last_state()["revision"] == 2
    assert boris_fake.last_state()["view"]["room"]["you"]["name"] == "Борис"

    manager.disconnect(anna_conn)
    manager.disconnect(anna_conn)
    assert anna_conn not in room.connections
    assert clock.value == 100.0


@pytest.mark.parametrize("raw", ["", "   ", "x" * 25, "Аня\x00Петрова", "Аня\u200b"])
def test_normalize_name_rejects_bad_values(raw: str) -> None:
    with pytest.raises(RoomError) as error:
        normalize_name(raw)
    assert error.value.code == "invalid_name"
    assert error.value.status == 422


def test_normalize_name_collapses_whitespace() -> None:
    assert normalize_name("  Аня \n  Петрова  ") == "Аня Петрова"
    assert normalize_name("x" * 24) == "x" * 24


async def test_join_errors_and_duplicate_names(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, _ = make_manager(tmp_path, codes=["ABCD"])
    manager.create_room("quiz", {"pack_id": "test"})

    with pytest.raises(RoomError) as missing:
        await manager.join("NOPE", "Аня")
    assert missing.value.code == "room_not_found"

    await manager.join("ABCD", "Аня")
    with pytest.raises(RoomError) as duplicate:
        await manager.join("ABCD", "  аня ")
    assert duplicate.value.code == "name_taken"
    assert duplicate.value.status == 409

    with pytest.raises(RoomError) as invalid:
        await manager.join("ABCD", "   ")
    assert invalid.value.code == "invalid_name"


async def test_authentication_rejects_wrong_and_foreign_tokens(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, _ = make_manager(tmp_path, codes=["ABCD"], tokens=["host-token", "player-token"])
    room = manager.create_room("quiz", {"pack_id": "test"})
    _, player = await manager.join("ABCD", "Аня")

    for code, token in (("ABCD", "wrong"), ("NOPE", "host-token"), ("ABCD", "")):
        with pytest.raises(RoomError) as host_error:
            manager.auth_host(code, token)
        assert host_error.value.code == "auth_failed"
        assert host_error.value.status == 401

    with pytest.raises(RoomError) as host_as_player:
        manager.auth_player("ABCD", room.host_token)
    assert host_as_player.value.code == "auth_failed"

    with pytest.raises(RoomError) as player_as_host:
        manager.auth_host("ABCD", player.token)
    assert player_as_host.value.code == "auth_failed"

    with pytest.raises(RoomError) as wrong_player:
        manager.auth_player("ABCD", "wrong")
    assert wrong_player.value.code == "auth_failed"

    fake = FakeConnection()
    with pytest.raises(RoomError) as connect_error:
        await manager.connect_host("ABCD", "wrong", fake.send, fake.close)
    assert connect_error.value.code == "auth_failed"
    assert fake.messages == []
    assert room.connections == []


async def test_reconnect_with_same_token_restores_state(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, clock = make_manager(tmp_path, codes=["ABCD"])
    room = manager.create_room("quiz", {"pack_id": "test"})
    _, anna = await manager.join("ABCD", "Аня")

    host_fake = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host_fake.send, host_fake.close)
    clock.advance(30)
    host_again = FakeConnection()
    host_conn_2 = await manager.connect_host(
        "ABCD", room.host_token, host_again.send, host_again.close
    )
    assert host_conn is not host_conn_2
    assert host_again.last_state()["revision"] == 1
    manager.disconnect(host_conn)
    assert host_conn_2 in room.connections

    player_fake = FakeConnection()
    player_conn = await manager.connect_player(
        "ABCD", anna.token, player_fake.send, player_fake.close
    )
    manager.disconnect(player_conn)
    clock.advance(5)
    player_again = FakeConnection()
    await manager.connect_player("ABCD", anna.token, player_again.send, player_again.close)
    assert player_again.last_state()["revision"] == 1
    assert player_again.last_state()["view"]["room"]["you"]["name"] == "Аня"

    await manager.join("ABCD", "Борис")
    assert host_again.last_state()["revision"] == 2
    assert player_again.last_state()["revision"] == 2
    assert [state["revision"] for state in host_fake.states()] == [1]
    assert [state["revision"] for state in player_fake.states()] == [1]


async def test_broken_connection_is_removed_without_breaking_others(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, _ = make_manager(tmp_path, codes=["ABCD"])
    room = manager.create_room("quiz", {"pack_id": "test"})

    good_host = FakeConnection()
    await manager.connect_host("ABCD", room.host_token, good_host.send, good_host.close)
    flaky = FakeConnection()
    flaky_conn = await manager.connect_host("ABCD", room.host_token, flaky.send, flaky.close)
    flaky.fail = True

    await manager.join("ABCD", "Аня")

    assert flaky_conn not in room.connections
    assert flaky_conn.closed is True
    assert good_host.last_state()["revision"] == 1
    assert good_host.last_state()["view"]["room"]["players"][0]["name"] == "Аня"

    initial_fail = FakeConnection(fail=True)
    with pytest.raises(RoomError) as error:
        await manager.connect_host("ABCD", room.host_token, initial_fail.send, initial_fail.close)
    assert error.value.code == "connection_failed"
    assert initial_fail not in room.connections


async def test_close_room_notifies_everyone_and_removes_room(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, clock = make_manager(tmp_path, codes=["ABCD"])
    room = manager.create_room("quiz", {"pack_id": "test"})
    _, anna = await manager.join("ABCD", "Аня")

    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    player = FakeConnection()
    player_conn = await manager.connect_player("ABCD", anna.token, player.send, player.close)

    await manager.handle_host_message(host_conn, {"type": "room.close"}, clock.value)

    assert host.messages[-1] == {"type": "closed"}
    assert host.closed is True
    assert player.messages[-1] == {"type": "closed"}
    assert player.closed is True
    assert host_conn.closed is True
    assert player_conn.closed is True
    assert "ABCD" not in manager.active_room_codes()
    with pytest.raises(RoomError):
        manager.get_room("ABCD")
    with pytest.raises(RoomError):
        await manager.join("ABCD", "Борис")

    # Повторные вызовы после закрытия безопасны.
    manager.disconnect(host_conn)
    await manager.handle_host_message(host_conn, {"type": "room.close"}, clock.value)
    await manager.handle_player_message(player_conn, {"type": "answer"}, clock.value)
    assert player.messages[-1] == {"type": "closed"}


async def test_unknown_commands_return_error_only_to_sender(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, clock = make_manager(tmp_path, codes=["ABCD"])
    room = manager.create_room("quiz", {"pack_id": "test"})
    _, anna = await manager.join("ABCD", "Аня")

    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    player = FakeConnection()
    player_conn = await manager.connect_player("ABCD", anna.token, player.send, player.close)
    revision_before = room.revision

    await manager.handle_host_message(host_conn, {"type": "dance"}, clock.value)
    await manager.handle_player_message(player_conn, {"type": "dance"}, clock.value)

    assert host.errors() == ["Неизвестная команда"]
    assert player.errors() == ["Неизвестная команда"]
    assert room.revision == revision_before
    assert manager.get_room("ABCD") is room


async def test_tick_without_game_does_nothing(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, clock = make_manager(tmp_path, codes=["ABCD"])
    manager.create_room("quiz", {"pack_id": "test"})
    host = FakeConnection()
    await manager.connect_host("ABCD", manager.get_room("ABCD").host_token, host.send, host.close)

    await manager.tick(clock.value + 1000)

    assert len(host.messages) == 1


async def test_universal_room_configure_clear_and_errors(tmp_path: Path) -> None:
    write_pack(tmp_path, title="Набор")
    manager, clock = make_manager(
        tmp_path,
        codes=["ABCD"],
        tokens=["host-token", "player-token"],
    )
    room = manager.create_room()
    assert room.phase == "lobby"
    assert room.game_id is None
    assert room.min_players is None

    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    assert host.last_state()["view"] == {
        "room": {
            "code": "ABCD",
            "game_id": None,
            "phase": "lobby",
            "min_players": None,
            "players": [],
        },
        "lobby": None,
        "game": None,
    }

    _, anna = await manager.join("ABCD", "Аня")
    assert anna.name == "Аня"

    # Без выбранной игры старт невозможен.
    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    assert host.errors() == ["Сначала выберите игру"]
    assert room.phase == "lobby"

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "quiz", "settings": {"pack_id": "test"}},
        clock.value,
    )
    assert room.game_id == "quiz"
    assert host.last_state()["view"]["lobby"]["title"] == "Набор"
    assert host.last_state()["view"]["room"]["min_players"] == 2

    # Ошибка настроек не сбрасывает уже выбранную игру.
    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "quiz", "settings": {"pack_id": "nope"}},
        clock.value,
    )
    assert host.errors()[-1] == "Набор не найден или содержит ошибки"
    assert room.game_id == "quiz"

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "nope", "settings": {}},
        clock.value,
    )
    assert host.errors()[-1] == "Игра не найдена"

    await manager.handle_host_message(host_conn, {"type": "room.clear_game"}, clock.value)
    assert room.game_id is None
    assert host.last_state()["view"]["lobby"] is None
    assert [player["name"] for player in host.last_state()["view"]["room"]["players"]] == ["Аня"]

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": 42, "settings": {}},
        clock.value,
    )
    assert host.errors()[-1] == "Некорректные данные запроса"
