# -*- mode: python ; coding: utf-8 -*-
"""Сборка одного файла PartyBox (PyInstaller): exe + фронтенд + демо-набор."""

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

repo_root = Path(SPECPATH).resolve().parent
frontend_dist = repo_root / "frontend" / "dist"
demo_pack = repo_root / "materials" / "quiz" / "demo.json"

if not frontend_dist.is_dir():
    raise SystemExit("Нет frontend/dist — сначала выполните: npm --prefix frontend run build")
if not demo_pack.is_file():
    raise SystemExit(f"Не найден демо-набор: {demo_pack}")

datas = [
    (str(frontend_dist), "frontend/dist"),
    (str(demo_pack), "materials/quiz"),
]

# uvicorn подключает протоколы, WebSocket-реализации и lifespan динамически.
hiddenimports = collect_submodules("uvicorn")

a = Analysis(
    [str(repo_root / "backend" / "src" / "backend" / "desktop.py")],
    pathex=[str(repo_root / "backend" / "src")],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["uvloop"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="PartyBox",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
