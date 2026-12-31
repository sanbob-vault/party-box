from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pytest

from backend.base.game import GameError, GameRegistry, Participant
from backend.base.rooms import RoomError
from tests.helpers import FakeConnection, make_manager


class FakeSession:
    def __init__(self, limit: int, players: Sequence[Participant], now: float) -> None:
        self.limit = limit
        self.players = tuple(players)
        self.deadline: float | None = now + limit
        self.actions: list[dict[str, object]] = []
        self._finished = False

    @property
    def finished(self) -> bool:
        return self._finished

    @property
    def next_deadline(self) -> float | None:
        return self.deadline

    def sync(self, now: float) -> bool:
        if not self._finished and self.deadline is not None and now >= self.deadline:
            self._finished = True
            self.deadline = None
            return True
        return False

    def host_command(self, action: str, payload: Mapping[str, Any], now: float) -> None:
        if action != "finish":
            raise GameError("unknown_command", "Неизвестная команда", 400)
        self._finished = True
        self.deadline = None

    def player_command(
        self,
        player_id: str,
        action: str,
        payload: Mapping[str, Any],
        now: float,
    ) -> None:
        if action != "poke":
            raise GameError("unknown_command", "Неизвестная команда", 400)
        if not any(player.id == player_id for player in self.players):
            raise GameError("unknown_player", "Игрок не участвует в партии")
        self.actions.append({"player_id": player_id, "value": payload.get("value")})

    def host_view(self, now: float) -> dict[str, Any]:
        return {
            "title": "Фейковая игра",
            "phase": "finished" if self._finished else "active",
            "actions": list(self.actions),
        }

    def player_view(self, player_id: str, now: float) -> dict[str, Any]:
        return {**self.host_view(now), "you": player_id}


class FakeGame:
    id = "fake"
    title = "Фейк"
    description = "Фейковая игра для проверки базы"
    min_players = 2

    def validate_settings(self, raw: Mapping[str, Any]) -> int:
        limit = raw.get("limit", 3)
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise GameError("invalid_limit", "Некорректный лимит", 422)
        return limit

    def lobby_view(self, settings: int) -> dict[str, Any]:
        return {"title": "Фейковая игра", "limit": settings}

    def create_session(
        self,
        settings: int,
        players: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> FakeSession:
        return FakeSession(settings, players, now)


async def test_base_runs_any_game_through_contract(tmp_path: Path) -> None:
    manager, clock = make_manager(
        tmp_path,
        games=GameRegistry([FakeGame()]),
        codes=["ABCD"],
        tokens=["host-token", "anna-token", "boris-token"],
    )

    with pytest.raises(RoomError) as unknown_game:
        manager.create_room("nope", {})
    assert unknown_game.value.code == "game_not_found"

    room = manager.create_room("fake", {"limit": 5})
    assert room.game_id == "fake"
    assert room.settings == 5
    assert room.phase == "lobby"

    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    assert host.last_state()["view"] == {
        "room": {
            "code": "ABCD",
            "game_id": "fake",
            "phase": "lobby",
            "min_players": 2,
            "players": [],
        },
        "lobby": {"title": "Фейковая игра", "limit": 5},
        "game": None,
    }

    _, anna = await manager.join("ABCD", "Аня")
    _, boris = await manager.join("ABCD", "Борис")
    anna_fake = FakeConnection()
    anna_conn = await manager.connect_player("ABCD", anna.token, anna_fake.send, anna_fake.close)

    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    assert room.phase == "playing"
    assert host.last_state()["view"]["room"]["phase"] == "playing"
    assert host.last_state()["view"]["game"]["phase"] == "active"

    # База берёт игрока из подключения, а не из тела команды.
    await manager.handle_player_message(
        anna_conn,
        {"type": "game.poke", "value": 7, "player_id": boris.id},
        clock.value,
    )
    assert host.last_state()["view"]["game"]["actions"] == [{"player_id": "p1", "value": 7}]
    assert anna_fake.last_state()["view"]["game"]["you"] == "p1"

    await manager.handle_host_message(host_conn, {"type": "game.finish"}, clock.value)
    assert room.phase == "finished"
    assert host.last_state()["view"]["game"]["phase"] == "finished"

    await manager.handle_host_message(host_conn, {"type": "room.play_again"}, clock.value)
    assert room.phase == "lobby"
    assert host.last_state()["view"]["game"] is None
    assert host.last_state()["view"]["lobby"] == {"title": "Фейковая игра", "limit": 5}

    # Таймер базы работает с дедлайном, который сообщает игра.
    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    await manager.tick(clock.value + 5)
    assert room.phase == "finished"
    assert host.last_state()["view"]["game"]["phase"] == "finished"


class SecondFakeGame(FakeGame):
    id = "second"
    title = "Вторая"
    description = "Вторая фейковая игра"

    def lobby_view(self, settings: int) -> dict[str, Any]:
        return {"title": "Вторая игра", "limit": settings}


async def test_room_can_switch_games_without_losing_players(tmp_path: Path) -> None:
    manager, clock = make_manager(
        tmp_path,
        games=GameRegistry([FakeGame(), SecondFakeGame()]),
        codes=["ABCD"],
        tokens=["host-token", "anna-token", "boris-token"],
    )

    room = manager.create_room()
    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    await manager.join("ABCD", "Аня")
    await manager.join("ABCD", "Борис")
    assert host.last_state()["view"]["lobby"] is None

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "fake", "settings": {"limit": 4}},
        clock.value,
    )
    assert host.last_state()["view"]["lobby"] == {"title": "Фейковая игра", "limit": 4}

    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    await manager.handle_host_message(host_conn, {"type": "game.finish"}, clock.value)
    assert room.phase == "finished"

    # После финала «сыграть ещё» оставляет ту же игру.
    await manager.handle_host_message(host_conn, {"type": "room.play_again"}, clock.value)
    assert room.phase == "lobby"
    assert room.game_id == "fake"

    # «Другая игра» очищает выбор, сохраняя игроков и код.
    await manager.handle_host_message(host_conn, {"type": "room.clear_game"}, clock.value)
    assert room.phase == "lobby"
    assert room.game_id is None
    assert [player.name for player in room.players] == ["Аня", "Борис"]

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "second", "settings": {"limit": 2}},
        clock.value,
    )
    assert host.last_state()["view"]["lobby"] == {"title": "Вторая игра", "limit": 2}
    assert host.last_state()["view"]["room"]["game_id"] == "second"


