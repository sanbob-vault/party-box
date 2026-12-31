from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.games.quiz.definition import QuizGameDefinition
from backend.main import create_app
from tests.helpers import write_pack


def make_client(tmp_path: Path, codes: list[str] | None = None) -> TestClient:
    code_iter = iter(codes) if codes is not None else None
    app = create_app(
        materials_dir=tmp_path,
        web_dist=tmp_path / "no-dist",
        start_timers=False,
        code_factory=(lambda: next(code_iter)) if code_iter is not None else None,
    )
    return TestClient(app)


def preconfigure(
    client: TestClient,
    code: str,
    settings: dict[str, object],
) -> None:
    manager = client.app.state.manager  # type: ignore[attr-defined]
    manager.configure_room(manager.get_room(code), "quiz", settings)


def test_games_endpoint_lists_registered_game(tmp_path: Path) -> None:
    with make_client(tmp_path) as client:
        response = client.get("/api/games")
        assert response.status_code == 200
        assert response.json() == {
            "games": [
                {
                    "id": "quiz",
                    "title": "Квиз",
                    "description": QuizGameDefinition.description,
                    "min_players": 2,
                }
            ]
        }


def test_rest_create_room_and_join(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms")
        assert created.status_code == 201
        body = created.json()
        assert body["code"] == "ABCD"
        assert body["host_token"]

        joined = client.post("/api/rooms/abcd/join", json={"name": "  Аня  "})
        assert joined.status_code == 200
        player = joined.json()
        assert player["player_id"] == "p1"
        assert player["player_token"]
        assert player["player_token"] != body["host_token"]

        duplicate = client.post("/api/rooms/ABCD/join", json={"name": "аня"})
        assert duplicate.status_code == 409
        assert duplicate.json() == {"detail": "Это имя уже занято"}

        missing_room = client.post("/api/rooms/NOPE/join", json={"name": "Боря"})
        assert missing_room.status_code == 404
        assert missing_room.json() == {"detail": "Комната не найдена"}

        for bad_name in ("", "   ", "x" * 25):
            invalid = client.post("/api/rooms/ABCD/join", json={"name": bad_name})
            assert invalid.status_code == 422
            assert "Имя" in invalid.json()["detail"]


def test_configure_validation_errors_are_readable(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms").json()
        with client.websocket_connect(f"/ws/host/ABCD?token={created['host_token']}") as ws:
            assert ws.receive_json()["type"] == "state"

            cases = [
                (
                    {"game_id": "quiz", "settings": {"pack_id": "nope"}},
                    "Набор не найден или содержит ошибки",
                ),
                (
                    {"game_id": "quiz", "settings": {"pack_id": "test", "rounds": 0}},
                    "Число раундов — от 1 до 4",
                ),
                (
                    {"game_id": "quiz", "settings": {"pack_id": "test", "question_seconds": 9}},
                    "Время на вопрос — от 10 до 60 секунд",
                ),
                (
                    {"game_id": "nope", "settings": {"pack_id": "test"}},
                    "Игра не найдена",
                ),
                ({"game_id": 42, "settings": {}}, "Некорректные данные запроса"),
                ({"settings": {}}, "Некорректные данные запроса"),
                (
                    {"game_id": "quiz", "settings": []},
                    "Некорректные данные запроса",
                ),
                (
                    {"game_id": "quiz", "settings": {"pack_id": 42}},
                    "Некорректные данные запроса",
                ),
                (
                    {"game_id": "quiz", "settings": {"pack_id": "test", "unknown": 1}},
                    "Некорректные данные запроса",
                ),
                (
                    {"game_id": "quiz", "settings": {"pack_id": "test", "rounds": "2"}},
                    "Число раундов должно быть целым числом",
                ),
                (
                    {"game_id": "quiz", "settings": {"pack_id": "test", "question_seconds": True}},
                    "Время на вопрос должно быть целым числом",
                ),
            ]
            for payload, message in cases:
                ws.send_json({"type": "room.configure", **payload})
                assert ws.receive_json() == {"type": "error", "message": message}

            ws.send_json(
                {
                    "type": "room.configure",
                    "game_id": "quiz",
                    "settings": {"pack_id": "test"},
                }
            )
            assert ws.receive_json()["view"]["lobby"]["title"] == "Тестовый квиз"

        extra_join = client.post("/api/rooms/ABCD/join", json={"name": "Аня", "admin": True})
        assert extra_join.status_code == 422
        assert extra_join.json() == {"detail": "Некорректные данные запроса"}

        malformed = client.post(
            "/api/rooms/ABCD/join",
            content="{broken",
            headers={"content-type": "application/json"},
        )
        assert malformed.status_code == 422
        assert malformed.json() == {"detail": "Некорректные данные запроса"}


def test_websocket_rejects_bad_tokens(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms").json()
        joined = client.post("/api/rooms/ABCD/join", json={"name": "Аня"}).json()

        urls = [
            "/ws/host/ABCD?token=wrong",
            "/ws/host/NOPE?token=" + created["host_token"],
            "/ws/play/ABCD?token=" + created["host_token"],
            "/ws/host/ABCD?token=" + joined["player_token"],
            "/ws/play/ABCD?token=wrong",
        ]
        for url in urls:
            with client.websocket_connect(url) as ws:
                message = ws.receive_json()
                assert message["type"] == "auth_error"
                assert "не найдена" in message["message"]
                with pytest.raises(WebSocketDisconnect) as closed:
                    ws.receive_json()
                assert closed.value.code == 4401

        # Комната после неудачных попыток жива.
        second = client.post("/api/rooms/ABCD/join", json={"name": "Боря"})
        assert second.status_code == 200


def test_websocket_lobby_flow_close_and_isolation(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms").json()
        preconfigure(client, "ABCD", {"pack_id": "test"})
        host_token = created["host_token"]

        with client.websocket_connect(f"/ws/host/ABCD?token={host_token}") as host_ws:
            hello = host_ws.receive_json()
            assert hello["type"] == "state"
            assert hello["revision"] == 0
            assert hello["view"]["room"]["phase"] == "lobby"
            assert hello["view"]["game"] is None
            assert hello["view"]["lobby"]["title"] == "Тестовый квиз"

            joined = client.post("/api/rooms/ABCD/join", json={"name": "Аня"}).json()
            update = host_ws.receive_json()
            assert update["type"] == "state"
            assert update["revision"] == 1
            assert update["view"]["room"]["players"] == [{"id": "p1", "name": "Аня"}]

            with client.websocket_connect(
                f"/ws/play/ABCD?token={joined['player_token']}"
            ) as player_ws:
                player_hello = player_ws.receive_json()
                assert player_hello["type"] == "state"
                assert player_hello["revision"] == 1
                assert player_hello["view"]["room"]["you"]["name"] == "Аня"

                # Игрок не может закрыть комнату.
                player_ws.send_json({"type": "room.close"})
                assert player_ws.receive_json() == {
                    "type": "error",
                    "message": "Неизвестная команда",
                }

                # Ведущий получает ошибку только на свои неизвестные команды.
                host_ws.send_json({"type": "dance"})
                assert host_ws.receive_json() == {
                    "type": "error",
                    "message": "Неизвестная команда",
                }

                # Закрытие комнаты ведущим уведомляет всех.
                host_ws.send_json({"type": "room.close"})
                assert host_ws.receive_json() == {"type": "closed"}
                assert player_ws.receive_json() == {"type": "closed"}

        after_close = client.post("/api/rooms/ABCD/join", json={"name": "Боря"})
        assert after_close.status_code == 404
        assert after_close.json() == {"detail": "Комната не найдена"}


def test_websocket_invalid_frames_return_errors(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms").json()
        with client.websocket_connect(f"/ws/host/ABCD?token={created['host_token']}") as ws:
            assert ws.receive_json()["type"] == "state"

            ws.send_text("not json")
            assert ws.receive_json() == {"type": "error", "message": "Некорректный JSON"}

            ws.send_text("[]")
            assert ws.receive_json() == {
                "type": "error",
                "message": "Ожидается JSON-объект",
            }

            ws.send_bytes(b"bytes")
            assert ws.receive_json() == {
                "type": "error",
                "message": "Ожидается JSON-сообщение",
            }

            ws.send_json({"type": "room.close"})
            assert ws.receive_json() == {"type": "closed"}


def test_host_reconnect_receives_current_state(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms").json()
        client.post("/api/rooms/ABCD/join", json={"name": "Аня"})
        token = created["host_token"]

        with client.websocket_connect(f"/ws/host/ABCD?token={token}") as first:
            assert first.receive_json()["revision"] == 1
        # После отключения комната жива, повторный вход отдаёт тот же снимок.
        with client.websocket_connect(f"/ws/host/ABCD?token={token}") as second:
            again = second.receive_json()
            assert again["type"] == "state"
            assert again["revision"] == 1
            assert [p["name"] for p in again["view"]["room"]["players"]] == ["Аня"]


def test_pages_and_missing_frontend_message(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path) as client:
        root = client.get("/", follow_redirects=False)
        assert root.status_code in (302, 307)
        assert root.headers["location"] == "/host"
        page = client.get("/host")
        assert page.status_code == 503
        assert "Интерфейс недоступен" in page.text
        assert client.get("/api/health").json() == {"status": "ok"}

    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "host.html").write_text("<h1>host page</h1>", encoding="utf-8")
    (dist / "play.html").write_text("<h1>play page</h1>", encoding="utf-8")
    app = create_app(materials_dir=tmp_path, web_dist=dist, start_timers=False)
    with TestClient(app) as client:
        assert client.get("/host").text == "<h1>host page</h1>"
        assert client.get("/play").text == "<h1>play page</h1>"
        assert client.get("/").url.path == "/host"


def test_rest_create_empty_room_and_configure_via_websocket(tmp_path: Path) -> None:
    write_pack(tmp_path)
    with make_client(tmp_path, codes=["ABCD"]) as client:
        created = client.post("/api/rooms")
        assert created.status_code == 201
        host_token = created.json()["host_token"]

        player = client.post("/api/rooms/ABCD/join", json={"name": "Аня"})
        assert player.status_code == 200

        with client.websocket_connect(f"/ws/host/ABCD?token={host_token}") as host_ws:
            hello = host_ws.receive_json()
            assert hello["view"]["room"] == {
                "code": "ABCD",
                "game_id": None,
                "phase": "lobby",
                "min_players": None,
                "players": [{"id": "p1", "name": "Аня"}],
            }
            assert hello["view"]["lobby"] is None

            host_ws.send_json(
                {
                    "type": "room.configure",
                    "game_id": "quiz",
                    "settings": {"pack_id": "test"},
                }
            )
            configured = host_ws.receive_json()
            assert configured["view"]["room"]["game_id"] == "quiz"
            assert configured["view"]["room"]["min_players"] == 2
            assert configured["view"]["lobby"]["title"] == "Тестовый квиз"

            host_ws.send_json({"type": "room.clear_game"})
            cleared = host_ws.receive_json()
            assert cleared["view"]["room"]["game_id"] is None
            assert cleared["view"]["lobby"] is None
            assert [p["name"] for p in cleared["view"]["room"]["players"]] == ["Аня"]
