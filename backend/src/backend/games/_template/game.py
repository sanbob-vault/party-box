"""Правила одной партии игры-шаблона.

Шаблон не подключён к приложению: скопируйте папку в свой пакет игры,
переименуйте идентификаторы и зарегистрируйте игру в `backend/games/__init__.py`.
Подробная инструкция — в `docs/adding-a-game.md`.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from backend.base.game import GameError, Participant

MIN_PLAYERS = 1
MIN_SECONDS = 5
MAX_SECONDS = 60
DEFAULT_SECONDS = 15

TemplatePhase = Literal["playing", "finished"]


@dataclass(frozen=True)
class TemplateSettings:
    seconds: int


@dataclass(frozen=True)
class TemplateScore:
    player_id: str
    name: str
    score: int

    def as_dict(self) -> dict[str, object]:
        return {"player_id": self.player_id, "name": self.name, "score": self.score}


def validate_template_settings(raw: Mapping[str, Any]) -> TemplateSettings:
    """Проверить настройки, пришедшие из лобби."""
    if not isinstance(raw, Mapping) or not set(raw) <= {"seconds"}:
        raise GameError("invalid_settings", "Некорректные данные запроса", 422)

    seconds = raw.get("seconds", DEFAULT_SECONDS)
    if (
        isinstance(seconds, bool)
        or not isinstance(seconds, int)
        or not MIN_SECONDS <= seconds <= MAX_SECONDS
    ):
        raise GameError(
            "invalid_seconds",
            f"Время партии — от {MIN_SECONDS} до {MAX_SECONDS} секунд",
            422,
        )
    return TemplateSettings(seconds=seconds)


class TemplateGame:
    """Пример партии: игроки нажимают кнопку, пока идёт таймер."""

    def __init__(
        self,
        *,
        title: str,
        seconds: int,
        players: tuple[Participant, ...],
        phase: TemplatePhase,
        deadline: float | None,
        scores: dict[str, int],
    ) -> None:
        self.title = title
        self.seconds = seconds
        self.players = players
        self.phase: TemplatePhase = phase
        self.deadline = deadline
        self._scores = scores

    @classmethod
    def start(
        cls,
        *,
        title: str,
        seconds: int,
        players: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> TemplateGame:
        players_tuple = tuple(players)
        if not players_tuple:
            raise GameError("not_enough_players", "Нужен хотя бы один игрок", 409)
        if len({player.id for player in players_tuple}) != len(players_tuple):
            raise GameError("duplicate_player", "Игроки должны быть уникальны")
        return cls(
            title=title,
            seconds=seconds,
            players=players_tuple,
            phase="playing",
            deadline=now + seconds,
            scores={player.id: 0 for player in players_tuple},
        )

    @property
    def finished(self) -> bool:
        return self.phase == "finished"

    @property
    def next_deadline(self) -> float | None:
        return self.deadline if self.phase == "playing" else None

    def sync(self, now: float) -> bool:
        if self.phase == "playing" and self.deadline is not None and now >= self.deadline:
            self.phase = "finished"
            self.deadline = None
            return True
        return False

    def host_command(self, action: str, payload: Mapping[str, Any], now: float) -> None:
        if action != "finish":
            raise GameError("unknown_command", "Неизвестная команда", 400)
        if self.phase == "finished":
            raise GameError("already_finished", "Игра уже завершена")
        self.phase = "finished"
        self.deadline = None

    def player_command(
        self,
        player_id: str,
        action: str,
        payload: Mapping[str, Any],
        now: float,
    ) -> None:
        if action != "tap":
            raise GameError("unknown_command", "Неизвестная команда", 400)
        if self.phase == "finished":
            raise GameError("not_accepting", "Игра уже завершена")
        if player_id not in self._scores:
            raise GameError("unknown_player", "Игрок не участвует в партии")
        self._scores[player_id] += 1

    def _leaderboard(self) -> list[dict[str, object]]:
        entries = [
            TemplateScore(player_id=player.id, name=player.name, score=self._scores[player.id])
            for player in self.players
        ]
        entries.sort(key=lambda entry: (-entry.score, entry.name.casefold(), entry.player_id))
        return [entry.as_dict() for entry in entries]

    def _remaining_ms(self, now: float) -> int:
        if self.deadline is None:
            return 0
        return max(0, math.ceil((self.deadline - now) * 1000))

    def host_view(self, now: float) -> dict[str, Any]:
        view: dict[str, Any] = {
            "title": self.title,
            "phase": self.phase,
            "leaderboard": self._leaderboard(),
        }
        if self.phase == "playing":
            view["remaining_ms"] = self._remaining_ms(now)
        return view

    def player_view(self, player_id: str, now: float) -> dict[str, Any]:
        if player_id not in self._scores:
            raise GameError("unknown_player", "Игрок не участвует в партии")
        view = self.host_view(now)
        view["your_score"] = self._scores[player_id]
        return view
