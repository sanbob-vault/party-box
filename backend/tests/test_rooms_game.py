from __future__ import annotations

import json
import random
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from backend.base.rooms import Connection, Player, RoomError
from tests.helpers import FakeConnection, make_manager, write_pack

FORBIDDEN_BEFORE_REVEAL = {"correct_index", "note", "counts", "was_correct", "leaderboard"}


def clear_messages(*fakes: FakeConnection) -> None:
    for fake in fakes:
        fake.messages.clear()


async def setup_room(
    tmp_path: Path,
    *,
    players: tuple[str, ...] = ("Аня", "Борис"),
    rounds: int = 2,
    seconds: int = 10,
    start: bool = True,
    payload: dict[str, Any] | None = None,
) -> SimpleNamespace:
    write_pack(tmp_path, payload=payload, count=4)
    manager, clock = make_manager(
        tmp_path,
        codes=["ABCD"],
        rng_factory=lambda: random.Random(7),
    )
    room = manager.create_room(
        "quiz", {"pack_id": "test", "rounds": rounds, "question_seconds": seconds}
    )

    joined: list[Player] = []
    for name in players:
        _, player = await manager.join("ABCD", name)
        joined.append(player)

    host_fake = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host_fake.send, host_fake.close)

    player_entries: list[SimpleNamespace] = []
    for player in joined:
        fake = FakeConnection()
        conn = await manager.connect_player("ABCD", player.token, fake.send, fake.close)
        player_entries.append(SimpleNamespace(player=player, fake=fake, conn=conn))

    if start:
        await manager.handle_host_message(host_conn, {"type": "room.start"}, clock.value)

    return SimpleNamespace(
        manager=manager,
        clock=clock,
        room=room,
        host_fake=host_fake,
        host_conn=host_conn,
        players=player_entries,
        all_fakes=[host_fake, *(entry.fake for entry in player_entries)],
    )


def view(message: dict[str, Any]) -> dict[str, Any]:
    """Снимок партии из состояния комнаты."""
    assert message["type"] == "state"
    payload = message["view"]["game"]
    assert payload is not None
    return payload


def lobby_view(message: dict[str, Any]) -> dict[str, Any]:
    """Состояние лобби: комната и данные игры для лобби."""
    assert message["type"] == "state"
    return message["view"]


async def test_start_requires_two_players_and_valid_phase(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, players=("Аня",), start=False)
    host = ctx.host_fake
    host.messages.clear()

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "enable"}, 100.0)
    assert host.errors() == ["Неизвестная команда"]

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "room.start"}, 100.0)
    assert host.errors()[-1] == "Для старта нужно минимум 2 игрока"
    assert ctx.room.game is None
    assert ctx.room.revision == 1

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 100.0)
    assert host.errors()[-1] == "Игра ещё не началась"
    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "room.play_again"}, 100.0)
    assert host.errors()[-1] == "Сыграть ещё раз можно только после окончания партии"

    await ctx.manager.handle_player_message(
        ctx.players[0].conn, {"type": "game.answer", "option": 0}, 100.0
    )
    assert ctx.players[0].fake.errors()[-1] == "Игра ещё не началась"
    assert ctx.room.revision == 1

    # Второй игрок приходит — старт становится возможным.
    await ctx.manager.join("ABCD", "Борис")
    second = FakeConnection()
    second_conn = await ctx.manager.connect_player(
        "ABCD", ctx.room.players[1].token, second.send, second.close
    )
    ctx.players.append(SimpleNamespace(player=ctx.room.players[1], fake=second, conn=second_conn))
    ctx.all_fakes.append(second)

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "room.start"}, ctx.clock.value)
    assert ctx.room.game is not None
    assert ctx.room.game.phase == "question"
    assert view(host.messages[-1])["phase"] == "question"
    assert view(host.messages[-1])["players_count"] == 2

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "room.start"}, ctx.clock.value)
    assert host.errors()[-1] == "Игра уже началась"


