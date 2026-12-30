"""Запуск сервера: python -m newyear."""

from __future__ import annotations

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser(description="Локальный квиз для вечеринки")
    parser.add_argument("--host", default="0.0.0.0", help="Адрес прослушивания")
    parser.add_argument("--port", type=int, default=8000, help="Порт")
    args = parser.parse_args()
    uvicorn.run("newyear.main:app", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
