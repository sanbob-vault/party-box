"""Встроенные игры и их подключение к приложению."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fastapi import APIRouter

from backend.base.game import GameDefinition
from backend.games.quiz.api import create_quiz_router
from backend.games.quiz.definition import QuizGameDefinition


@dataclass(frozen=True)
class GamePlugin:
    """Игра для приложения: описание для базы и её HTTP-роутер."""

    definition: GameDefinition
    router: APIRouter | None = None


def build_game_plugins(materials_dir: Path) -> list[GamePlugin]:
    """Собрать встроенные игры. Новую игру достаточно добавить сюда."""
    quiz_packs_dir = materials_dir / "quiz"
    return [
        GamePlugin(
            definition=QuizGameDefinition(quiz_packs_dir),
            router=create_quiz_router(quiz_packs_dir),
        )
    ]


__all__ = ["GamePlugin", "build_game_plugins"]