async def test_start_sends_question_views_without_secrets(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, rounds=2, seconds=10)
    assert ctx.room.game.phase == "question"

    host_view = view(ctx.host_fake.last_state())
    assert host_view == {
        "title": "Тестовый квиз",
        "phase": "question",
        "round": 1,
        "rounds_total": 2,
        "prompt": "Вопрос 1",
        "options": ["В1-А", "В1-Б", "В1-В", "В1-Г"],
        "remaining_ms": 10_000,
        "answered_count": 0,
        "players_count": 2,
    }
    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(host_view)

    for entry in ctx.players:
        player_view = view(entry.fake.last_state())
        assert player_view["phase"] == "question"
        assert player_view["your_answer"] is None
        assert player_view["prompt"] == "Вопрос 1"
        assert player_view["remaining_ms"] == 10_000
        assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(player_view)

    for fake in ctx.all_fakes:
        payload = json.dumps(fake.messages, ensure_ascii=False)
        assert "Пояснение" not in payload
        assert "Вопрос 2" not in payload
        assert "В2-А" not in payload


async def test_answers_lock_early_reveal_and_scores(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path)
    p1, p2 = ctx.players
    host = ctx.host_fake
    clear_messages(*ctx.all_fakes)
    revision_before = ctx.room.revision

    await ctx.manager.handle_player_message(
        p1.conn, {"type": "game.answer", "option": 0, "player_id": "p2"}, ctx.clock.value
    )
    assert host.last_state()["revision"] == revision_before + 1
    assert view(host.last_state())["answered_count"] == 1
    assert view(p1.fake.last_state())["your_answer"] == 0
    assert view(p2.fake.last_state())["your_answer"] is None
    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(view(host.last_state()))
    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(view(p2.fake.last_state()))
    assert "Пояснение 1" not in json.dumps(p2.fake.messages, ensure_ascii=False)

    # Повторный ответ и некорректные варианты отклоняются без рассылки.
    revision = ctx.room.revision
    p1_states = len(p1.fake.states())
    await ctx.manager.handle_player_message(
        p1.conn, {"type": "game.answer", "option": 1}, ctx.clock.value
    )
    await ctx.manager.handle_player_message(
        p2.conn, {"type": "game.answer", "option": 99}, ctx.clock.value
    )
    await ctx.manager.handle_player_message(
        p2.conn, {"type": "game.answer", "option": True}, ctx.clock.value
    )
    await ctx.manager.handle_player_message(p2.conn, {"type": "game.answer"}, ctx.clock.value)
    await ctx.manager.handle_player_message(p2.conn, {"type": "game.dance"}, ctx.clock.value)

    assert p1.fake.errors() == ["Ответ уже принят"]
    assert p2.fake.errors() == [
        "Некорректный вариант ответа",
        "Некорректный вариант ответа",
        "Некорректный вариант ответа",
        "Неизвестная команда",
    ]
    assert ctx.room.revision == revision
    assert len(p1.fake.states()) == p1_states

    # Второй игрок отвечает — все ответили, сразу вскрытие.
    await ctx.manager.handle_player_message(
        p2.conn, {"type": "game.answer", "option": 1}, ctx.clock.value
    )

    assert ctx.room.game.phase == "reveal"
    host_reveal = view(host.last_state())
    assert host_reveal["phase"] == "reveal"
    assert host_reveal["correct_index"] == 0
    assert host_reveal["note"] == "Пояснение 1"
    assert host_reveal["counts"] == [1, 1, 0, 0]
    assert host_reveal["remaining_ms"] == 5000
    assert host_reveal["leaderboard"] == [
        {"player_id": "p1", "name": "Аня", "score": 1},
        {"player_id": "p2", "name": "Борис", "score": 0},
    ]
    assert "your_answer" not in host_reveal

    p1_reveal = view(p1.fake.last_state())
    p2_reveal = view(p2.fake.last_state())
    assert p1_reveal["was_correct"] is True
    assert p1_reveal["your_answer"] == 0
    assert p1_reveal["your_score"] == 1
    assert p2_reveal["was_correct"] is False
    assert p2_reveal["your_answer"] == 1
    assert p2_reveal["your_score"] == 0
    assert p2_reveal["note"] == "Пояснение 1"
    assert set(host_reveal) == set(p1_reveal) - {"your_answer", "was_correct", "your_score"}
    assert "Вопрос 2" not in json.dumps(host.messages, ensure_ascii=False)
    assert "Вопрос 2" not in json.dumps(p1.fake.messages, ensure_ascii=False)


