import { useEffect, useRef, useState } from 'preact/hooks';

import { optionLetter, secondsLabel, withPlural } from '../shared/format';
import { RoundProgress } from '../shared/RoundProgress';
import { TimerNumber } from '../shared/Timer';
import type {
  FinishedView,
  LobbyView,
  QuestionView,
  RevealView,
} from '../shared/types';

const AVATAR_COLORS = ['#f4b860', '#86b6de', '#82d3aa', '#e8a0b3', '#c9abe9', '#ecd07c'];

function initial(name: string): string {
  const chars = Array.from(name.trim());
  return chars.length > 0 ? chars[0].toUpperCase() : '?';
}

function playPromptClass(prompt: string, extra?: string): string {
  const length = prompt.length;
  const size = length > 200 ? 'is-long' : length > 100 ? 'is-medium' : '';
  return ['play-prompt', extra, size].filter(Boolean).join(' ');
}

function ScoreList({
  view,
  playerId,
}: {
  view: { leaderboard: { player_id: string; name: string; score: number }[] };
  playerId: string;
}) {
  return (
    <ol class="score-list" aria-label="Таблица очков">
      {view.leaderboard.map((entry, index) => {
        const isYou = entry.player_id === playerId;
        return (
          <li class={`score-row${isYou ? ' is-you' : ''}`} key={entry.player_id}>
            <span class="score-rank">{index + 1}</span>
            <span class="score-name">
              {entry.name}
              {isYou ? <span class="you-inline"> · вы</span> : null}
            </span>
            <span class="score-value">{entry.score}</span>
          </li>
        );
      })}
    </ol>
  );
}

export function LobbyScreen({ view }: { view: LobbyView }) {
  const you = view.you;
  const enough = view.players.length >= view.min_players;

  return (
    <section class="play-screen play-lobby" aria-label="Лобби">
      <div class="play-heading">
        <p class="eyebrow">Комната {view.code}</p>
        <h1 class="play-title">{view.title}</h1>
        {you ? (
          <p class="play-sub">
            Вы вошли как <strong>{you.name}</strong>
          </p>
        ) : null}
        <div class="play-meta">
          <span class="meta-chip">
            {withPlural(view.settings.rounds, 'раунд', 'раунда', 'раундов')}
          </span>
          <span class="meta-chip">{secondsLabel(view.settings.question_seconds)} на вопрос</span>
        </div>
      </div>

      <div class="panel play-panel">
        <div class="panel-head">
          <h2>Игроки</h2>
          <span class="badge">{view.players.length}</span>
        </div>

        <ul class="play-players" aria-label="Игроки в комнате">
          {view.players.map((player, index) => {
            const isYou = you !== undefined && player.id === you.id;
            return (
              <li class={`play-player${isYou ? ' is-you' : ''}`} key={player.id}>
                <span
                  class="play-avatar"
                  aria-hidden="true"
                  style={{ background: AVATAR_COLORS[index % AVATAR_COLORS.length] }}
                >
                  {initial(player.name)}
                </span>
                <span class="play-player-name">{player.name}</span>
                {isYou ? <span class="you-tag">вы</span> : null}
              </li>
            );
          })}
        </ul>

        <div class="waiting-line" role="status">
          <span class="spinner" aria-hidden="true" />
          <span>
            {enough
              ? 'Все на месте. Ждём, пока ведущий начнёт игру…'
              : `Ждём остальных игроков. Для старта нужно минимум ${withPlural(view.min_players, 'игрок', 'игрока', 'игроков')}.`}
          </span>
        </div>
      </div>
    </section>
  );
}

interface QuestionScreenProps {
  view: QuestionView;
  revision: number;
  disabled: boolean;
  errorId: number;
  send: (payload: Record<string, unknown>) => boolean;
}

