"""Контракт между базой комнат и играми."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class Participant:
    """Участник партии без токенов и данных подключения."""

    id: str
    name: str


class GameError(Exception):
    """Действие невозможно по правилам игры."""

    def __init__(self, code: str, message: str, status: int = 409) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


class GameSession(Protocol):
    """Одна партия конкретной игры."""

    @property
    def finished(self) -> bool: ...

    @property
    def next_deadline(self) -> float | None: ...

    def sync(self, now: float) -> bool: ...

    def host_command(self, action: str, payload: Mapping[str, Any], now: float) -> None: ...

    def player_command(
        self,
        player_id: str,
        action: str,
        payload: Mapping[str, Any],
        now: float,
    ) -> None: ...

    def host_view(self, now: float) -> dict[str, Any]: ...

    def player_view(self, player_id: str, now: float) -> dict[str, Any]: ...


class GameDefinition(Protocol):
    """Описание игры, которое использует база."""

    id: str
    title: str
    description: str
    min_players: int

    def validate_settings(self, raw: Mapping[str, Any]) -> Any: ...

    def lobby_view(self, settings: Any) -> dict[str, Any]: ...

    def create_session(
        self,
        settings: Any,
        players: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> GameSession: ...


class GameRegistry:
    """Встроенные игры процесса."""

    def __init__(self, games: Sequence[GameDefinition]) -> None:
        self._games: dict[str, GameDefinition] = {}
        for game in games:
            if game.id in self._games:
                raise ValueError(f"Игра {game.id!r} зарегистрирована дважды")
            self._games[game.id] = game

    def get(self, game_id: str) -> GameDefinition | None:
        return self._games.get(game_id)

    def summaries(self) -> list[dict[str, object]]:
        return [
            {
                "id": game.id,
                "title": game.title,
                "description": game.description,
                "min_players": game.min_players,
            }
            for game in self._games.values()
        ]
