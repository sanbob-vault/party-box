from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from backend.main import create_app
from tests.helpers import write_pack

FORBIDDEN_BEFORE_REVEAL = {"correct_index", "note", "counts", "was_correct", "leaderboard"}


def preconfigure(client: TestClient, code: str, settings: dict[str, object]) -> None:
    manager = client.app.state.manager  # type: ignore[attr-defined]
    manager.configure_room(manager.get_room(code), "quiz", settings)


def make_client(tmp_path: Path, codes: list[str]) -> TestClient:
    code_iter = iter(codes)
    app = create_app(
        materials_dir=tmp_path,
        web_dist=tmp_path / "no-dist",
        start_timers=False,
        code_factory=lambda: next(code_iter),
    )
    return TestClient(app)


def state(message: dict[str, Any]) -> dict[str, Any]:
    assert message["type"] == "state"
    return message["view"]


def room(message: dict[str, Any]) -> dict[str, Any]:
    return state(message)["room"]


def game(message: dict[str, Any]) -> dict[str, Any]:
    payload = state(message)["game"]
    assert payload is not None
    return payload


def assert_no_secrets(message: dict[str, Any], *, allow_note: bool = False) -> None:
    view = game(message)
    assert view["phase"] == "question"
    for key in FORBIDDEN_BEFORE_REVEAL:
        assert key not in view, key
    text = json.dumps(message, ensure_ascii=False)
    assert "Вопрос 2" not in text
    assert "В2-" not in text
    if not allow_note:
        assert "Пояснение" not in text


