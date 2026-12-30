from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from newyear.main import create_app
from tests.helpers import write_pack

FORBIDDEN_BEFORE_REVEAL = {"correct_index", "note", "counts", "was_correct", "leaderboard"}


def make_client(tmp_path: Path, codes: list[str]) -> TestClient:
    code_iter = iter(codes)
    app = create_app(
        packs_dir=tmp_path,
        web_dist=tmp_path / "no-dist",
        start_timers=False,
        code_factory=lambda: next(code_iter),
    )
    return TestClient(app)


def assert_no_secrets(message: dict[str, Any], *, allow_note: bool = False) -> None:
    view = message["view"]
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
        created = client.post(
            "/api/rooms",
            json={"pack_id": "test", "rounds": 2, "question_seconds": 10},
        )
        assert created.status_code == 201
        host_token = created.json()["host_token"]

        first = client.post("/api/rooms/ABCD/join", json={"name": "Аня"}).json()
        second = client.post("/api/rooms/ABCD/join", json={"name": "Борис"}).json()
        assert first["player_id"] == "p1"
        assert second["player_id"] == "p2"

        with client.websocket_connect(f"/ws/host/ABCD?token={host_token}") as host_ws:
            hello = host_ws.receive_json()
            assert hello["type"] == "state"
            assert hello["revision"] == 2
            assert hello["view"]["phase"] == "lobby"
            assert [player["name"] for player in hello["view"]["players"]] == [
                "Аня",
                "Борис",
            ]

            with client.websocket_connect(f"/ws/play/ABCD?token={first['player_token']}") as p1_old:
                p1_hello = p1_old.receive_json()
                assert p1_hello["revision"] == 2
                assert p1_hello["view"]["you"] == {"id": "p1", "name": "Аня"}

                host_ws.send_json({"type": "start"})
                host_question = host_ws.receive_json()
                p1_question = p1_old.receive_json()
                for message in (host_question, p1_question):
                    assert message["type"] == "state"
                    assert message["revision"] == 3
                    assert_no_secrets(message)
                    assert message["view"]["round"] == 1
                    assert message["view"]["rounds_total"] == 2
                    assert message["view"]["prompt"] == "Вопрос 1"
                    assert 0 < message["view"]["remaining_ms"] <= 10_000
                assert "your_answer" not in host_question["view"]
                assert p1_question["view"]["your_answer"] is None

                p1_old.send_json({"type": "answer", "option": 0})
                host_after = host_ws.receive_json()
                p1_after = p1_old.receive_json()
                assert host_after["revision"] == 4
                assert host_after["view"]["phase"] == "question"
                assert host_after["view"]["answered_count"] == 1
                assert host_after["view"]["players_count"] == 2
                assert p1_after["view"]["your_answer"] == 0
                assert "your_answer" not in host_after["view"]
                for message in (host_after, p1_after):
                    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(message["view"])
                    text = json.dumps(message, ensure_ascii=False)
                    assert "Пояснение 1" not in text
                    assert "Вопрос 2" not in text
                    assert "В2-" not in text

            # Игрок перезагружает страницу и возвращается по тому же токену.
            with client.websocket_connect(f"/ws/play/ABCD?token={first['player_token']}") as p1_ws:
                restored = p1_ws.receive_json()
                assert restored["revision"] == 4
                assert restored["view"]["phase"] == "question"
                assert restored["view"]["your_answer"] == 0

                p1_ws.send_json({"type": "answer", "option": 1})
                assert p1_ws.receive_json() == {
                    "type": "error",
                    "message": "Ответ уже принят",
                }

                # Игрок не может управлять игрой.
                p1_ws.send_json({"type": "advance"})
                assert p1_ws.receive_json() == {
                    "type": "error",
                    "message": "Неизвестная команда",
                }

                with client.websocket_connect(
                    f"/ws/play/ABCD?token={second['player_token']}"
                ) as p2_ws:
                    p2_hello = p2_ws.receive_json()
                    assert p2_hello["revision"] == 4
                    assert p2_hello["view"]["your_answer"] is None
                    assert "your_answer" not in host_after["view"]

                    # Второй игрок отвечает неверно — все ответили, вскрытие.
                    p2_ws.send_json({"type": "answer", "option": 1})
                    host_reveal = host_ws.receive_json()
                    p1_reveal = p1_ws.receive_json()
                    p2_reveal = p2_ws.receive_json()
                    for message in (host_reveal, p1_reveal, p2_reveal):
                        assert message["revision"] == 5
                        view = message["view"]
                        assert view["phase"] == "reveal"
                        assert view["correct_index"] == 0
                        assert view["note"] == "Пояснение 1"
                        assert view["counts"] == [1, 1, 0, 0]
                        assert view["leaderboard"] == [
                            {"player_id": "p1", "name": "Аня", "score": 1},
                            {"player_id": "p2", "name": "Борис", "score": 0},
                        ]
                        assert "Вопрос 2" not in json.dumps(message, ensure_ascii=False)
                    assert "your_answer" not in host_reveal["view"]
                    assert p1_reveal["view"]["was_correct"] is True
                    assert p1_reveal["view"]["your_score"] == 1
                    assert p2_reveal["view"]["was_correct"] is False
                    assert p2_reveal["view"]["your_answer"] == 1
                    assert p2_reveal["view"]["your_score"] == 0

                    host_ws.send_json({"type": "advance"})
                    host_q2 = host_ws.receive_json()
                    p1_q2 = p1_ws.receive_json()
                    p2_q2 = p2_ws.receive_json()
                    for message in (host_q2, p1_q2, p2_q2):
                        assert message["revision"] == 6
                        view = message["view"]
                        assert view["phase"] == "question"
                        assert view["round"] == 2
                        assert view["prompt"] == "Вопрос 2"
                        assert view["remaining_ms"] == 10_000
                        assert view["answered_count"] == 0
                        assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(view)
                    for player_question in (p1_q2, p2_q2):
                        assert player_question["view"]["your_answer"] is None
                    assert "your_answer" not in host_q2["view"]

                    # Ведущий пропускает вопрос без ответов.
                    host_ws.send_json({"type": "advance"})
                    host_r2 = host_ws.receive_json()
                    p1_r2 = p1_ws.receive_json()
                    p2_r2 = p2_ws.receive_json()
                    for message in (host_r2, p1_r2, p2_r2):
                        assert message["revision"] == 7
                        assert message["view"]["phase"] == "reveal"
                        assert message["view"]["counts"] == [0, 0, 0, 0]
                        assert message["view"]["note"] == "Пояснение 2"
                    assert p1_r2["view"]["your_score"] == 1
                    assert p2_r2["view"]["your_score"] == 0

                    host_ws.send_json({"type": "advance"})
                    host_fin = host_ws.receive_json()
                    p1_fin = p1_ws.receive_json()
                    p2_fin = p2_ws.receive_json()
                    expected_board = [
                        {"player_id": "p1", "name": "Аня", "score": 1},
                        {"player_id": "p2", "name": "Борис", "score": 0},
                    ]
                    for message in (host_fin, p1_fin, p2_fin):
                        assert message["revision"] == 8
                        assert message["view"]["phase"] == "finished"
                        assert message["view"]["leaderboard"] == expected_board
                    assert "your_score" not in host_fin["view"]
                    assert p1_fin["view"]["your_score"] == 1
                    assert p2_fin["view"]["your_score"] == 0

                    # Вход нового игрока посреди партии отклоняется.
                    late = client.post("/api/rooms/ABCD/join", json={"name": "Вика"})
                    assert late.status_code == 409
                    assert late.json() == {
                        "detail": "Игра уже идёт. Новых игроков можно добавить только в лобби"
                    }

                    # После финала нельзя нажимать «Дальше».
                    host_ws.send_json({"type": "advance"})
                    assert host_ws.receive_json() == {
                        "type": "error",
                        "message": "Игра уже завершена",
                    }

                    # «Сыграть ещё раз» возвращает в лобби с теми же игроками.
                    host_ws.send_json({"type": "play_again"})
                    host_lobby = host_ws.receive_json()
                    p1_lobby = p1_ws.receive_json()
                    p2_lobby = p2_ws.receive_json()
                    for message in (host_lobby, p1_lobby, p2_lobby):
                        assert message["revision"] == 9
                        view = message["view"]
                        assert view["phase"] == "lobby"
                        assert [player["name"] for player in view["players"]] == [
                            "Аня",
                            "Борис",
                        ]
                        assert "leaderboard" not in view
                        assert "your_score" not in view
                    assert "you" not in host_lobby["view"]
                    assert p1_lobby["view"]["you"] == {"id": "p1", "name": "Аня"}

                    third = client.post("/api/rooms/ABCD/join", json={"name": "Вика"})
                    assert third.status_code == 200
                    third_body = third.json()
                    assert third_body["player_id"] == "p3"
                    for ws in (host_ws, p1_ws, p2_ws):
                        update = ws.receive_json()
                        assert update["revision"] == 10
                        assert [player["name"] for player in update["view"]["players"]] == [
                            "Аня",
                            "Борис",
                            "Вика",
                        ]

                    with client.websocket_connect(
                        f"/ws/play/ABCD?token={third_body['player_token']}"
                    ) as p3_ws:
                        p3_hello = p3_ws.receive_json()
                        assert p3_hello["revision"] == 10
                        assert p3_hello["view"]["you"] == {"id": "p3", "name": "Вика"}

                        host_ws.send_json({"type": "start"})
                        for ws in (host_ws, p1_ws, p2_ws, p3_ws):
                            message = ws.receive_json()
                            assert message["revision"] == 11
                            view = message["view"]
                            assert view["phase"] == "question"
                            assert view["round"] == 1
                            assert view["players_count"] == 3
                            assert view["answered_count"] == 0
                            assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(view)

                        host_ws.send_json({"type": "close"})
                        for ws in (host_ws, p1_ws, p2_ws, p3_ws):
                            assert ws.receive_json() == {"type": "closed"}

        closed = client.post("/api/rooms/ABCD/join", json={"name": "Гоша"})
        assert closed.status_code == 404
        assert closed.json() == {"detail": "Комната не найдена"}