async def test_timers_advance_question_reveal_and_finish(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, rounds=2, seconds=10)
    p1, p2 = ctx.players
    host = ctx.host_fake
    assert ctx.clock.value == 100.0
    clear_messages(*ctx.all_fakes)

    await ctx.manager.handle_player_message(p1.conn, {"type": "game.answer", "option": 0}, 101.0)
    assert ctx.room.game.phase == "question"
    messages_after_answer = len(host.messages)

    await ctx.manager.tick(109.999)
    assert ctx.room.game.phase == "question"
    assert len(host.messages) == messages_after_answer

    await ctx.manager.tick(110.0)
    assert ctx.room.game.phase == "reveal"
    host_reveal = view(host.last_state())
    assert host_reveal["correct_index"] == 0
    assert host_reveal["counts"] == [1, 0, 0, 0]
    assert host_reveal["leaderboard"][0]["score"] == 1
    assert view(p2.fake.last_state())["was_correct"] is False
    assert view(p1.fake.last_state())["your_score"] == 1
    assert ctx.room.game is not None
    assert ctx.room.game.next_deadline == 115.0

    await ctx.manager.tick(114.999)
    assert ctx.room.game.phase == "reveal"
    await ctx.manager.tick(115.0)
    assert ctx.room.game.phase == "question"
    assert view(host.last_state())["round"] == 2
    assert view(host.last_state())["prompt"] == "Вопрос 2"
    assert view(host.last_state())["remaining_ms"] == 10_000

    await ctx.manager.tick(124.999)
    assert ctx.room.game.phase == "question"
    await ctx.manager.tick(125.0)
    assert ctx.room.game.phase == "reveal"
    assert view(host.last_state())["counts"] == [0, 0, 0, 0]
    await ctx.manager.tick(130.0)
    assert ctx.room.phase == "finished"
    assert view(host.last_state()) == {
        "title": "Тестовый квиз",
        "phase": "finished",
        "leaderboard": [
            {"player_id": "p1", "name": "Аня", "score": 1},
            {"player_id": "p2", "name": "Борис", "score": 0},
        ],
    }
    assert view(p1.fake.last_state())["your_score"] == 1
    await ctx.manager.tick(500.0)
    assert ctx.room.phase == "finished"


async def test_answer_after_deadline_is_rejected_even_before_timer_tick(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, rounds=2, seconds=10)
    p1, p2 = ctx.players
    host = ctx.host_fake
    await ctx.manager.handle_player_message(p1.conn, {"type": "game.answer", "option": 0}, 102.0)
    clear_messages(*ctx.all_fakes)

    await ctx.manager.handle_player_message(p2.conn, {"type": "game.answer", "option": 0}, 110.0)

    assert ctx.room.game.phase == "reveal"
    assert p2.fake.messages[0]["type"] == "state"
    assert view(p2.fake.messages[0])["phase"] == "reveal"
    assert p2.fake.errors() == ["Сейчас нельзя отвечать"]
    assert [view(message)["phase"] for message in host.messages] == ["reveal"]
    assert ctx.room.game is not None
    assert ctx.room.game.score("p1") == 1
    assert ctx.room.game.score("p2") == 0
    assert ctx.room.game.next_deadline == 115.0