async def test_configure_and_clear_are_blocked_while_playing(tmp_path: Path) -> None:
    manager, clock = make_manager(
        tmp_path,
        games=GameRegistry([FakeGame(), SecondFakeGame()]),
        codes=["ABCD"],
        tokens=["host-token", "anna-token", "boris-token"],
    )
    room = manager.create_room("fake", {"limit": 3})
    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    await manager.join("ABCD", "Аня")
    await manager.join("ABCD", "Борис")
    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    assert room.phase == "playing"

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "second", "settings": {}},
        clock.value,
    )
    assert host.errors()[-1] == "Игра уже идёт"
    await manager.handle_host_message(host_conn, {"type": "room.clear_game"}, clock.value)
    assert host.errors()[-1] == "Игра уже идёт"
    assert room.game_id == "fake"
    assert room.phase == "playing"


async def test_clear_game_works_directly_from_finished(tmp_path: Path) -> None:
    manager, clock = make_manager(
        tmp_path,
        games=GameRegistry([FakeGame(), SecondFakeGame()]),
        codes=["ABCD"],
        tokens=["host-token", "anna-token", "boris-token"],
    )
    room = manager.create_room("fake", {"limit": 3})
    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)
    await manager.join("ABCD", "Аня")
    await manager.join("ABCD", "Борис")
    await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)
    await manager.handle_host_message(host_conn, {"type": "game.finish"}, clock.value)
    assert room.phase == "finished"

    await manager.handle_host_message(host_conn, {"type": "room.clear_game"}, clock.value)

    assert room.phase == "lobby"
    assert room.game_id is None
    assert host.last_state()["view"]["lobby"] is None
    assert [player.name for player in room.players] == ["Аня", "Борис"]

    await manager.handle_host_message(
        host_conn,
        {"type": "room.configure", "game_id": "second", "settings": {"limit": 7}},
        clock.value,
    )
    assert host.last_state()["view"]["lobby"] == {"title": "Вторая игра", "limit": 7}
