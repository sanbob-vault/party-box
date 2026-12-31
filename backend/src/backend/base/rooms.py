"""Комнаты, лобби и подключения. Без правил конкретных игр."""

from __future__ import annotations

import random
import secrets
import time
import unicodedata
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from backend.base.game import (
    GameDefinition,
    GameError,
    GameRegistry,
    GameSession,
    Participant,
)

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 4
MAX_NAME_LENGTH = 24

SendFn = Callable[[dict[str, Any]], Awaitable[None]]
CloseFn = Callable[[], Awaitable[None]]
Role = Literal["host", "player"]
RoomPhase = Literal["lobby", "playing", "finished"]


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


def _players_count_label(count: int) -> str:
    if count % 10 == 1 and count % 100 != 11:
        word = "игрок"
    elif 2 <= count % 10 <= 4 and not 12 <= count % 100 <= 14:
        word = "игрока"
    else:
        word = "игроков"
    return f"{count} {word}"


class Room:
    """Комната, лобби и текущая партия выбранной игры."""

    def __init__(
        self,
        *,
        code: str,
        host_token: str,
        definition: GameDefinition | None = None,
        settings: Any = None,
    ) -> None:
        self.code = code
        self.host_token = host_token
        self.definition = definition
        self.settings = settings
        self.players: list[Player] = []
        self.connections: list[Connection] = []
        self.revision = 0
        self._game: GameSession | None = None
        self._next_player_number = 1

    @property
    def game(self) -> GameSession | None:
        return self._game

    @property
    def game_id(self) -> str | None:
        return self.definition.id if self.definition is not None else None

    @property
    def min_players(self) -> int | None:
        return self.definition.min_players if self.definition is not None else None

    @property
    def phase(self) -> RoomPhase:
        if self._game is None:
            return "lobby"
        if self._game.finished:
            return "finished"
        return "playing"

    def new_player(self, name: str, token: str) -> Player:
        player = Player(
            id=f"p{self._next_player_number}",
            name=name,
            token=token,
        )
        self._next_player_number += 1
        return player

    def configure(self, definition: GameDefinition, settings: Any) -> None:
        self.definition = definition
        self.settings = settings

    def clear_game(self) -> None:
        self._game = None
        self.definition = None
        self.settings = None

    def start_game(
        self,
        participants: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> None:
        assert self.definition is not None
        self._game = self.definition.create_session(self.settings, participants, rng, now)

    def _players_payload(self) -> list[dict[str, str]]:
        return [{"id": player.id, "name": player.name} for player in self.players]

    def _room_payload(self, player_id: str | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "code": self.code,
            "game_id": self.game_id,
            "phase": self.phase,
            "min_players": self.min_players,
            "players": self._players_payload(),
        }
        if player_id is not None:
            player = next((item for item in self.players if item.id == player_id), None)
            if player is None:
                raise RoomError("unknown_player", "Игрок не найден в комнате", 404)
            payload["you"] = {"id": player.id, "name": player.name}
        return payload

    def _lobby_payload(self) -> dict[str, Any] | None:
        if self._game is not None or self.definition is None:
            return None
        return self.definition.lobby_view(self.settings)

    def host_view(self, now: float) -> dict[str, Any]:
        return {
            "room": self._room_payload(),
            "lobby": self._lobby_payload(),
            "game": self._game.host_view(now) if self._game is not None else None,
        }

    def player_view(self, player_id: str, now: float) -> dict[str, Any]:
        room_payload = self._room_payload(player_id)
        return {
            "room": room_payload,
            "lobby": self._lobby_payload(),
            "game": self._game.player_view(player_id, now) if self._game is not None else None,
        }


class RoomManager:
    """Все комнаты процесса. Состояние живёт только в памяти."""

    def __init__(
        self,
        games: GameRegistry,
        *,
        clock: Callable[[], float] = time.monotonic,
        code_factory: Callable[[], str] | None = None,
        token_factory: Callable[[], str] | None = None,
        rng_factory: Callable[[], random.Random] | None = None,
    ) -> None:
        self.games = games
        self._clock = clock
        self._code_factory = code_factory or _random_code
        self._token_factory = token_factory or _random_token
        self._rng_factory = rng_factory or random.Random
        self._rooms: dict[str, Room] = {}
        self._connection_seq = 0

    def now(self) -> float:
        return self._clock()

    def get_room(self, code: str) -> Room:
        room = self._rooms.get(normalize_code(code))
        if room is None:
            raise RoomError("room_not_found", "Комната не найдена", 404)
        return room

    def _resolve_game(
        self,
        game_id: str,
        settings: Mapping[str, Any] | None,
    ) -> tuple[GameDefinition, Any]:
        definition = self.games.get(game_id)
        if definition is None:
            raise RoomError("game_not_found", "Игра не найдена", 404)
        try:
            validated_settings = definition.validate_settings(settings or {})
        except GameError as error:
            raise RoomError(error.code, error.message, error.status) from error
        return definition, validated_settings

    def create_room(
        self,
        game_id: str | None = None,
        settings: Mapping[str, Any] | None = None,
    ) -> Room:
        definition: GameDefinition | None = None
        validated_settings: Any = None
        if game_id is not None:
            definition, validated_settings = self._resolve_game(game_id, settings)

        code = self._new_code()
        room = Room(
            code=code,
            host_token=self._token_factory(),
            definition=definition,
            settings=validated_settings,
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

    async def _sync_room(self, room: Room, now: float) -> bool:
        game = room.game
        if game is None or game.next_deadline is None:
            return False
        changed = game.sync(now)
        if changed and self._rooms.get(room.code) is room:
            await self._broadcast(room, now)
        return changed

    def configure_room(
        self,
        room: Room,
        game_id: str,
        settings: Mapping[str, Any] | None = None,
    ) -> None:
        if room.phase == "playing":
            raise RoomError("game_in_progress", "Игра уже идёт", 409)
        if room.game is not None:
            raise RoomError("not_in_lobby", "Сначала вернитесь в лобби", 409)
        definition, validated_settings = self._resolve_game(game_id, settings)
        room.configure(definition, validated_settings)

    async def _configure_game(
        self,
        room: Room,
        game_id: str,
        settings: Mapping[str, Any],
        now: float,
    ) -> None:
        self.configure_room(room, game_id, settings)
        if self._rooms.get(room.code) is room:
            await self._broadcast(room, now)

    async def _clear_game(self, room: Room, now: float) -> None:
        if room.phase == "playing":
            raise RoomError("game_in_progress", "Игра уже идёт", 409)
        if room.game is None and room.definition is None:
            return
        room.clear_game()
        if self._rooms.get(room.code) is room:
            await self._broadcast(room, now)

    async def _start_game(self, room: Room, now: float) -> None:
        if room.game is not None:
            raise RoomError("already_started", "Игра уже началась", 409)
        if room.definition is None:
            raise RoomError("no_game", "Сначала выберите игру", 409)
        min_players = room.definition.min_players
        if len(room.players) < min_players:
            raise RoomError(
                "not_enough_players",
                f"Для старта нужно минимум {_players_count_label(min_players)}",
                409,
            )
        participants = [Participant(id=player.id, name=player.name) for player in room.players]
        try:
            room.start_game(participants, self._rng_factory(), now)
        except GameError as error:
            raise RoomError(error.code, error.message, error.status) from error
        await self._broadcast(room, now)

    async def _host_game_command(
        self,
        room: Room,
        action: str,
        payload: Mapping[str, Any],
        now: float,
    ) -> None:
        game = room.game
        if game is None:
            raise RoomError("not_playing", "Игра ещё не началась", 409)
        if await self._sync_room(room, now):
            return
        try:
            game.host_command(action, payload, now)
        except GameError as error:
            raise RoomError(error.code, error.message, error.status) from error
        if self._rooms.get(room.code) is room:
            await self._broadcast(room, now)

    async def _player_game_command(
        self,
        room: Room,
        player_id: str,
        action: str,
        payload: Mapping[str, Any],
        now: float,
    ) -> None:
        game = room.game
        if game is None:
            raise RoomError("not_playing", "Игра ещё не началась", 409)
        await self._sync_room(room, now)
        try:
            game.player_command(player_id, action, payload, now)
        except GameError as error:
            raise RoomError(error.code, error.message, error.status) from error
        if self._rooms.get(room.code) is room:
            await self._broadcast(room, now)

    async def _play_again(self, room: Room, now: float) -> None:
        if room.phase != "finished":
            raise RoomError(
                "not_finished",
                "Сыграть ещё раз можно только после окончания партии",
                409,
            )
        room._game = None
        await self._broadcast(room, now)

    async def handle_host_message(
        self, connection: Connection, payload: dict[str, Any], now: float
    ) -> None:
        room = self._rooms.get(connection.room_code)
        if room is None or connection.closed:
            return
        message_type = payload.get("type")
        try:
            if message_type == "room.close":
                await self._close_room(room)
                return
            if message_type == "room.configure":
                game_id = payload.get("game_id")
                settings = payload.get("settings", {})
                if not isinstance(game_id, str) or not game_id or not isinstance(settings, Mapping):
                    raise RoomError("invalid_settings", "Некорректные данные запроса", 422)
                await self._configure_game(room, game_id, settings, now)
            elif message_type == "room.clear_game":
                await self._clear_game(room, now)
            elif message_type == "room.start":
                await self._start_game(room, now)
            elif message_type == "room.play_again":
                await self._play_again(room, now)
            elif isinstance(message_type, str) and message_type.startswith("game."):
                action = message_type.removeprefix("game.")
                if not action:
                    raise RoomError("unknown_command", "Неизвестная команда", 400)
                await self._host_game_command(room, action, payload, now)
            else:
                raise RoomError("unknown_command", "Неизвестная команда", 400)
        except RoomError as error:
            if not connection.closed and self._rooms.get(room.code) is room:
                await self._send_error(connection, error.message)

    async def handle_player_message(
        self, connection: Connection, payload: dict[str, Any], now: float
    ) -> None:
        room = self._rooms.get(connection.room_code)
        if room is None or connection.closed:
            return
        message_type = payload.get("type")
        if not isinstance(message_type, str) or not message_type.startswith("game."):
            await self._send_error(connection, "Неизвестная команда")
            return
        action = message_type.removeprefix("game.")
        if not action:
            await self._send_error(connection, "Неизвестная команда")
            return
        if room.game is None:
            await self._send_error(connection, "Игра ещё не началась")
            return

        await self._sync_room(room, now)
        if connection.closed or self._rooms.get(room.code) is not room:
            return
        assert connection.player_id is not None
        try:
            await self._player_game_command(room, connection.player_id, action, payload, now)
        except RoomError as error:
            await self._send_error(connection, error.message)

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
        """Перевести комнаты через наступившие дедлайны и разослать состояние."""
        for room in list(self._rooms.values()):
            game = room.game
            if game is None or game.next_deadline is None or now < game.next_deadline:
                continue
            if game.sync(now) and self._rooms.get(room.code) is room:
                await self._broadcast(room, now)

    def active_room_codes(self) -> list[str]:
        return list(self._rooms)