async def test_host_advance_flow_and_play_again(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, rounds=2, seconds=10)
    p1, p2 = ctx.players
    host = ctx.host_fake
    clear_messages(*ctx.all_fakes)

    await ctx.manager.handle_player_message(p1.conn, {"type": "game.answer", "option": 0}, 101.0)
    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 102.0)
    assert ctx.room.game.phase == "reveal"
    assert view(host.last_state())["counts"] == [1, 0, 0, 0]
    assert view(p1.fake.last_state())["your_score"] == 1

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 103.0)
    assert ctx.room.game.phase == "question"
    assert view(host.last_state())["round"] == 2
    assert view(host.last_state())["remaining_ms"] == 10_000

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 104.0)
    assert ctx.room.game.phase == "reveal"
    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 105.0)
    assert ctx.room.phase == "finished"

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 106.0)
    assert host.errors()[-1] == "Игра уже завершена"
    await ctx.manager.handle_player_message(p2.conn, {"type": "game.answer", "option": 0}, 106.0)
    assert p2.fake.errors()[-1] == "Игра уже завершена"

    with pytest.raises(RoomError) as join_error:
        await ctx.manager.join("ABCD", "Вика")
    assert join_error.value.code == "game_in_progress"
    assert join_error.value.status == 409

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "room.play_again"}, 107.0)
    assert ctx.room.game is None
    assert ctx.room.phase == "lobby"
    lobby = lobby_view(host.last_state())
    assert lobby["room"]["phase"] == "lobby"
    assert lobby["game"] is None
    assert [player["name"] for player in lobby["room"]["players"]] == ["Аня", "Борис"]
    player_lobby = lobby_view(p1.fake.last_state())
    assert player_lobby["room"]["phase"] == "lobby"
    assert "your_score" not in json.dumps(player_lobby, ensure_ascii=False)

    _, vika = await ctx.manager.join("ABCD", "Вика")
    assert ctx.room.phase == "lobby"
    assert len(ctx.room.players) == 3
    assert vika.id == "p3"

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "room.start"}, 108.0)
    assert ctx.room.game.phase == "question"
    assert view(host.last_state())["players_count"] == 3
    assert ctx.room.game is not None
    assert [entry.score for entry in ctx.room.game.leaderboard()] == [0, 0, 0]


async def test_host_advance_at_deadline_does_not_skip_two_phases(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, rounds=2, seconds=10)
    clear_messages(*ctx.all_fakes)

    await ctx.manager.handle_host_message(ctx.host_conn, {"type": "game.advance"}, 110.0)

    assert ctx.room.game.phase == "reveal"
    assert ctx.room.game is not None
    assert ctx.room.game.current_index == 0
    assert ctx.room.game.next_deadline == 115.0
    assert view(ctx.host_fake.last_state())["phase"] == "reveal"


async def test_reconnect_mid_game_restores_answer_and_view(tmp_path: Path) -> None:
    ctx = await setup_room(tmp_path, rounds=2, seconds=10)
    p1, p2 = ctx.players
    host = ctx.host_fake
    ctx.clock.value = 102.0
    await ctx.manager.handle_player_message(p1.conn, {"type": "game.answer", "option": 0}, 102.0)
    ctx.manager.disconnect(p1.conn)

    new_p1 = FakeConnection()
    new_p1_conn = await ctx.manager.connect_player(
        "ABCD", p1.player.token, new_p1.send, new_p1.close
    )
    restored = view(new_p1.last_state())
    assert restored["phase"] == "question"
    assert restored["your_answer"] == 0
    assert restored["remaining_ms"] == 8000
    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(restored)

    new_host = FakeConnection()
    await ctx.manager.connect_host("ABCD", ctx.room.host_token, new_host.send, new_host.close)
    host_restored = view(new_host.last_state())
    assert host_restored["answered_count"] == 1
    assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(host_restored)

    ctx.clock.value = 103.0
    await ctx.manager.handle_player_message(p2.conn, {"type": "game.answer", "option": 1}, 103.0)
    assert ctx.room.game.phase == "reveal"
    assert view(new_p1.last_state())["was_correct"] is True
    assert view(new_p1.last_state())["your_score"] == 1
    assert view(new_host.last_state())["correct_index"] == 0
    assert view(host.last_state())["correct_index"] == 0
    assert new_p1_conn in ctx.room.connections

    with pytest.raises(RoomError) as late_join:
        await ctx.manager.join("ABCD", "Поздний")
    assert late_join.value.code == "game_in_progress"


