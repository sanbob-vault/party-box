from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.games.quiz.packs import (
    MAX_OPTION_LENGTH,
    MAX_OPTIONS,
    MAX_PROMPT_LENGTH,
    MAX_QUESTIONS,
    MAX_TITLE_LENGTH,
    PackValidationError,
    load_catalog,
    parse_pack,
    read_pack_file,
)
from backend.main import create_app

VALID_PACK = {
    "title": "Тестовый квиз",
    "questions": [
        {
            "prompt": "Столица России?",
            "options": ["Москва", "Казань"],
            "answer": "Москва",
            "note": "Так написано в учебнике",
        }
    ],
}


def make_pack() -> dict[str, object]:
    return json.loads(json.dumps(VALID_PACK))


def test_parse_valid_pack_and_defaults() -> None:
    pack = parse_pack(make_pack(), "demo")

    assert pack.id == "demo"
    assert pack.title == "Тестовый квиз"
    assert pack.shuffle_questions is True
    assert pack.shuffle_options is True
    assert pack.question_count == 1
    question = pack.questions[0]
    assert question.prompt == "Столица России?"
    assert question.options == ("Москва", "Казань")
    assert question.correct_index == 0
    assert question.note == "Так написано в учебнике"
    assert pack.summary() == {"id": "demo", "title": "Тестовый квиз", "question_count": 1}


def test_parse_trims_strings_and_flags() -> None:
    raw = {
        "title": "  Квиз  ",
        "shuffle_questions": False,
        "shuffle_options": False,
        "questions": [
            {
                "prompt": "  Вопрос  ",
                "options": ["  А  ", " Б "],
                "answer": " Б ",
                "note": "   ",
            }
        ],
    }

    pack = parse_pack(raw, "p")

    assert pack.title == "Квиз"
    assert pack.shuffle_questions is False
    assert pack.shuffle_options is False
    assert pack.questions[0].prompt == "Вопрос"
    assert pack.questions[0].options == ("А", "Б")
    assert pack.questions[0].correct_index == 1
    assert pack.questions[0].note is None


def test_unknown_fields_are_ignored() -> None:
    raw = make_pack()
    raw["version"] = 99
    raw["questions"][0]["difficulty"] = "easy"  # type: ignore[index]

    pack = parse_pack(raw, "p")

    assert pack.question_count == 1


def _invalid_cases() -> list[tuple[object, str]]:
    cases: list[tuple[object, str]] = []

    cases.append(([], "JSON-объект"))
    cases.append(({}, "title"))

    raw = make_pack()
    raw["title"] = " "
    cases.append((raw, "title"))

    raw = make_pack()
    raw["title"] = "x" * (MAX_TITLE_LENGTH + 1)
    cases.append((raw, "title"))

    raw = make_pack()
    raw["title"] = 42
    cases.append((raw, "title"))

    raw = make_pack()
    raw["shuffle_questions"] = "yes"
    cases.append((raw, "shuffle_questions"))

    raw = make_pack()
    raw["shuffle_options"] = 1
    cases.append((raw, "shuffle_options"))

    raw = make_pack()
    raw["questions"] = []
    cases.append((raw, "questions"))

    raw = make_pack()
    raw["questions"] = "нет"
    cases.append((raw, "questions"))

    raw = make_pack()
    raw["questions"] = [
        {"prompt": "Q", "options": ["A", "B"], "answer": "A"} for _ in range(MAX_QUESTIONS + 1)
    ]
    cases.append((raw, "questions"))

    raw = make_pack()
    raw["questions"] = ["not an object"]
    cases.append((raw, "Вопрос 1"))

    raw = make_pack()
    raw["questions"][0]["prompt"] = ""  # type: ignore[index]
    cases.append((raw, "prompt"))

    raw = make_pack()
    raw["questions"][0]["prompt"] = "x" * (MAX_PROMPT_LENGTH + 1)  # type: ignore[index]
    cases.append((raw, "prompt"))

    raw = make_pack()
    raw["questions"][0]["options"] = ["только один"]  # type: ignore[index]
    cases.append((raw, "вариантов"))

    raw = make_pack()
    raw["questions"][0]["options"] = [str(i) for i in range(MAX_OPTIONS + 1)]  # type: ignore[index]
    cases.append((raw, "вариантов"))

    raw = make_pack()
    raw["questions"][0]["options"] = "Москва, Казань"  # type: ignore[index]
    cases.append((raw, "options"))

    raw = make_pack()
    raw["questions"][0]["options"] = ["Москва", "   "]  # type: ignore[index]
    cases.append((raw, "вариант 2"))

    raw = make_pack()
    raw["questions"][0]["options"] = ["Москва", "x" * (MAX_OPTION_LENGTH + 1)]  # type: ignore[index]
    cases.append((raw, "вариант 2"))

    raw = make_pack()
    raw["questions"][0]["options"] = ["Москва", " Москва "]  # type: ignore[index]
    cases.append((raw, "повторяться"))

    raw = make_pack()
    raw["questions"][0]["answer"] = "Питер"  # type: ignore[index]
    cases.append((raw, "answer"))

    raw = make_pack()
    del raw["questions"][0]["answer"]  # type: ignore[index]
    cases.append((raw, "answer"))

    raw = make_pack()
    raw["questions"][0]["note"] = 123  # type: ignore[index]
    cases.append((raw, "note"))

    raw = make_pack()
    raw["questions"][0]["note"] = "x" * 301  # type: ignore[index]
    cases.append((raw, "note"))

    return cases


