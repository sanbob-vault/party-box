"""Подключение игры-шаблона к контракту базы."""

from __future__ import annotations

import random
from collections.abc import Mapping, Sequence
from typing import Any

from backend.base.game import Participant
from backend.games._template.game import (
    MIN_PLAYERS,
    TemplateGame,
    TemplateSettings,
    validate_template_settings,
)

TEMPLATE_GAME_ID = "template"


class TemplateGameDefinition:
    id = TEMPLATE_GAME_ID
    title = "Шаблон"
    description = "Мини-игра-пример: игроки нажимают кнопку и набирают очки за отведённое время."
    min_players = MIN_PLAYERS

    def validate_settings(self, raw: Mapping[str, Any]) -> TemplateSettings:
        return validate_template_settings(raw)

    def lobby_view(self, settings: TemplateSettings) -> dict[str, Any]:
        return {"title": self.title, "seconds": settings.seconds}

    def create_session(
        self,
        settings: TemplateSettings,
        players: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> TemplateGame:
        return TemplateGame.start(
            title=self.title,
            seconds=settings.seconds,
            players=players,
            rng=rng,
            now=now,
        )