async def test_outgoing_snapshots_do_not_leak_secrets(tmp_path: Path) -> None:
    payload = {
        "title": "Секретный квиз",
        "shuffle_questions": False,
        "shuffle_options": False,
        "questions": [
            {
                "prompt": "Первый вопрос",
                "options": ["А", "Б", "В", "Г"],
                "answer": "А",
                "note": "SECRET_NOTE_ONE",
            },
            {
                "prompt": "SECRET_FUTURE_PROMPT",
                "options": ["А", "Б", "В", "Г"],
                "answer": "Б",
                "note": "SECRET_NOTE_TWO",
            },
        ],
    }
    ctx = await setup_room(tmp_path, payload=payload, rounds=2)
    p1, p2 = ctx.players

    host_payloads = [
        snapshot
        for snapshot in (
            view(message) for message in ctx.host_fake.states() if message["view"]["game"]
        )
        if snapshot["phase"] == "question"
    ]
    player_payloads = [
        snapshot
        for snapshot in (view(message) for message in p1.fake.states() if message["view"]["game"])
        if snapshot["phase"] == "question"
    ]
    player_payloads += [
        snapshot
        for snapshot in (view(message) for message in p2.fake.states() if message["view"]["game"])
        if snapshot["phase"] == "question"
    ]
    assert host_payloads and player_payloads, "старт должен был разослать состояние"
    for snapshot in host_payloads:
        assert "your_answer" not in snapshot
        assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(snapshot)
    for snapshot in player_payloads:
        assert "your_answer" in snapshot
        assert FORBIDDEN_BEFORE_REVEAL.isdisjoint(snapshot)
    for fake in ctx.all_fakes:
        text = json.dumps(fake.messages, ensure_ascii=False)
        assert "SECRET_NOTE" not in text
        assert "SECRET_FUTURE_PROMPT" not in text

    clear_messages(*ctx.all_fakes)
    await ctx.manager.handle_player_message(p1.conn, {"type": "game.answer", "option": 0}, 101.0)
    for fake in ctx.all_fakes:
        text = json.dumps(fake.messages, ensure_ascii=False)
        assert "SECRET_NOTE" not in text
        assert "SECRET_FUTURE_PROMPT" not in text
        assert view(fake.last_state())["phase"] == "question"
    assert "your_answer" not in view(ctx.host_fake.last_state())
    assert view(p2.fake.last_state())["your_answer"] is None
    assert view(p1.fake.last_state())["your_answer"] == 0

    clear_messages(*ctx.all_fakes)
    await ctx.manager.handle_player_message(p2.conn, {"type": "game.answer", "option": 1}, 102.0)
    for fake in ctx.all_fakes:
        last = view(fake.last_state())
        assert last["phase"] == "reveal"
        assert last["note"] == "SECRET_NOTE_ONE"
        text = json.dumps(fake.messages, ensure_ascii=False)
        assert "SECRET_NOTE_TWO" not in text
        assert "SECRET_FUTURE_PROMPT" not in text
        assert "Второй" not in text


async def test_non_host_commands_are_ignored_when_room_removed(tmp_path: Path) -> None:
    write_pack(tmp_path)
    manager, clock = make_manager(tmp_path, codes=["ABCD"])
    room = manager.create_room("quiz", {"pack_id": "test"})
    host = FakeConnection()
    host_conn = await manager.connect_host("ABCD", room.host_token, host.send, host.close)

    closed = Connection(
        id=999,
        role="host",
        room_code="ABCD",
        player_id=None,
        send=FakeConnection().send,
        close=FakeConnection().close,
        closed=True,
    )
    await manager.handle_host_message(closed, {"type": "room.close"}, clock.value)
    assert manager.get_room("ABCD") is room

    await manager.handle_host_message(host_conn, {"type": "clear"}, clock.value)
    assert host.errors()[-1] == "Неизвестная команда"
    assert manager.get_room("ABCD") is room