@pytest.mark.parametrize(("raw", "expected"), _invalid_cases())
def test_parse_rejects_invalid_pack(raw: object, expected: str) -> None:
    with pytest.raises(PackValidationError, match=expected):
        parse_pack(raw, "bad")


def test_question_error_mentions_number() -> None:
    raw = make_pack()
    raw["questions"].append({"prompt": "Без ответа", "options": ["А", "Б"]})  # type: ignore[union-attr]

    with pytest.raises(PackValidationError, match="Вопрос 2"):
        parse_pack(raw, "bad")


def write(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_load_catalog_collects_valid_packs_and_issues(tmp_path: Path) -> None:
    write(tmp_path / "b.json", VALID_PACK)
    invalid = make_pack()
    invalid["title"] = ""
    write(tmp_path / "a-bad.json", invalid)
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "ignored.txt").write_text("не набор", encoding="utf-8")

    catalog = load_catalog(tmp_path)

    assert [pack.id for pack in catalog.packs] == ["b"]
    issues = {issue.file: issue.message for issue in catalog.issues}
    assert set(issues) == {"a-bad.json", "broken.json"}
    assert "title" in issues["a-bad.json"]
    assert "Некорректный JSON" in issues["broken.json"]


def test_load_catalog_missing_directory(tmp_path: Path) -> None:
    catalog = load_catalog(tmp_path / "nope")

    assert catalog.packs == ()
    assert len(catalog.issues) == 1
    assert "не найдена" in catalog.issues[0].message


def test_read_pack_file_requires_utf8(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_bytes(b"\xff\xfe\x00")

    with pytest.raises(PackValidationError, match="UTF-8"):
        read_pack_file(path)


def test_repository_demo_pack_is_valid_and_large_enough() -> None:
    packs_dir = Path(__file__).resolve().parents[2] / "materials" / "quiz"
    catalog = load_catalog(packs_dir)

    assert catalog.issues == ()
    demo = next(pack for pack in catalog.packs if pack.id == "kto-eto-skazal")
    assert demo.question_count >= 8


def test_packs_api_returns_only_summaries_and_errors(tmp_path: Path) -> None:
    packs_dir = tmp_path / "quiz"
    packs_dir.mkdir()
    write(packs_dir / "good.json", VALID_PACK)
    bad = make_pack()
    bad["title"] = ""
    write(packs_dir / "bad.json", bad)
    client = TestClient(create_app(materials_dir=tmp_path))

    response = client.get("/api/games/quiz/packs")

    assert response.status_code == 200
    payload = response.json()
    assert payload["packs"] == [{"id": "good", "title": "Тестовый квиз", "question_count": 1}]
    assert [error["file"] for error in payload["errors"]] == ["bad.json"]
    text = response.text
    assert "Столица России" not in text
    assert "Так написано в учебнике" not in text

    write(packs_dir / "second.json", {**VALID_PACK, "title": "Второй набор"})
    second = client.get("/api/games/quiz/packs").json()
    assert [pack["id"] for pack in second["packs"]] == ["good", "second"]
