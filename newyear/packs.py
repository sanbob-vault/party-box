"""Загрузка и проверка наборов вопросов."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

MAX_TITLE_LENGTH = 100
MAX_QUESTIONS = 200
MAX_PROMPT_LENGTH = 500
MIN_OPTIONS = 2
MAX_OPTIONS = 6
MAX_OPTION_LENGTH = 120
MAX_NOTE_LENGTH = 300


class PackValidationError(ValueError):
    """Набор не соответствует формату."""


@dataclass(frozen=True)
class Question:
    prompt: str
    options: tuple[str, ...]
    correct_index: int
    note: str | None = None


@dataclass(frozen=True)
class QuizPack:
    id: str
    title: str
    questions: tuple[Question, ...]
    shuffle_questions: bool = True
    shuffle_options: bool = True

    @property
    def question_count(self) -> int:
        return len(self.questions)

    def summary(self) -> dict[str, object]:
        return {
            "id": self.id,
            "title": self.title,
            "question_count": self.question_count,
        }


@dataclass(frozen=True)
class PackIssue:
    file: str
    message: str


@dataclass(frozen=True)
class PackCatalog:
    packs: tuple[QuizPack, ...]
    issues: tuple[PackIssue, ...]


def _text(value: object, field: str, max_length: int) -> str:
    if not isinstance(value, str):
        raise PackValidationError(f"{field}: ожидается строка")
    text = value.strip()
    if not text:
        raise PackValidationError(f"{field}: не может быть пустым")
    if len(text) > max_length:
        raise PackValidationError(f"{field}: не длиннее {max_length} символов")
    return text


def _optional_bool(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise PackValidationError(f"{field}: ожидается true или false")
    return value


def _parse_question(raw: object, number: int) -> Question:
    prefix = f"Вопрос {number}"
    if not isinstance(raw, dict):
        raise PackValidationError(f"{prefix}: ожидается JSON-объект")

    prompt = _text(raw.get("prompt"), f"{prefix}, поле prompt", MAX_PROMPT_LENGTH)

    raw_options = raw.get("options")
    if not isinstance(raw_options, list):
        raise PackValidationError(f"{prefix}, поле options: ожидается массив")
    if not MIN_OPTIONS <= len(raw_options) <= MAX_OPTIONS:
        raise PackValidationError(
            f"{prefix}, поле options: нужно от {MIN_OPTIONS} до {MAX_OPTIONS} вариантов"
        )

    options: list[str] = []
    for index, raw_option in enumerate(raw_options, start=1):
        option = _text(
            raw_option,
            f"{prefix}, вариант {index}",
            MAX_OPTION_LENGTH,
        )
        if option in options:
            raise PackValidationError(f"{prefix}: варианты ответа не должны повторяться")
        options.append(option)

    answer = _text(raw.get("answer"), f"{prefix}, поле answer", MAX_OPTION_LENGTH)
    if answer not in options:
        raise PackValidationError(f"{prefix}: answer должен совпадать с одним из вариантов")

    note_value = raw.get("note")
    if note_value is None:
        note = None
    else:
        if not isinstance(note_value, str):
            raise PackValidationError(f"{prefix}, поле note: ожидается строка")
        note = note_value.strip()
        if not note:
            note = None
        elif len(note) > MAX_NOTE_LENGTH:
            raise PackValidationError(f"{prefix}, поле note: не длиннее {MAX_NOTE_LENGTH} символов")

    return Question(
        prompt=prompt,
        options=tuple(options),
        correct_index=options.index(answer),
        note=note,
    )


def parse_pack(raw: object, pack_id: str) -> QuizPack:
    """Проверить JSON-значение и превратить его в набор."""
    if not isinstance(raw, dict):
        raise PackValidationError("Ожидается JSON-объект")

    title = _text(raw.get("title"), "Поле title", MAX_TITLE_LENGTH)

    shuffle_questions = True
    if "shuffle_questions" in raw:
        shuffle_questions = _optional_bool(raw["shuffle_questions"], "Поле shuffle_questions")

    shuffle_options = True
    if "shuffle_options" in raw:
        shuffle_options = _optional_bool(raw["shuffle_options"], "Поле shuffle_options")

    raw_questions = raw.get("questions")
    if not isinstance(raw_questions, list):
        raise PackValidationError("Поле questions: ожидается массив")
    if not 1 <= len(raw_questions) <= MAX_QUESTIONS:
        raise PackValidationError(f"Поле questions: нужно от 1 до {MAX_QUESTIONS} вопросов")

    questions = tuple(
        _parse_question(raw_question, number)
        for number, raw_question in enumerate(raw_questions, start=1)
    )

    return QuizPack(
        id=pack_id,
        title=title,
        questions=questions,
        shuffle_questions=shuffle_questions,
        shuffle_options=shuffle_options,
    )


def read_pack_file(path: Path) -> QuizPack:
    """Прочитать и проверить один файл набора."""
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise PackValidationError("Файл должен быть в кодировке UTF-8") from exc
    except OSError as exc:
        raise PackValidationError(f"Не удалось прочитать файл: {exc.strerror or exc}") from exc

    try:
        raw = json.loads(content)
    except json.JSONDecodeError as exc:
        raise PackValidationError(
            f"Некорректный JSON: строка {exc.lineno}, столбец {exc.colno}"
        ) from exc

    return parse_pack(raw, pack_id=path.stem)


def load_catalog(packs_dir: Path) -> PackCatalog:
    """Собрать все валидные наборы из папки и список ошибок."""
    if not packs_dir.is_dir():
        return PackCatalog(
            packs=(),
            issues=(PackIssue(file=str(packs_dir), message="Папка наборов не найдена"),),
        )

    packs: list[QuizPack] = []
    issues: list[PackIssue] = []
    for path in sorted(packs_dir.glob("*.json")):
        if not path.is_file():
            continue
        try:
            packs.append(read_pack_file(path))
        except PackValidationError as exc:
            issues.append(PackIssue(file=path.name, message=str(exc)))

    return PackCatalog(packs=tuple(packs), issues=tuple(issues))
