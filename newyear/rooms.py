"""Комнаты, лобби, подключения и игровые сессии."""

from __future__ import annotations

import secrets
import time
import unicodedata
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from newyear.packs import QuizPack, load_catalog
from newyear.quiz import MIN_PLAYERS, GameError, default_rounds, validate_settings

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4
MAX_NAME_LENGTH = 24

SendFn = Callable[[dict[str, Any]], Awaitable[None]]
CloseFn = Callable[[], Awaitable[None]]
Role = Literal["host", "player"]


class RoomError(Exception):
    """Ошибка действия с комнатой, пригодная для REST и WebSocket."""

    def __init__(self, code: str, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


@dataclass(frozen=True)
class Player:
    id: str
    name: str
    token: str


@dataclass(eq=False)
class Connection:
    id: int
    role: Role
    room_code: str
    player_id: str | None
    send: SendFn
    close: CloseFn
    closed: bool = False


def _random_code() -> str:
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))


def _random_token() -> str:
    return secrets.token_urlsafe(24)


def normalize_code(raw: str) -> str:
    return raw.strip().upper()


def normalize_name(raw: str) -> str:
    if not isinstance(raw, str):
        raise RoomError("invalid_name", "Имя должно быть строкой", 422)
    name = " ".join(raw.split())
    if not 1 <= len(name) <= MAX_NAME_LENGTH:
        raise RoomError("invalid_name", f"Имя — от 1 до {MAX_NAME_LENGTH} символов", 422)
    if any(unicodedata.category(char).startswith("C") for char in name):
        raise RoomError("invalid_name", "Имя содержит недопустимые символы", 422)
    return name


class Room:
    """Состояние одной комнаты. В MVP игра одна — квиз."""

    def __init__(
        self,
        *,
        code: str,
        host_token: str,
        pack: QuizPack,
        rounds: int,
        question_seconds: int,
    ) -> None:
        self.code = code
        self.host_token = host_token
        self.pack = pack
        self.rounds = rounds
        self.question_seconds = question_seconds
        self.players: list[Player] = []
        self.connections: list[Connection] = []
        self.revision = 0
        self._next_player_number = 1

    @property
    def phase(self) -> str:
        return "lobby"

    def new_player(self, name: str, token: str) -> Player:
        player = Player(
            id=f"p{self._next_player_number}",
            name=name,
            token=token,
        )
        self._next_player_number += 1
        return player

    def _players_payload(self) -> list[dict[str, str]]:
        return [{"id": player.id, "name": player.name} for player in self.players]

    def host_view(self, now: float) -> dict[str, Any]:
        return {
            "phase": "lobby",
            "code": self.code,
            "title": self.pack.title,
            "question_count": self.pack.question_count,
            "settings": {
                "rounds": self.rounds,
                "question_seconds": self.question_seconds,
            },
            "min_players": MIN_PLAYERS,
            "players": self._players_payload(),
        }

    def player_view(self, player_id: str, now: float) -> dict[str, Any]:
        player = next((item for item in self.players if item.id == player_id), None)
        if player is None:
            raise RoomError("unknown_player", "Игрок не найден в комнате", 404)
        return {
            "phase": "lobby",
            "code": self.code,
            "title": self.pack.title,
            "settings": {
                "rounds": self.rounds,
                "question_seconds": self.question_seconds,
            },
            "min_players": MIN_PLAYERS,
            "players": self._players_payload(),
            "you": {"id": player.id, "name": player.name},
        }


