"""Шаблон новой игры для бэкенда. Не зарегистрирован в приложении."""

from backend.games._template.definition import TEMPLATE_GAME_ID, TemplateGameDefinition
from backend.games._template.game import TemplateGame, TemplateSettings

__all__ = [
    "TEMPLATE_GAME_ID",
    "TemplateGame",
    "TemplateGameDefinition",
    "TemplateSettings",
]
