"""Запуск настольной версии игры: PartyBox.exe или `uv run backend`.

Лаунчер сам выбирает папку материалов рядом с exe (или в LOCALAPPDATA),
копирует встроенный демо-набор, печатает адреса для ведущего и телефонов
и открывает браузер, когда сервер готов принимать запросы.
"""

from __future__ import annotations

import argparse
import ipaddress
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.request
import webbrowser
from collections.abc import Iterable
from pathlib import Path

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8000
PORT_ATTEMPTS = 100
HEALTH_TIMEOUT_SECONDS = 30.0
HEALTH_POLL_SECONDS = 0.1


class LauncherError(RuntimeError):
    """Понятная пользователю ошибка запуска."""


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def executable_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def resource_root() -> Path:
    if is_frozen():
        bundled = getattr(sys, "_MEIPASS", None)
        return Path(bundled) if bundled else Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[3]


def default_local_app_data() -> Path:
    configured = os.environ.get("LOCALAPPDATA")
    if configured:
        return Path(configured)
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg)
    return Path.home() / ".local" / "share"


def _ensure_writable_dir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    fd, probe = tempfile.mkstemp(prefix=".partybox-", dir=path)
    os.close(fd)
    Path(probe).unlink(missing_ok=True)


def choose_materials_dir(exe_dir: Path, local_app_data: Path | None = None) -> Path:
    preferred = exe_dir / "materials"
    try:
        _ensure_writable_dir(preferred)
        return preferred
    except OSError:
        pass
    root = local_app_data if local_app_data is not None else default_local_app_data()
    fallback = root / "PartyBox" / "materials"
    try:
        _ensure_writable_dir(fallback)
    except OSError as exc:
        raise LauncherError(f"Не удалось создать папку для материалов: {fallback}") from exc
    return fallback


def seed_bundled_materials(materials_dir: Path, bundled_dir: Path | None = None) -> list[Path]:
    source = (bundled_dir if bundled_dir is not None else resource_root() / "materials") / "quiz"
    destination = materials_dir / "quiz"
    destination.mkdir(parents=True, exist_ok=True)
    if not source.is_dir():
        return []
    copied: list[Path] = []
    for src in sorted(source.glob("*.json")):
        target = destination / src.name
        if target.exists():
            continue
        shutil.copyfile(src, target)
        copied.append(target)
    return copied


def _ipv4_candidates() -> list[str]:
    found: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            found.append(str(probe.getsockname()[0]))
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            found.append(str(info[4][0]))
    except OSError:
        pass
    return found


def select_lan_ips(candidates: Iterable[str]) -> list[str]:
    valid: list[ipaddress.IPv4Address] = []
    seen: set[str] = set()
    for raw in candidates:
        try:
            address = ipaddress.IPv4Address(raw)
        except ValueError:
            continue
        if (
            address.is_loopback
            or address.is_link_local
            or address.is_unspecified
            or address.is_multicast
        ):
            continue
        text = str(address)
        if text in seen:
            continue
        seen.add(text)
        valid.append(address)
    valid.sort(key=lambda address: 0 if address.is_private else 1)
    return [str(address) for address in valid]


def detect_lan_ips() -> list[str]:
    return select_lan_ips(_ipv4_candidates())


def pick_port(host: str, preferred: int, attempts: int = PORT_ATTEMPTS) -> int:
    for port in range(preferred, min(preferred + attempts, 65536)):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.bind((host, port))
        except OSError:
            continue
        return port
    raise LauncherError(f"Не удалось найти свободный порт, начиная с {preferred}")


def wait_for_health(port: int, timeout: float = HEALTH_TIMEOUT_SECONDS) -> bool:
    url = f"http://127.0.0.1:{port}/api/health"
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return True
        except OSError:
            pass
        time.sleep(HEALTH_POLL_SECONDS)
    return False


def _open_browser_when_ready(port: int, url: str) -> None:
    def worker() -> None:
        if not wait_for_health(port):
            return
        try:
            webbrowser.open(url)
        except Exception:
            pass

    threading.Thread(target=worker, daemon=True, name="partybox-browser").start()


def configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(errors="replace", line_buffering=True)
        except (ValueError, OSError):
            pass


def print_banner(port: int, lan_ips: list[str], materials_dir: Path) -> None:
    print()
    print("Игры для компании запущены.")
    if lan_ips:
        primary = lan_ips[0]
        print(f"Ведущий (этот компьютер): http://{primary}:{port}/host")
        print(f"Телефоны (та же Wi-Fi):   http://{primary}:{port}/play")
        for extra in lan_ips[1:]:
            print(f"Другой адрес:             http://{extra}:{port}/host")
    else:
        print(f"Ведущий (этот компьютер): http://127.0.0.1:{port}/host")
        print("Адрес в локальной сети не определён — проверьте подключение к Wi-Fi.")
    print(f"Вопросы: {materials_dir / 'quiz'}")
    print("Окно не закрывайте — закроете, игра остановится.")
    print()


def _port_number(value: str) -> int:
    try:
        port = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("порт должен быть числом") from exc
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("порт должен быть от 1 до 65535")
    return port


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="PartyBox",
        description="Локальные игры для компании: компьютер как табло, телефоны как пульты",
    )
    parser.add_argument("--port", type=_port_number, default=None, help="Порт (по умолчанию 8000)")
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Не открывать браузер автоматически",
    )
    return parser


def _report_failure(message: str, *, pause: bool) -> None:
    print(f"\nОшибка: {message}", file=sys.stderr)
    if pause and sys.stdin is not None and sys.stdin.isatty():
        try:
            input("Нажмите Enter, чтобы закрыть окно...")
        except (EOFError, KeyboardInterrupt):
            pass


def _run(args: argparse.Namespace) -> int:
    configure_console()
    materials_dir = choose_materials_dir(executable_dir())
    seeded = seed_bundled_materials(materials_dir)
    web_dist = resource_root() / "frontend" / "dist"
    port = args.port if args.port is not None else pick_port(DEFAULT_HOST, DEFAULT_PORT)
    lan_ips = detect_lan_ips()
    primary = lan_ips[0] if lan_ips else "127.0.0.1"

    os.environ["MATERIALS_DIR"] = str(materials_dir)
    os.environ["FRONTEND_DIST"] = str(web_dist)

    print_banner(port, lan_ips, materials_dir)
    if seeded:
        names = ", ".join(path.name for path in seeded)
        print(f"Встроенные наборы скопированы в {materials_dir / 'quiz'}: {names}")
        print()

    if not args.no_browser:
        _open_browser_when_ready(port, f"http://{primary}:{port}/host")

    import uvicorn

    from backend.main import create_app

    app = create_app(materials_dir, web_dist=web_dist)
    uvicorn.run(app, host=DEFAULT_HOST, port=port, log_level="warning")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return _run(args)
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
        return 0
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        if code == 0:
            return 0
        _report_failure("Сервер не смог запуститься.", pause=not args.no_browser)
        return code or 1
    except Exception as exc:
        _report_failure(str(exc) or exc.__class__.__name__, pause=not args.no_browser)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