def test_full_game_over_websocket(tmp_path: Path) -> None:
    write_pack(tmp_path, count=4)

    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms")
        assert created.status_code == 201
        host_token = created.json()["host_token"]
        preconfigure(client, "ABCD", {"pack_id": "test", "rounds": 2, "question_seconds": 10})

        first = client.post("/api/rooms/ABCD/join", json={"name": "Аня"}).json()
        second = client.post("/api/rooms/ABCD/join", json={"name": "Борис"}).json()
        assert first["player_id"] == "p1"
        assert second["player_id"] == "p2"

        with client.websocket_connect(f"/ws/host/ABCD?token={host_token}") as host_ws:
            hello = host_ws.receive_json()
            assert hello["type"] == "state"
            assert hello["revision"] == 2
            assert room(hello)["phase"] == "lobby"
            assert room(hello)["game_id"] == "quiz"
            assert [player["name"] for player in room(hello)["players"]] == [
                "Аня",
                "Борис",
            ]

            with client.websocket_connect(f"/ws/play/ABCD?token={first['player_token']}") as p1_old:
                p1_hello = p1_old.receive_json()
                assert p1_hello["revision"] == 2
                assert room(p1_hello)["you"] == {"id": "p1", "name": "Аня"}

                host_ws.send_json({"type": "room.start"})
                host_question = host_ws.receive_json()
                p1_question = p1_old.receive_json()
                for message in (host_question, p1_question):
                    assert message["type"] == "state"
                    assert message["revision"] == 3
                    assert room(message)["phase"] == "playing"
                    assert_no_secrets(message)
                    view = game(message)
                    assert view["round"] == 1
                    assert view["rounds_total"] == 2
                    assert view["prompt"] == "Вопрос 1"
                    assert 0 < view["remaining_ms"] <= 10_000
                assert "your_answer" not in game(host_question)
                assert game(p1_question)["your_answer"] is None

                p1_old.send_json({"type": "game.answer", "option": 0})
                host_after = host_ws.receive_json()
                p1_after = p1_old.receive_json()
                assert host_after["revision"] == 4
                assert game(host_after)["phase"] == "question"
                assert game(host_after)["answered_count"] == 1
                assert game(host_after)["players_count"] == 2
                assert game(p1_after)["your_answer"] == 0
                assert "your_answer" not in game(host_after)
                for message in (host_after, p1_after):
                    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(game(message))
                    text = json.dumps(message, ensure_ascii=False)
                    assert "Пояснение 1" not in text
                    assert "Вопрос 2" not in text
                    assert "В2-" not in text

            # Игрок перезагружает страницу и возвращается по тому же токену.
            with client.websocket_connect(f"/ws/play/ABCD?token={first['player_token']}") as p1_ws:
                restored = p1_ws.receive_json()
                assert restored["revision"] == 4
                assert game(restored)["phase"] == "question"
                assert game(restored)["your_answer"] == 0

                p1_ws.send_json({"type": "game.answer", "option": 1})
                assert p1_ws.receive_json() == {
                    "type": "error",
                    "message": "Ответ уже принят",
                }

                # Игрок не может управлять игрой.
                p1_ws.send_json({"type": "game.advance"})
                assert p1_ws.receive_json() == {
                    "type": "error",
                    "message": "Неизвестная команда",
                }

                with client.websocket_connect(
                    f"/ws/play/ABCD?token={second['player_token']}"
                ) as p2_ws:
                    p2_hello = p2_ws.receive_json()
                    assert p2_hello["revision"] == 4
                    assert game(p2_hello)["your_answer"] is None
                    assert "your_answer" not in game(host_after)

                    # Второй игрок отвечает неверно — все ответили, вскрытие.
                    p2_ws.send_json({"type": "game.answer", "option": 1})
                    host_reveal = host_ws.receive_json()
                    p1_reveal = p1_ws.receive_json()
                    p2_reveal = p2_ws.receive_json()
                    for message in (host_reveal, p1_reveal, p2_reveal):
                        assert message["revision"] == 5
                        view = game(message)
                        assert view["phase"] == "reveal"
                        assert view["correct_index"] == 0
                        assert view["note"] == "Пояснение 1"
                        assert view["counts"] == [1, 1, 0, 0]
                        assert view["leaderboard"] == [
                            {"player_id": "p1", "name": "Аня", "score": 1},
                            {"player_id": "p2", "name": "Борис", "score": 0},
                        ]
                        assert "Вопрос 2" not in json.dumps(message, ensure_ascii=False)
                    assert "your_answer" not in game(host_reveal)
                    assert game(p1_reveal)["was_correct"] is True
                    assert game(p1_reveal)["your_score"] == 1
                    assert game(p2_reveal)["was_correct"] is False
                    assert game(p2_reveal)["your_answer"] == 1
                    assert game(p2_reveal)["your_score"] == 0

                    host_ws.send_json({"type": "game.advance"})
                    host_q2 = host_ws.receive_json()
                    p1_q2 = p1_ws.receive_json()
                    p2_q2 = p2_ws.receive_json()
                    for message in (host_q2, p1_q2, p2_q2):
                        assert message["revision"] == 6
                        view = game(message)
                        assert view["phase"] == "question"
                        assert view["round"] == 2
                        assert view["prompt"] == "Вопрос 2"
                        assert view["remaining_ms"] == 10_000
                        assert view["answered_count"] == 0
                        assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(view)
                    for player_question in (p1_q2, p2_q2):
                        assert game(player_question)["your_answer"] is None
                    assert "your_answer" not in game(host_q2)

                    # Ведущий пропускает вопрос без ответов.
                    host_ws.send_json({"type": "game.advance"})
                    host_r2 = host_ws.receive_json()
                    p1_r2 = p1_ws.receive_json()
                    p2_r2 = p2_ws.receive_json()
                    for message in (host_r2, p1_r2, p2_r2):
                        assert message["revision"] == 7
                        assert game(message)["phase"] == "reveal"
                        assert game(message)["counts"] == [0, 0, 0, 0]
                        assert game(message)["note"] == "Пояснение 2"
                    assert game(p1_r2)["your_score"] == 1
                    assert game(p2_r2)["your_score"] == 0

                    host_ws.send_json({"type": "game.advance"})
                    host_fin = host_ws.receive_json()
                    p1_fin = p1_ws.receive_json()
                    p2_fin = p2_ws.receive_json()
                    expected_board = [
                        {"player_id": "p1", "name": "Аня", "score": 1},
                        {"player_id": "p2", "name": "Борис", "score": 0},
                    ]
                    for message in (host_fin, p1_fin, p2_fin):
                        assert message["revision"] == 8
                        assert room(message)["phase"] == "finished"
                        assert game(message)["phase"] == "finished"
                        assert game(message)["leaderboard"] == expected_board
                    assert "your_score" not in game(host_fin)
                    assert game(p1_fin)["your_score"] == 1
                    assert game(p2_fin)["your_score"] == 0

                    # Вход нового игрока посреди партии отклоняется.
                    late = client.post("/api/rooms/ABCD/join", json={"name": "Вика"})
                    assert late.status_code == 409
                    assert late.json() == {
                        "detail": "Игра уже идёт. Новых игроков можно добавить только в лобби"
                    }

                    # После финала нельзя нажимать «Дальше».
                    host_ws.send_json({"type": "game.advance"})
                    assert host_ws.receive_json() == {
                        "type": "error",
                        "message": "Игра уже завершена",
                    }

                    # «Сыграть ещё раз» возвращает в лобби с теми же игроками.
                    host_ws.send_json({"type": "room.play_again"})
                    host_lobby = host_ws.receive_json()
                    p1_lobby = p1_ws.receive_json()
                    p2_lobby = p2_ws.receive_json()
                    for message in (host_lobby, p1_lobby, p2_lobby):
                        assert message["revision"] == 9
                        assert room(message)["phase"] == "lobby"
                        assert state(message)["game"] is None
                        assert [player["name"] for player in room(message)["players"]] == [
                            "Аня",
                            "Борис",
                        ]
                        assert state(message)["lobby"]["settings"] == {
                            "rounds": 2,
                            "question_seconds": 10,
                        }
                    assert "you" not in room(host_lobby)
                    assert room(p1_lobby)["you"] == {"id": "p1", "name": "Аня"}

                    third = client.post("/api/rooms/ABCD/join", json={"name": "Вика"})
                    assert third.status_code == 200
                    third_body = third.json()
                    assert third_body["player_id"] == "p3"
                    for ws in (host_ws, p1_ws, p2_ws):
                        update = ws.receive_json()
                        assert update["revision"] == 10
                        assert [player["name"] for player in room(update)["players"]] == [
                            "Аня",
                            "Борис",
                            "Вика",
                        ]

                    with client.websocket_connect(
                        f"/ws/play/ABCD?token={third_body['player_token']}"
                    ) as p3_ws:
                        p3_hello = p3_ws.receive_json()
                        assert p3_hello["revision"] == 10
                        assert room(p3_hello)["you"] == {"id": "p3", "name": "Вика"}

                        host_ws.send_json({"type": "room.start"})
                        for ws in (host_ws, p1_ws, p2_ws, p3_ws):
                            message = ws.receive_json()
                            assert message["revision"] == 11
                            view = game(message)
                            assert view["phase"] == "question"
                            assert view["round"] == 1
                            assert view["players_count"] == 3
                            assert view["answered_count"] == 0
                            assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(view)

                        host_ws.send_json({"type": "room.close"})
                        for ws in (host_ws, p1_ws, p2_ws, p3_ws):
                            assert ws.receive_json() == {"type": "closed"}

        closed = client.post("/api/rooms/ABCD/join", json={"name": "Гоша"})
        assert closed.status_code == 404
        assert closed.json() == {"detail": "Комната не найдена"}
