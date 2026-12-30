"""Точка входа FastAPI-приложения."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI

from newyear.packs import load_catalog


def _default_packs_dir() -> Path:
    configured = os.environ.get("NEWYEAR_PACKS_DIR")
    if configured:
        return Path(configured)
    return Path.cwd() / "packs"


def create_app(packs_dir: Path | str | None = None) -> FastAPI:
    app = FastAPI(title="Новогодний квиз")
    app.state.packs_dir = Path(packs_dir) if packs_dir is not None else _default_packs_dir()

    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/packs")
    async def packs() -> dict[str, list[dict[str, object]]]:
        catalog = load_catalog(app.state.packs_dir)
        return {
            "packs": [pack.summary() for pack in catalog.packs],
            "errors": [{"file": issue.file, "message": issue.message} for issue in catalog.issues],
        }

    return app


app = create_app()
