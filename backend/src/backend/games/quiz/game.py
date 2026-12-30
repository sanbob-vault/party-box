"""Правила одной партии квиза.

Модуль не знает о сети, комнатах и реальных часах: текущее время передаётся
в каждый метод явно. Это позволяет проверять таймеры без ожиданий.
"""

from __future__ import annotations

import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from backend.base.game import GameError, Participant
from backend.games.quiz.packs import QuizPack

MIN_PLAYERS = 2
MIN_QUESTION_SECONDS = 10
MAX_QUESTION_SECONDS = 60
REVEAL_SECONDS = 5
DEFAULT_QUESTION_SECONDS = 20
DEFAULT_ROUNDS = 8

Phase = Literal["question", "reveal", "finished"]


@dataclass(frozen=True)
class Round:
    prompt: str
    options: tuple[str, ...]
    correct_index: int
    note: str | None


@dataclass(frozen=True)
class LeaderboardEntry:
    player_id: str
    name: str
    score: int

    def as_dict(self) -> dict[str, object]:
        return {"player_id": self.player_id, "name": self.name, "score": self.score}


def default_rounds(pack: QuizPack) -> int:
    return min(DEFAULT_ROUNDS, pack.question_count)


def validate_settings(pack: QuizPack, rounds: int, question_seconds: int) -> None:
    """Проверить настройки будущей партии."""
    if isinstance(rounds, bool) or not isinstance(rounds, int):
        raise GameError("invalid_rounds", "Число раундов должно быть целым числом", 422)
    if not 1 <= rounds <= pack.question_count:
        raise GameError(
            "invalid_rounds",
            f"Число раундов — от 1 до {pack.question_count}",
            422,
        )
    if isinstance(question_seconds, bool) or not isinstance(question_seconds, int):
        raise GameError("invalid_seconds", "Время на вопрос должно быть целым числом", 422)
    if not MIN_QUESTION_SECONDS <= question_seconds <= MAX_QUESTION_SECONDS:
        raise GameError(
            "invalid_seconds",
            f"Время на вопрос — от {MIN_QUESTION_SECONDS} до {MAX_QUESTION_SECONDS} секунд",
            422,
        )


def build_rounds(pack: QuizPack, rounds: int, rng: random.Random) -> tuple[Round, ...]:
    """Выбрать вопросы и подготовить порядок вариантов для партии."""
    indexes = list(range(pack.question_count))
    if pack.shuffle_questions:
        rng.shuffle(indexes)
    selected = indexes[:rounds]

    result: list[Round] = []
    for question_index in selected:
        question = pack.questions[question_index]
        option_order = list(range(len(question.options)))
        if pack.shuffle_options:
            rng.shuffle(option_order)
        options = tuple(question.options[index] for index in option_order)
        correct_index = option_order.index(question.correct_index)
        result.append(
            Round(
                prompt=question.prompt,
                options=options,
                correct_index=correct_index,
                note=question.note,
            )
        )
    return tuple(result)


