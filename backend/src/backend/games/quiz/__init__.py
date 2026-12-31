"""Игра «Квиз»."""

from backend.games.quiz.api import create_quiz_router
from backend.games.quiz.definition import QUIZ_GAME_ID, QuizGameDefinition

__all__ = ["QUIZ_GAME_ID", "QuizGameDefinition", "create_quiz_router"]