export function QuestionScreen({
  view,
  revision,
  disabled,
  errorId,
  send,
}: QuestionScreenProps) {
  const [pending, setPending] = useState<number | null>(null);
  const pendingRef = useRef<number | null>(null);

  const clearPending = () => {
    pendingRef.current = null;
    setPending(null);
  };

  useEffect(() => {
    pendingRef.current = null;
    setPending(null);
  }, [view.round]);

  useEffect(() => {
    if (view.your_answer !== null) {
      pendingRef.current = null;
      setPending(null);
    }
  }, [view.your_answer]);

  useEffect(() => {
    if (errorId > 0) {
      pendingRef.current = null;
      setPending(null);
    }
  }, [errorId]);

  const locked = view.your_answer !== null || pending !== null;
  const selected = view.your_answer ?? pending;

  const choose = (index: number) => {
    if (locked || disabled || pendingRef.current !== null) {
      return;
    }
    pendingRef.current = index;
    if (send({ type: 'answer', option: index })) {
      setPending(index);
    } else {
      clearPending();
    }
  };

  return (
    <section class="play-screen play-question" aria-label="Вопрос">
      <header class="play-round">
        <div class="play-round-meta">
          <p class="eyebrow">
            Вопрос {view.round} из {view.rounds_total}
          </p>
          <RoundProgress round={view.round} total={view.rounds_total} />
        </div>
        <div class="timer play-timer">
          <TimerNumber
            remainingMs={view.remaining_ms}
            syncKey={revision}
            urgentAt={5}
          />
          <span class="timer-unit">сек</span>
        </div>
      </header>

      <h1 class={playPromptClass(view.prompt)}>{view.prompt}</h1>

      <ol class="play-answers" aria-label="Варианты ответа">
        {view.options.map((option, index) => {
          const isSelected = selected === index;
          const isAccepted = view.your_answer === index;
          const classes = ['play-answer'];
          if (isSelected) {
            classes.push(isAccepted ? 'is-accepted' : 'is-pending');
          }
          if (locked && !isSelected) {
            classes.push('is-dim');
          }
          return (
            <li key={index}>
              <button
                type="button"
                class={classes.join(' ')}
                onClick={() => choose(index)}
                disabled={disabled || locked}
                aria-pressed={isSelected}
              >
                <span class="play-answer-letter" aria-hidden="true">
                  {optionLetter(index)}
                </span>
                <span class="play-answer-text">{option}</span>
                {isSelected ? (
                  <span class="play-answer-tag">
                    {isAccepted ? (
                      'Ваш ответ'
                    ) : (
                      <>
                        <span class="mini-spinner" aria-hidden="true" />
                        Отправляем…
                      </>
                    )}
                  </span>
                ) : null}
              </button>
            </li>
          );
        })}
      </ol>

      <div class="play-status" role="status">
        {view.your_answer !== null ? (
          <>
            <span class="status-check" aria-hidden="true">
              ✓
            </span>
            <span>Ответ принят. Ждём остальных…</span>
          </>
        ) : pending !== null ? (
          <>
            <span class="spinner" aria-hidden="true" />
            <span>Отправляем ответ…</span>
          </>
        ) : (
          <span>Выберите вариант. Ответ нельзя будет изменить.</span>
        )}
      </div>
    </section>
  );
}

interface RevealScreenProps {
  view: RevealView;
  revision: number;
  playerId: string;
}

export function RevealScreen({ view, revision, playerId }: RevealScreenProps) {
  const yourAnswer = view.your_answer ?? null;
  const wasCorrect = view.was_correct === true;
  const resultClass = wasCorrect ? 'is-correct' : yourAnswer === null ? 'is-missed' : 'is-wrong';
  const resultTitle = wasCorrect
    ? 'Верно!'
    : yourAnswer === null
      ? 'Не успели ответить'
      : 'Не угадали';
  const resultSub = wasCorrect
    ? `+1 балл · ваш счёт: ${view.your_score ?? 0}`
    : `Ваш счёт: ${view.your_score ?? 0}`;

  return (
    <section class="play-screen play-reveal" aria-label="Результат вопроса">
      <header class="play-round">
        <div class="play-round-meta">
          <p class="eyebrow">
            Вопрос {view.round} из {view.rounds_total}
          </p>
          <RoundProgress round={view.round} total={view.rounds_total} />
        </div>
        <div class="play-next">
          <span>Дальше через</span>
          <TimerNumber remainingMs={view.remaining_ms} syncKey={revision} />
          <span>сек</span>
        </div>
      </header>

      <div class={`result-banner ${resultClass}`} role="status">
        <strong class="result-title">{resultTitle}</strong>
        <span class="result-sub">{resultSub}</span>
      </div>

      <h1 class={playPromptClass(view.prompt, 'is-reveal')}>{view.prompt}</h1>

      <ol class="play-result-list" aria-label="Варианты ответа">
        {view.options.map((option, index) => {
          const isCorrect = index === view.correct_index;
          const isMine = yourAnswer === index;
          const count = view.counts[index] ?? 0;
          const classes = ['play-result-option'];
          if (isCorrect) {
            classes.push('is-correct');
          } else if (isMine) {
            classes.push('is-wrong');
          } else {
            classes.push('is-dim');
          }

          let badge: string | null = null;
          let badgeClass = '';
          if (isCorrect && isMine) {
            badge = 'Ваш ответ · верно';
            badgeClass = 'is-correct';
          } else if (isCorrect) {
            badge = 'Правильный ответ';
            badgeClass = 'is-correct';
          } else if (isMine) {
            badge = 'Ваш выбор';
            badgeClass = 'is-wrong';
          }

          return (
            <li class={classes.join(' ')} key={index}>
              <div class="play-result-main">
                <span class="play-answer-letter" aria-hidden="true">
                  {optionLetter(index)}
                </span>
                <span class="play-answer-text">{option}</span>
                <span class="answer-count">
                  {withPlural(count, 'ответ', 'ответа', 'ответов')}
                </span>
              </div>
              {badge ? <span class={`answer-badge ${badgeClass}`}>{badge}</span> : null}
            </li>
          );
        })}
      </ol>

      {view.note ? (
        <div class="note-card play-note">
          <span class="eyebrow">Пояснение</span>
          <p class="note-text">{view.note}</p>
        </div>
      ) : null}

      <div class="score-panel play-board">
        <span class="eyebrow">Счёт</span>
        <ScoreList view={view} playerId={playerId} />
      </div>
    </section>
  );
}

