from __future__ import annotations

import json
import random

import pytest

from backend.base.game import GameError
from backend.base.game import Participant as Player
from backend.games.quiz.game import (
    QuizGame,
    build_rounds,
    default_rounds,
    validate_settings,
)
from backend.games.quiz.packs import Question, QuizPack

PLAYERS = (Player("p1", "Аня"), Player("p2", "Боря"), Player("p3", "Вика"))


def make_pack(
    count: int = 4, *, shuffle_questions: bool = False, shuffle_options: bool = False
) -> QuizPack:
    questions = tuple(
        Question(
            prompt=f"Вопрос {number}",
            options=(f"В{number}-А", f"В{number}-Б", f"В{number}-В", f"В{number}-Г"),
            correct_index=(number - 1) % 4,
            note=f"Пояснение {number}",
        )
        for number in range(1, count + 1)
    )
    return QuizPack(
        id="test",
        title="Тестовый квиз",
        questions=questions,
        shuffle_questions=shuffle_questions,
        shuffle_options=shuffle_options,
    )


def start_game(
    *,
    count: int = 4,
    rounds: int = 2,
    seconds: int = 20,
    players: tuple[Player, ...] = PLAYERS[:2],
    shuffle_questions: bool = False,
    shuffle_options: bool = False,
    now: float = 0.0,
    seed: int = 1,
) -> QuizGame:
    pack = make_pack(count, shuffle_questions=shuffle_questions, shuffle_options=shuffle_options)
    return QuizGame.start(
        pack,
        rounds=rounds,
        question_seconds=seconds,
        players=players,
        rng=random.Random(seed),
        now=now,
    )


def test_default_rounds_is_capped_by_pack_size() -> None:
    assert default_rounds(make_pack(3)) == 3
    assert default_rounds(make_pack(20)) == 8


@pytest.mark.parametrize("rounds", [0, -1, 5, True, 1.5, "2"])
def test_validate_settings_rejects_bad_rounds(rounds: object) -> None:
    with pytest.raises(GameError) as error:
        validate_settings(make_pack(4), rounds, 20)  # type: ignore[arg-type]

    assert error.value.code == "invalid_rounds"


@pytest.mark.parametrize("seconds", [9, 61, 0, -5, True, 20.5, "20"])
def test_validate_settings_rejects_bad_seconds(seconds: object) -> None:
    with pytest.raises(GameError) as error:
        validate_settings(make_pack(4), 2, seconds)  # type: ignore[arg-type]

    assert error.value.code == "invalid_seconds"


@pytest.mark.parametrize(("rounds", "seconds"), [(1, 10), (4, 60), (2, 20)])
def test_validate_settings_accepts_boundaries(rounds: int, seconds: int) -> None:
    validate_settings(make_pack(4), rounds, seconds)


def test_start_requires_at_least_two_players() -> None:
    pack = make_pack()

    with pytest.raises(GameError) as error:
        QuizGame.start(pack, 2, 20, [Player("p1", "Аня")], random.Random(1), 0.0)

    assert error.value.code == "not_enough_players"


def test_start_requires_unique_player_ids() -> None:
    pack = make_pack()

    with pytest.raises(GameError) as error:
        QuizGame.start(
            pack,
            2,
            20,
            [Player("p1", "Аня"), Player("p1", "Боря")],
            random.Random(1),
            0.0,
        )

    assert error.value.code == "duplicate_player"


def test_build_rounds_respects_flags() -> None:
    pack = make_pack(4)

    ordered = build_rounds(pack, 2, random.Random(1))
    assert [item.prompt for item in ordered] == ["Вопрос 1", "Вопрос 2"]
    for original, prepared in zip(pack.questions[:2], ordered, strict=True):
        assert prepared.options == original.options
        assert prepared.correct_index == original.correct_index

    shuffled_pack = make_pack(20, shuffle_questions=True, shuffle_options=True)
    shuffled = build_rounds(shuffled_pack, 20, random.Random(5))
    assert sorted(item.prompt for item in shuffled) == sorted(
        question.prompt for question in shuffled_pack.questions
    )
    by_prompt = {question.prompt: question for question in shuffled_pack.questions}
    reordered = 0
    for prepared in shuffled:
        original = by_prompt[prepared.prompt]
        assert set(prepared.options) == set(original.options)
        assert prepared.options[prepared.correct_index] == original.options[original.correct_index]
        if prepared.options != original.options:
            reordered += 1
    assert reordered > 0

    partial = build_rounds(make_pack(20, shuffle_questions=True), 5, random.Random(5))
    assert len(partial) == 5
    assert len({item.prompt for item in partial}) == 5