class QuizGame:
    """Состояние партии и её переходы."""

    def __init__(
        self,
        *,
        title: str,
        rounds: tuple[Round, ...],
        players: tuple[Participant, ...],
        question_seconds: int,
        phase: Phase,
        current_index: int,
        deadline: float | None,
        scores: dict[str, int],
        answers: dict[str, int],
    ) -> None:
        self.title = title
        self.rounds = rounds
        self.players = players
        self.question_seconds = question_seconds
        self.phase: Phase = phase
        self.current_index = current_index
        self.deadline = deadline
        self._scores = scores
        self.answers = answers

    @classmethod
    def start(
        cls,
        pack: QuizPack,
        rounds: int,
        question_seconds: int,
        players: Sequence[Participant],
        rng: random.Random,
        now: float,
    ) -> QuizGame:
        validate_settings(pack, rounds, question_seconds)
        players_tuple = tuple(players)
        if len(players_tuple) < MIN_PLAYERS:
            raise GameError("not_enough_players", "Для старта нужно минимум два игрока")
        if len({player.id for player in players_tuple}) != len(players_tuple):
            raise GameError("duplicate_player", "Игроки должны быть уникальны")

        prepared_rounds = build_rounds(pack, rounds, rng)
        return cls(
            title=pack.title,
            rounds=prepared_rounds,
            players=players_tuple,
            question_seconds=question_seconds,
            phase="question",
            current_index=0,
            deadline=now + question_seconds,
            scores={player.id: 0 for player in players_tuple},
            answers={},
        )

    @property
    def current_round(self) -> Round:
        return self.rounds[self.current_index]

    @property
    def rounds_total(self) -> int:
        return len(self.rounds)

    @property
    def next_deadline(self) -> float | None:
        return self.deadline

    @property
    def finished(self) -> bool:
        return self.phase == "finished"

    def host_command(self, action: str, payload: Mapping[str, Any], now: float) -> None:
        if action != "advance":
            raise GameError("unknown_command", "Неизвестная команда", 400)
        self.advance(now)

    def player_command(
        self,
        player_id: str,
        action: str,
        payload: Mapping[str, Any],
        now: float,
    ) -> None:
        if action != "answer":
            raise GameError("unknown_command", "Неизвестная команда", 400)
        self.submit_answer(player_id, payload.get("option"), now)  # type: ignore[arg-type]

    def remaining_ms(self, now: float) -> int:
        if self.deadline is None:
            return 0
        return max(0, math.ceil((self.deadline - now) * 1000))

    def score(self, player_id: str) -> int:
        return self._scores[player_id]

    def leaderboard(self) -> list[LeaderboardEntry]:
        entries = [
            LeaderboardEntry(
                player_id=player.id,
                name=player.name,
                score=self._scores[player.id],
            )
            for player in self.players
        ]
        entries.sort(key=lambda entry: (-entry.score, entry.name.casefold(), entry.player_id))
        return entries

    def sync(self, now: float) -> bool:
        """Перевести партию через все наступившие дедлайны.

        Возвращает True, если состояние изменилось.
        """
        changed = False
        while self.phase != "finished" and self.deadline is not None and now >= self.deadline:
            if self.phase == "question":
                self._begin_reveal(now)
            else:
                self._next_round_or_finish(now)
            changed = True
        return changed

    def submit_answer(self, player_id: str, option_index: int, now: float) -> None:
        if self.phase == "finished":
            raise GameError("not_accepting", "Игра уже завершена")
        if self.deadline is not None and now >= self.deadline:
            self.sync(now)
        if self.phase != "question":
            raise GameError("not_accepting", "Сейчас нельзя отвечать")
        if not any(player.id == player_id for player in self.players):
            raise GameError("unknown_player", "Игрок не участвует в этой партии")
        if (
            isinstance(option_index, bool)
            or not isinstance(option_index, int)
            or not 0 <= option_index < len(self.current_round.options)
        ):
            raise GameError("invalid_option", "Некорректный вариант ответа")
        if player_id in self.answers:
            raise GameError("already_answered", "Ответ уже принят")

        self.answers[player_id] = option_index
        if len(self.answers) == len(self.players):
            self._begin_reveal(now)

    def advance(self, now: float) -> None:
        """Досрочно завершить текущую фазу по команде ведущего."""
        if self.phase == "finished":
            raise GameError("already_finished", "Игра уже завершена")
        if self.sync(now):
            return
        if self.phase == "question":
            self._begin_reveal(now)
        else:
            self._next_round_or_finish(now)

    def _begin_reveal(self, now: float) -> None:
        current = self.current_round
        for player_id, option_index in self.answers.items():
            if option_index == current.correct_index:
                self._scores[player_id] += 1
        self.phase = "reveal"
        self.deadline = now + REVEAL_SECONDS

    def _next_round_or_finish(self, now: float) -> None:
        if self.current_index + 1 >= len(self.rounds):
            self.phase = "finished"
            self.deadline = None
            self.answers = {}
            return
        self.current_index += 1
        self.answers = {}
        self.phase = "question"
        self.deadline = now + self.question_seconds

    def _counts(self) -> list[int]:
        counts = [0] * len(self.current_round.options)
        for option_index in self.answers.values():
            counts[option_index] += 1
        return counts

    def _leaderboard_payload(self) -> list[dict[str, object]]:
        return [entry.as_dict() for entry in self.leaderboard()]

    def _player_name(self, player_id: str) -> str:
        for player in self.players:
            if player.id == player_id:
                return player.name
        raise GameError("unknown_player", "Игрок не участвует в этой партии")

    def host_view(self, now: float) -> dict[str, Any]:
        """Снимок состояния для ведущего. Не содержит ответов до вскрытия."""
        if self.phase == "finished":
            return {
                "title": self.title,
                "phase": "finished",
                "leaderboard": self._leaderboard_payload(),
            }

        current = self.current_round
        base: dict[str, Any] = {
            "title": self.title,
            "phase": self.phase,
            "round": self.current_index + 1,
            "rounds_total": len(self.rounds),
            "prompt": current.prompt,
            "options": list(current.options),
            "remaining_ms": self.remaining_ms(now),
            "answered_count": len(self.answers),
            "players_count": len(self.players),
        }
        if self.phase == "reveal":
            base.update(
                {
                    "correct_index": current.correct_index,
                    "note": current.note,
                    "counts": self._counts(),
                    "leaderboard": self._leaderboard_payload(),
                }
            )
        return base

    def player_view(self, player_id: str, now: float) -> dict[str, Any]:
        """Снимок состояния для одного игрока."""
        self._player_name(player_id)

        if self.phase == "finished":
            return {
                "title": self.title,
                "phase": "finished",
                "leaderboard": self._leaderboard_payload(),
                "your_score": self._scores[player_id],
            }

        current = self.current_round
        your_answer = self.answers.get(player_id)
        base: dict[str, Any] = {
            "title": self.title,
            "phase": self.phase,
            "round": self.current_index + 1,
            "rounds_total": len(self.rounds),
            "prompt": current.prompt,
            "options": list(current.options),
            "remaining_ms": self.remaining_ms(now),
            "your_answer": your_answer,
            "answered_count": len(self.answers),
            "players_count": len(self.players),
        }
        if self.phase == "reveal":
            base.update(
                {
                    "correct_index": current.correct_index,
                    "note": current.note,
                    "counts": self._counts(),
                    "was_correct": your_answer == current.correct_index,
                    "your_score": self._scores[player_id],
                    "leaderboard": self._leaderboard_payload(),
                }
            )
        return base