interface FinishedScreenProps {
  view: FinishedView;
  playerId: string;
}

export function FinishedScreen({ view, playerId }: FinishedScreenProps) {
  const board = view.leaderboard;
  const maxScore = board.reduce((max, entry) => Math.max(max, entry.score), 0);
  const leaders = maxScore > 0 ? board.filter((entry) => entry.score === maxScore) : [];
  const myIndex = board.findIndex((entry) => entry.player_id === playerId);
  const myEntry = myIndex >= 0 ? board[myIndex] : null;
  const iWon = maxScore > 0 && myEntry?.score === maxScore;
  const yourScore = view.your_score ?? myEntry?.score ?? 0;
  const yourPlace = board.filter((entry) => entry.score > yourScore).length + 1;

  return (
    <section class="play-screen play-finished" aria-label="Финал">
      <div class="play-heading play-heading-center">
        <p class="eyebrow">{view.title} · Партия окончена</p>
        <h1 class="play-title play-title-big">Финал</h1>
      </div>

      <div class={`panel play-result-card${iWon ? ' is-winner' : ''}`}>
        <span class="eyebrow">Ваш результат</span>
        <div class="your-score-line">
          <strong class="your-score-number">{yourScore}</strong>
          <span class="your-score-label">
            {withPlural(yourScore, 'очко', 'очка', 'очков')}
          </span>
        </div>
        {maxScore > 0 && leaders.length > 0 ? (
          <p class="play-winners">
            {iWon
              ? leaders.length > 1
                ? 'Вы разделили победу!'
                : 'Вы победили!'
              : `${leaders.length > 1 ? 'Победители' : 'Победитель'}: ${leaders
                  .map((entry) => entry.name)
                  .join(' · ')}`}
          </p>
        ) : (
          <p class="muted">В этот раз никто не набрал очков.</p>
        )}
        {myEntry ? (
          <p class="muted play-place">
            Ваше место: {yourPlace} из {board.length}
          </p>
        ) : null}
      </div>

      <div class="score-panel play-board play-board-final">
        <span class="eyebrow">Итоговая таблица</span>
        <ol class="score-list" aria-label="Итоговая таблица">
          {board.map((entry, index) => {
            const isYou = entry.player_id === playerId;
            const isLeader = maxScore > 0 && entry.score === maxScore;
            return (
              <li
                class={`score-row${isYou ? ' is-you' : ''}${isLeader ? ' is-leader' : ''}`}
                key={entry.player_id}
              >
                <span class="score-rank">{index + 1}</span>
                <span class="score-name">
                  {entry.name}
                  {isYou ? <span class="you-inline"> · вы</span> : null}
                </span>
                <span class="score-value">{entry.score}</span>
              </li>
            );
          })}
        </ol>
      </div>

      <div class="waiting-line play-wait" role="status">
        <span class="spinner" aria-hidden="true" />
        <span>Ждём решения ведущего: сыграть ещё раз или закрыть комнату.</span>
      </div>
    </section>
  );
}