class RoomManager:
    """Все комнаты процесса. Состояние живёт только в памяти."""

    def __init__(
        self,
        packs_dir: Path | str,
        *,
        clock: Callable[[], float] = time.monotonic,
        code_factory: Callable[[], str] | None = None,
        token_factory: Callable[[], str] | None = None,
    ) -> None:
        self.packs_dir = Path(packs_dir)
        self._clock = clock
        self._code_factory = code_factory or _random_code
        self._token_factory = token_factory or _random_token
        self._rooms: dict[str, Room] = {}
        self._connection_seq = 0

    def now(self) -> float:
        return self._clock()

    def get_room(self, code: str) -> Room:
        room = self._rooms.get(normalize_code(code))
        if room is None:
            raise RoomError("room_not_found", "Комната не найдена", 404)
        return room

    def create_room(
        self,
        pack_id: str,
        rounds: int | None = None,
        question_seconds: int = 20,
    ) -> Room:
        catalog = load_catalog(self.packs_dir)
        pack = next((item for item in catalog.packs if item.id == pack_id), None)
        if pack is None:
            raise RoomError(
                "pack_not_found",
                "Набор не найден или содержит ошибки",
                404,
            )

        chosen_rounds = default_rounds(pack) if rounds is None else rounds
        try:
            validate_settings(pack, chosen_rounds, question_seconds)
        except GameError as error:
            raise RoomError(error.code, error.message, 422) from error

        code = self._new_code()
        room = Room(
            code=code,
            host_token=self._token_factory(),
            pack=pack,
            rounds=chosen_rounds,
            question_seconds=question_seconds,
        )
        self._rooms[code] = room
        return room

    def _new_code(self) -> str:
        for _ in range(100):
            code = normalize_code(self._code_factory())
            if code and code not in self._rooms:
                return code
        raise RoomError("no_free_code", "Не удалось создать комнату, попробуйте ещё раз", 503)

    async def join(self, code: str, raw_name: str) -> tuple[Room, Player]:
        room = self.get_room(code)
        name = normalize_name(raw_name)
        if room.phase != "lobby":
            raise RoomError(
                "game_in_progress",
                "Игра уже идёт. Новых игроков можно добавить только в лобби",
                409,
            )
        if any(player.name.casefold() == name.casefold() for player in room.players):
            raise RoomError("name_taken", "Это имя уже занято", 409)

        player = room.new_player(name, self._token_factory())
        room.players.append(player)
        await self._broadcast(room, self.now())
        return room, player

    def auth_host(self, code: str, token: str) -> Room:
        room = self._rooms.get(normalize_code(code))
        if room is None or not token or not secrets.compare_digest(room.host_token, token):
            raise RoomError(
                "auth_failed",
                "Комната не найдена или сессия устарела",
                401,
            )
        return room

    def auth_player(self, code: str, token: str) -> tuple[Room, Player]:
        room = self._rooms.get(normalize_code(code))
        if room is not None and token:
            for player in room.players:
                if secrets.compare_digest(player.token, token):
                    return room, player
        raise RoomError(
            "auth_failed",
            "Комната не найдена или сессия устарела",
            401,
        )

    def _new_connection(
        self,
        *,
        role: Role,
        room: Room,
        player_id: str | None,
        send: SendFn,
        close: CloseFn,
    ) -> Connection:
        self._connection_seq += 1
        return Connection(
            id=self._connection_seq,
            role=role,
            room_code=room.code,
            player_id=player_id,
            send=send,
            close=close,
        )

    async def connect_host(
        self,
        code: str,
        token: str,
        send: SendFn,
        close: CloseFn,
    ) -> Connection:
        room = self.auth_host(code, token)
        connection = self._new_connection(
            role="host", room=room, player_id=None, send=send, close=close
        )
        room.connections.append(connection)
        if not await self._send_state(connection, room, self.now()):
            raise RoomError("connection_failed", "Не удалось установить соединение", 500)
        return connection

    async def connect_player(
        self,
        code: str,
        token: str,
        send: SendFn,
        close: CloseFn,
    ) -> Connection:
        room, player = self.auth_player(code, token)
        connection = self._new_connection(
            role="player", room=room, player_id=player.id, send=send, close=close
        )
        room.connections.append(connection)
        if not await self._send_state(connection, room, self.now()):
            raise RoomError("connection_failed", "Не удалось установить соединение", 500)
        return connection

    def disconnect(self, connection: Connection) -> None:
        room = self._rooms.get(connection.room_code)
        if room is None:
            return
        self._remove_connection(room, connection)

    def _remove_connection(self, room: Room, connection: Connection) -> None:
        if connection in room.connections:
            room.connections.remove(connection)

    def _state_message(self, room: Room, connection: Connection, now: float) -> dict[str, Any]:
        if connection.role == "host":
            view = room.host_view(now)
        else:
            assert connection.player_id is not None
            view = room.player_view(connection.player_id, now)
        return {"type": "state", "revision": room.revision, "view": view}

    async def _send_state(self, connection: Connection, room: Room, now: float) -> bool:
        if connection.closed:
            return False
        try:
            await connection.send(self._state_message(room, connection, now))
        except Exception:
            connection.closed = True
            self._remove_connection(room, connection)
            return False
        return True

    async def _send_raw(self, connection: Connection, payload: dict[str, Any]) -> bool:
        if connection.closed:
            return False
        try:
            await connection.send(payload)
        except Exception:
            connection.closed = True
            room = self._rooms.get(connection.room_code)
            if room is not None:
                self._remove_connection(room, connection)
            return False
        return True

    async def _send_error(self, connection: Connection, message: str) -> None:
        await self._send_raw(connection, {"type": "error", "message": message})

    async def _broadcast(self, room: Room, now: float) -> None:
        room.revision += 1
        host_view = room.host_view(now)
        player_views: dict[str, dict[str, Any]] = {}
        for player in room.players:
            player_views[player.id] = room.player_view(player.id, now)

        for connection in list(room.connections):
            if connection.closed:
                self._remove_connection(room, connection)
                continue
            view = (
                host_view if connection.role == "host" else player_views[connection.player_id or ""]
            )
            payload = {"type": "state", "revision": room.revision, "view": view}
            try:
                await connection.send(payload)
            except Exception:
                connection.closed = True
                self._remove_connection(room, connection)

    async def handle_host_message(
        self, connection: Connection, payload: dict[str, Any], now: float
    ) -> None:
        room = self._rooms.get(connection.room_code)
        if room is None or connection.closed:
            return
        message_type = payload.get("type")
        if message_type == "close":
            await self._close_room(room)
            return
        await self._send_error(connection, "Неизвестная команда")

    async def handle_player_message(
        self, connection: Connection, payload: dict[str, Any], now: float
    ) -> None:
        room = self._rooms.get(connection.room_code)
        if room is None or connection.closed:
            return
        await self._send_error(connection, "Неизвестная команда")

    async def _close_room(self, room: Room) -> None:
        self._rooms.pop(room.code, None)
        connections = list(room.connections)
        room.connections.clear()
        for connection in connections:
            connection.closed = True
            try:
                await connection.send({"type": "closed"})
            except Exception:
                pass
        for connection in connections:
            try:
                await connection.close()
            except Exception:
                pass

    async def tick(self, now: float) -> None:
        """Обновить комнаты по наступившим дедлайнам (пока только лобби)."""
        return None

    def active_room_codes(self) -> list[str]:
        return list(self._rooms)
