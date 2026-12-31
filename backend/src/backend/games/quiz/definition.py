"""Подключение квиза к базе комнат: настройки, лобби и запуск партии."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from backend.base.game import GameError, Participant
from backend.games.quiz.game import (
    DEFAULT_QUESTION_SECONDS,
    MIN_PLAYERS,
    QuizGame,
    default_rounds,
)
from backend.games.quiz.game import validate_settings as validate_quiz_settings
from backend.games.quiz.packs import QuizPack, load_catalog

QUIZ_GAME_ID = "quiz"
_SETTING_KEYS = {"pack_id", "rounds", "question_seconds"}


@dataclass(frozen=True)
class QuizSettings:
    pack: QuizPack
    rounds: int
    question_seconds: int


class QuizGameDefinition:
    id = QUIZ_GAME_ID
    title = "Квиз"
    description = (
        "Вопросы с вариантами ответа на общем экране, телефоны — пульты. "
        "Проверьте, кто из компании лучше всех угадывает."
    )
    min_players = MIN_PLAYERS

    def __init__(self, packs_dir: Path | str) -> None:
        self.packs_dir = Path(packs_dir)

    def validate_settings(self, raw: Mapping[str, Any]) -> QuizSettings:
        if not isinstance(raw, Mapping) or not set(raw) <= _SETTING_KEYS:
            raise _invalid_settings()

        pack_id = raw.get("pack_id")
        if not isinstance(pack_id, str):
            raise _invalid_settings()

        rounds = raw.get("rounds")
        question_seconds = raw.get("question_seconds", DEFAULT_QUESTION_SECONDS)

        catalog = load_catalog(self.packs_dir)
        pack = next((item for item in catalog.packs if item.id == pack_id), None)
        if pack is None:
            raise GameError(
                "pack_not_found",
                "Набор не найден или содержит ошибки",
                404,
            )

        chosen_rounds = default_rounds(pack) if rounds is None else rounds
        validate_quiz_settings(pack, chosen_rounds, question_seconds)
        return QuizSettings(
            pack=pack,
            rounds=chosen_rounds,
            question_seconds=question_seconds,
        )

    def lobby_view(self, settings: QuizSettings) -> dict[str, Any]:
        return {
            "title": settings.pack.title,
            "question_count": settings.pack.question_count,
            "settings": {
                "rounds": settings.rounds,
                "question_seconds": settings.question_seconds,
            },
        }

    def create_session(
        self,
        settings: QuizSettings,
        players: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> QuizGame:
        return QuizGame.start(
            settings.pack,
            settings.rounds,
            settings.question_seconds,
            players,
            rng,
            now,
        )


def _invalid_settings() -> GameError:
    return GameError("invalid_settings", "Некорректные данные запроса", 422)
