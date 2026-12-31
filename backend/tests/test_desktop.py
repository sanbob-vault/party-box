from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

import backend.main
from backend.desktop import (
    choose_materials_dir,
    pick_port,
    resource_root,
    seed_bundled_materials,
    select_lan_ips,
)


def test_select_lan_ips_filters_and_prefers_private() -> None:
    candidates = [
        "127.0.0.1",
        "169.254.10.20",
        "0.0.0.0",
        "8.8.8.8",
        "192.168.1.10",
        "192.168.1.10",
        "10.0.0.5",
        "not-an-ip",
    ]

    assert select_lan_ips(candidates) == ["192.168.1.10", "10.0.0.5", "8.8.8.8"]


def test_pick_port_returns_preferred_when_free() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]

    assert pick_port("127.0.0.1", free_port) == free_port


def test_pick_port_skips_busy_port() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as busy:
        busy.bind(("127.0.0.1", 0))
        busy.listen(1)
        busy_port = busy.getsockname()[1]

        chosen = pick_port("127.0.0.1", busy_port, attempts=20)

    assert chosen != busy_port
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", chosen))


def test_seed_bundled_materials_copies_without_overwrite(tmp_path: Path) -> None:
    bundled = tmp_path / "bundled" / "quiz"
    bundled.mkdir(parents=True)
    (bundled / "demo.json").write_text('{"title": "new"}', encoding="utf-8")
    (bundled / "extra.json").write_text('{"title": "extra"}', encoding="utf-8")

    materials_dir = tmp_path / "materials"
    quiz_dir = materials_dir / "quiz"
    quiz_dir.mkdir(parents=True)
    (quiz_dir / "demo.json").write_text('{"title": "custom"}', encoding="utf-8")

    copied = seed_bundled_materials(materials_dir, bundled.parent)

    assert [path.name for path in copied] == ["extra.json"]
    assert (quiz_dir / "demo.json").read_text(encoding="utf-8") == '{"title": "custom"}'
    assert (quiz_dir / "extra.json").read_text(encoding="utf-8") == '{"title": "extra"}'

    second_run = seed_bundled_materials(materials_dir, bundled.parent)
    assert second_run == []


def test_seed_bundled_materials_without_quiz_dir(tmp_path: Path) -> None:
    bundled = tmp_path / "bundled"
    bundled.mkdir()
    materials_dir = tmp_path / "materials"

    assert seed_bundled_materials(materials_dir, bundled) == []
    assert (materials_dir / "quiz").is_dir()


def test_choose_materials_dir_prefers_exe_dir(tmp_path: Path) -> None:
    exe_dir = tmp_path / "game"
    exe_dir.mkdir()

    chosen = choose_materials_dir(exe_dir, tmp_path / "local")

    assert chosen == exe_dir / "materials"
    assert chosen.is_dir()


def test_choose_materials_dir_falls_back_to_local_app_data(tmp_path: Path) -> None:
    exe_dir = tmp_path / "game"
    exe_dir.mkdir()
    (exe_dir / "materials").write_text("not a directory", encoding="utf-8")

    chosen = choose_materials_dir(exe_dir, tmp_path / "local")

    assert chosen == tmp_path / "local" / "PartyBox" / "materials"
    assert chosen.is_dir()


def test_resource_root_uses_meipass_when_frozen(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    assert resource_root() == tmp_path
    assert backend.main._resource_root() == tmp_path


def test_resource_root_in_dev_points_to_repo() -> None:
    expected = Path(__file__).resolve().parents[2]

    assert resource_root() == expected
    assert backend.main._resource_root() == expected
