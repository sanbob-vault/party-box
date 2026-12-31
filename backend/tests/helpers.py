from __future__ import annotations

import copy
import json
import random
from collections.abc import Callable
from pathlib import Path
from typing import Any

from backend.base.game import GameRegistry
from backend.base.rooms import RoomManager
from backend.games.quiz.definition import QuizGameDefinition

OPTION_LETTERS = ("А", "Б", "В", "Г")


class FakeClock:
    def __init__(self, now: float = 100.0) -> None:
        self.value = now

    def __call__(self) -> float:
        return self.value

    def advance(self, seconds: float) -> float:
        self.value += seconds
        return self.value


def quiz_payload(
    *,
    title: str = "Тестовый квиз",
    count: int = 4,
    shuffle_questions: bool = False,
    shuffle_options: bool = False,
) -> dict[str, Any]:
    questions = []
    for number in range(1, count + 1):
        options = [f"В{number}-{letter}" for letter in OPTION_LETTERS[:4]]
        answer = options[(number - 1) % len(options)]
        questions.append(
            {
                "prompt": f"Вопрос {number}",
                "options": options,
                "answer": answer,
                "note": f"Пояснение {number}",
            }
        )
    return {
        "title": title,
        "shuffle_questions": shuffle_questions,
        "shuffle_options": shuffle_options,
        "questions": questions,
    }


def write_pack(
    materials_dir: Path,
    *,
    filename: str = "test.json",
    payload: object | None = None,
    **kwargs: Any,
) -> Path:
    packs_dir = materials_dir / "quiz"
    packs_dir.mkdir(parents=True, exist_ok=True)
    path = packs_dir / filename
    data = payload if payload is not None else quiz_payload(**kwargs)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def make_manager(
    materials_dir: Path,
    *,
    clock: FakeClock | None = None,
    codes: list[str] | None = None,
    tokens: list[str] | None = None,
    rng_factory: Callable[[], random.Random] | None = None,
    games: GameRegistry | None = None,
) -> tuple[RoomManager, FakeClock]:
    fake_clock = clock or FakeClock()
    code_iter = iter(codes) if codes is not None else None
    token_iter = iter(tokens) if tokens is not None else None
    registry = games or GameRegistry([QuizGameDefinition(materials_dir / "quiz")])
    manager = RoomManager(
        registry,
        clock=fake_clock,
        code_factory=(lambda: next(code_iter)) if code_iter is not None else None,
        token_factory=(lambda: next(token_iter)) if token_iter is not None else None,
        rng_factory=rng_factory,
    )
    return manager, fake_clock


class FakeConnection:
    """Поддельный WebSocket: складывает копии сообщений и умеет ломаться."""

    def __init__(self, *, fail: bool = False) -> None:
        self.messages: list[dict[str, Any]] = []
        self.closed = False
        self.fail = fail

    async def send(self, payload: dict[str, Any]) -> None:
        if self.fail:
            raise ConnectionError("канал недоступен")
        self.messages.append(copy.deepcopy(payload))

    async def close(self) -> None:
        self.closed = True

    def states(self) -> list[dict[str, Any]]:
        return [message for message in self.messages if message.get("type") == "state"]

    def last_state(self) -> dict[str, Any]:
        return self.states()[-1]

    def errors(self) -> list[str]:
        return [m["message"] for m in self.messages if m.get("type") == "error"]