def test_start_state_and_countdown() -> None:
    game = start_game(now=100.0, seconds=20, rounds=2)

    assert game.phase == "question"
    assert game.current_index == 0
    assert game.next_deadline == 120.0
    assert game.remaining_ms(100.0) == 20_000
    assert game.remaining_ms(119.001) == 999
    assert game.remaining_ms(500.0) == 0
    assert game.answers == {}
    assert [entry.score for entry in game.leaderboard()] == [0, 0]


def test_timer_moves_question_to_reveal_and_awards_points() -> None:
    game = start_game(players=PLAYERS, seconds=20, now=0.0)

    game.submit_answer("p1", 0, now=1.0)  # Вопрос 1: правильный вариант 0
    game.submit_answer("p2", 1, now=2.0)
    assert game.phase == "question"
    assert game.sync(19.999) is False

    assert game.sync(20.0) is True
    assert game.phase == "reveal"
    assert game.next_deadline == 25.0
    assert game.score("p1") == 1
    assert game.score("p2") == 0


def test_all_answers_reveal_immediately_and_advance_reveal() -> None:
    game = start_game(rounds=2, seconds=20, now=0.0)

    game.submit_answer("p1", 0, now=2.0)
    game.submit_answer("p2", 0, now=3.0)

    assert game.phase == "reveal"
    assert game.next_deadline == 8.0
    assert game.score("p1") == 1
    assert game.score("p2") == 1

    game.advance(now=4.0)

    assert game.phase == "question"
    assert game.current_index == 1
    assert game.next_deadline == 24.0
    assert game.answers == {}
    assert [entry.score for entry in game.leaderboard()] == [1, 1]


def test_unanswered_players_get_no_points_and_cannot_answer_after_deadline() -> None:
    game = start_game(seconds=10, now=0.0)
    game.submit_answer("p1", 0, now=3.0)

    with pytest.raises(GameError) as error:
        game.submit_answer("p2", 0, now=10.0)

    assert error.value.code == "not_accepting"
    assert game.phase == "reveal"
    assert game.answers == {"p1": 0}
    assert game.score("p1") == 1
    assert game.score("p2") == 0


def test_last_answer_at_exact_deadline_is_rejected() -> None:
    game = start_game(seconds=10, now=0.0)
    game.submit_answer("p1", 0, now=9.999)

    with pytest.raises(GameError) as error:
        game.submit_answer("p2", 0, now=10.0)

    assert error.value.code == "not_accepting"
    assert game.phase == "reveal"


def test_duplicate_and_invalid_answers_are_rejected() -> None:
    game = start_game(rounds=2, now=0.0)

    with pytest.raises(GameError) as error:
        game.submit_answer("p1", 0, now=1.0)
        game.submit_answer("p1", 1, now=2.0)
    assert error.value.code == "already_answered"

    for option in (-1, 4, True, "0", 1.0):
        with pytest.raises(GameError) as option_error:
            game.submit_answer("p2", option, now=2.0)  # type: ignore[arg-type]
        assert option_error.value.code == "invalid_option"

    with pytest.raises(GameError) as unknown_error:
        game.submit_answer("nobody", 0, now=2.0)
    assert unknown_error.value.code == "unknown_player"


def test_answer_after_finish_is_rejected() -> None:
    game = start_game(rounds=1, seconds=10, now=0.0)
    game.advance(now=1.0)
    game.advance(now=2.0)

    assert game.phase == "finished"

    with pytest.raises(GameError) as error:
        game.submit_answer("p1", 0, now=3.0)

    assert error.value.code == "not_accepting"


def test_host_advance_skips_question_and_reveal() -> None:
    game = start_game(rounds=2, seconds=20, now=0.0)

    game.advance(now=5.0)
    assert game.phase == "reveal"
    assert game.next_deadline == 10.0
    assert game.sync(5.0) is False

    game.advance(now=6.0)
    assert game.phase == "question"
    assert game.current_index == 1
    assert game.next_deadline == 26.0


def test_advance_late_does_not_skip_two_phases() -> None:
    game = start_game(rounds=2, seconds=10, now=0.0)

    game.advance(now=11.0)

    assert game.phase == "reveal"
    assert game.current_index == 0
    assert game.next_deadline == 16.0


