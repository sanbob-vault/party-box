"""HTTP-API игры «Квиз»."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter

from backend.games.quiz.packs import load_catalog


def create_quiz_router(packs_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/games/quiz")

    @router.get("/packs")
    def packs() -> dict[str, list[dict[str, object]]]:
        catalog = load_catalog(packs_dir)
        return {
            "packs": [pack.summary() for pack in catalog.packs],
            "errors": [{"file": issue.file, "message": issue.message} for issue in catalog.issues],
        }

    return router
