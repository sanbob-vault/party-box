"""Точка входа FastAPI-приложения."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StrictStr

from backend.base.game import GameRegistry
from backend.base.rooms import Connection, RoomError, RoomManager
from backend.games.quiz.definition import QUIZ_GAME_ID, QuizGameDefinition
from backend.games.quiz.packs import load_catalog

logger = logging.getLogger(__name__)

TIMER_POLL_SECONDS = 0.05


class CreateRoomRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    game_id: StrictStr
    settings: dict[str, Any]


class JoinRoomRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StrictStr


_REPO_ROOT = Path(__file__).resolve().parents[3]


def _default_packs_dir() -> Path:
    configured = os.environ.get("MATERIALS_DIR")
    materials_dir = Path(configured) if configured else _REPO_ROOT / "materials"
    return materials_dir / "quiz"


def _default_web_dist() -> Path:
    configured = os.environ.get("FRONTEND_DIST") or os.environ.get("QUIZ_FRONTEND_DIST")
    if configured:
        return Path(configured)
    return _REPO_ROOT / "frontend" / "dist"


async def _timer_loop(manager: RoomManager) -> None:
    while True:
        try:
            await manager.tick(manager.now())
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Ошибка обработки таймеров комнат")
        await asyncio.sleep(TIMER_POLL_SECONDS)


def create_app(
    packs_dir: Path | str | None = None,
    *,
    web_dist: Path | str | None = None,
    start_timers: bool = True,
    clock: Callable[[], float] | None = None,
    code_factory: Callable[[], str] | None = None,
) -> FastAPI:
    resolved_packs_dir = Path(packs_dir) if packs_dir is not None else _default_packs_dir()
    resolved_web_dist = Path(web_dist) if web_dist is not None else _default_web_dist()
    registry = GameRegistry([QuizGameDefinition(resolved_packs_dir)])
    manager = RoomManager(
        registry,
        clock=clock or time.monotonic,
        code_factory=code_factory,
    )

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        timer_task: asyncio.Task[None] | None = None
        if start_timers:
            timer_task = asyncio.create_task(_timer_loop(manager))
        try:
            yield
        finally:
            if timer_task is not None:
                timer_task.cancel()
                with suppress(asyncio.CancelledError):
                    await timer_task

    app = FastAPI(title="Игры для компании", lifespan=lifespan)
    app.state.packs_dir = resolved_packs_dir
    app.state.web_dist = resolved_web_dist
    app.state.manager = manager
    app.state.games = registry

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": "Некорректные данные запроса"},
        )

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/games")
    async def games() -> dict[str, list[dict[str, object]]]:
        return {"games": registry.summaries()}

    @app.get(f"/api/games/{QUIZ_GAME_ID}/packs")
    async def quiz_packs() -> dict[str, list[dict[str, object]]]:
        catalog = load_catalog(app.state.packs_dir)
        return {
            "packs": [pack.summary() for pack in catalog.packs],
            "errors": [{"file": issue.file, "message": issue.message} for issue in catalog.issues],
        }

    @app.post("/api/rooms", status_code=201)
    async def create_room(payload: CreateRoomRequest) -> dict[str, str]:
        try:
            room = manager.create_room(payload.game_id, payload.settings)
        except RoomError as error:
            raise HTTPException(status_code=error.status, detail=error.message) from error
        return {"code": room.code, "host_token": room.host_token}

    @app.post("/api/rooms/{code}/join")
    async def join_room(code: str, payload: JoinRoomRequest) -> dict[str, str]:
        try:
            _, player = await manager.join(code, payload.name)
        except RoomError as error:
            raise HTTPException(status_code=error.status, detail=error.message) from error
        return {"player_id": player.id, "player_token": player.token}

    async def _send_ws(websocket: WebSocket, payload: dict[str, Any]) -> None:
        with suppress(Exception):
            await websocket.send_json(payload)

    async def _serve_websocket(
        websocket: WebSocket,
        *,
        role: str,
        code: str,
        token: str,
        connect: Callable[[str, str, Any, Any], Awaitable[Connection]],
    ) -> None:
        await websocket.accept()
        try:
            connection = await connect(
                code,
                token,
                websocket.send_json,
                websocket.close,
            )
        except RoomError as error:
            await _send_ws(websocket, {"type": "auth_error", "message": error.message})
            with suppress(Exception):
                await websocket.close(code=4401)
            return

        handler = manager.handle_host_message if role == "host" else manager.handle_player_message
        try:
            while not connection.closed:
                message = await websocket.receive()
                if message["type"] == "websocket.disconnect":
                    break
                text = message.get("text")
                if text is None:
                    await _send_ws(
                        websocket,
                        {"type": "error", "message": "Ожидается JSON-сообщение"},
                    )
                    continue
                try:
                    payload = json.loads(text)
                except json.JSONDecodeError:
                    await _send_ws(websocket, {"type": "error", "message": "Некорректный JSON"})
                    continue
                if not isinstance(payload, dict):
                    await _send_ws(
                        websocket,
                        {"type": "error", "message": "Ожидается JSON-объект"},
                    )
                    continue
                await handler(connection, payload, manager.now())
        except WebSocketDisconnect:
            pass
        finally:
            manager.disconnect(connection)
            if not connection.closed:
                with suppress(Exception):
                    await websocket.close()

    @app.websocket("/ws/host/{code}")
    async def ws_host(websocket: WebSocket, code: str, token: str = "") -> None:
        await _serve_websocket(
            websocket,
            role="host",
            code=code,
            token=token,
            connect=manager.connect_host,
        )

    @app.websocket("/ws/play/{code}")
    async def ws_player(websocket: WebSocket, code: str, token: str = "") -> None:
        await _serve_websocket(
            websocket,
            role="player",
            code=code,
            token=token,
            connect=manager.connect_player,
        )

    def _page(filename: str) -> Response:
        file_path = app.state.web_dist / filename
        if not file_path.is_file():
            return HTMLResponse(
                "<!doctype html><html lang='ru'><meta charset='utf-8'>"
                "<title>Игры для компании</title>"
                "<body><h1>Фронтенд ещё не собран</h1>"
                "<p>Выполните <code>npm run build</code> в папке <code>frontend</code> "
                "и перезапустите сервер.</p></body></html>",
                status_code=503,
            )
        return FileResponse(file_path)

    @app.get("/")
    async def index() -> RedirectResponse:
        return RedirectResponse(url="/host")

    @app.get("/host")
    async def host_page() -> Response:
        return _page("host.html")

    @app.get("/play")
    async def play_page() -> Response:
        return _page("play.html")

    assets_dir = app.state.web_dist / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    return app


app = create_app()