def test_sync_moves_one_phase_and_extends_new_deadline_from_now() -> None:
    game = start_game(rounds=2, seconds=10, now=0.0)

    assert game.sync(16.0) is True
    assert game.phase == "reveal"
    assert game.current_index == 0
    assert game.next_deadline == 21.0
    assert game.sync(16.0) is False

    assert game.sync(21.0) is True
    assert game.phase == "question"
    assert game.current_index == 1
    assert game.next_deadline == 31.0

    assert game.sync(31.0) is True
    assert game.phase == "reveal"
    assert game.next_deadline == 36.0

    assert game.sync(36.0) is True
    assert game.phase == "finished"
    assert game.next_deadline is None
    assert game.sync(2000.0) is False


def test_finish_scores_and_leaderboard_order() -> None:
    players = (Player("p1", "Боря"), Player("p2", "Аня"), Player("p3", "Вика"))
    game = start_game(rounds=2, players=players, seconds=10, now=0.0)

    # Вопрос 1: правильный вариант 0.
    game.submit_answer("p1", 0, now=1.0)
    game.submit_answer("p2", 0, now=1.0)
    game.submit_answer("p3", 0, now=1.0)
    game.advance(now=2.0)  # вопрос 2, правильный вариант 1

    game.submit_answer("p1", 1, now=3.0)
    game.submit_answer("p2", 1, now=3.0)
    game.submit_answer("p3", 0, now=3.0)
    game.advance(now=4.0)

    assert game.phase == "finished"
    board = game.leaderboard()
    assert [(entry.name, entry.score) for entry in board] == [
        ("Аня", 2),
        ("Боря", 2),
        ("Вика", 1),
    ]
    finished_host = game.host_view(now=5.0)
    finished_player = game.player_view("p3", now=5.0)
    assert finished_host["phase"] == "finished"
    assert finished_host["leaderboard"] == [
        {"player_id": "p2", "name": "Аня", "score": 2},
        {"player_id": "p1", "name": "Боря", "score": 2},
        {"player_id": "p3", "name": "Вика", "score": 1},
    ]
    assert finished_player["your_score"] == 1

    with pytest.raises(GameError) as error:
        game.advance(now=6.0)
    assert error.value.code == "already_finished"


def test_reveal_views_show_correct_answer_counts_and_note() -> None:
    game = start_game(players=PLAYERS, rounds=2, seconds=10, now=0.0)
    game.submit_answer("p1", 0, now=1.0)
    game.submit_answer("p2", 1, now=1.0)
    game.submit_answer("p3", 0, now=1.0)

    host = game.host_view(now=2.0)
    first = game.player_view("p1", now=2.0)
    second = game.player_view("p2", now=2.0)

    for view in (host, first, second):
        assert view["phase"] == "reveal"
        assert view["correct_index"] == 0
        assert view["note"] == "Пояснение 1"
        assert view["counts"] == [2, 1, 0, 0]
        assert view["remaining_ms"] == 4000
        assert view["leaderboard"][0]["score"] == 1
    assert "your_answer" not in host
    assert first["your_answer"] == 0
    assert first["was_correct"] is True
    assert first["your_score"] == 1
    assert second["your_answer"] == 1
    assert second["was_correct"] is False
    assert second["your_score"] == 0


def test_views_do_not_leak_answers_or_future_questions_before_reveal() -> None:
    game = start_game(players=PLAYERS, rounds=2, seconds=20, now=0.0)
    game.submit_answer("p1", 0, now=1.0)

    host = game.host_view(now=2.0)
    first = game.player_view("p1", now=2.0)
    second = game.player_view("p2", now=2.0)

    forbidden_keys = {"correct_index", "note", "counts", "was_correct", "leaderboard"}
    assert forbidden_keys.isdisjoint(host)
    assert forbidden_keys.isdisjoint(first)
    assert forbidden_keys.isdisjoint(second)
    assert host["answered_count"] == 1
    assert host["players_count"] == 3
    assert "your_answer" not in host
    assert first["your_answer"] == 0
    assert second["your_answer"] is None

    serialized_host = json.dumps(host, ensure_ascii=False)
    serialized_second = json.dumps(second, ensure_ascii=False)
    for payload in (serialized_host, serialized_second):
        assert "Пояснение" not in payload
        assert "Вопрос 2" not in payload

    # Даже после вскрытия в снимок попадает только текущий вопрос.
    game.advance(now=3.0)
    reveal_host = json.dumps(game.host_view(now=4.0), ensure_ascii=False)
    reveal_player = json.dumps(game.player_view("p2", now=4.0), ensure_ascii=False)
    for payload in (reveal_host, reveal_player):
        assert "Вопрос 2" not in payload
        assert "Пояснение 2" not in payload


def test_player_view_rejects_unknown_player() -> None:
    game = start_game()

    with pytest.raises(GameError) as error:
        game.player_view("nobody", now=0.0)

    assert error.value.code == "unknown_player"
