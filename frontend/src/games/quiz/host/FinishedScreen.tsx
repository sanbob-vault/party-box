import { Confetti } from '../../../base/decor/Confetti';
import { withPlural } from '../../../base/format';
import type { FinishedView } from '../types';

interface FinishedScreenProps {
  view: FinishedView;
  disabled: boolean;
  pending: string | null;
  onPlayAgain: () => void;
  onChangeGame: () => void;
  onClose: () => void;
}

export function FinishedScreen({
  view,
  disabled,
  pending,
  onPlayAgain,
  onChangeGame,
  onClose,
}: FinishedScreenProps) {
  const board = view.leaderboard;
  const maxScore = board.reduce((max, entry) => Math.max(max, entry.score), 0);
  const leaders = board.filter((entry) => entry.score === maxScore);
  const leaderNames = leaders.map((entry) => entry.name).join(' · ');
  const hasPoints = maxScore > 0;
  const leaderLabel = leaders.length === 1 ? 'Победитель' : 'Победители';

  return (
    <section class="finished" aria-label="Итоги партии">
      <Confetti count={150} />
      <div class="finished-head">
        <p class="eyebrow">{view.title} · Партия окончена</p>
        <h1 class="finished-title">Финал</h1>
        {hasPoints && leaderNames ? (
          <div class="winners-line">
            <span class="eyebrow">{leaderLabel}</span>
            <p class="winners-names">{leaderNames}</p>
            <p class="muted">{withPlural(maxScore, 'очко', 'очка', 'очков')}</p>
          </div>
        ) : (
          <p class="muted">В этот раз никто не набрал очков — повезёт в следующей партии.</p>
        )}
      </div>

      <ol class="final-board panel" aria-label="Итоговая таблица">
        {board.map((entry, index) => {
          const isLeader = hasPoints && entry.score === maxScore;
          return (
            <li class={`final-row${isLeader ? ' is-leader' : ''}`} key={entry.player_id}>
              <span class="final-rank">{index + 1}</span>
              <span class="final-name">{entry.name}</span>
              <span class="final-score">{entry.score}</span>
            </li>
          );
        })}
      </ol>

      <div class="finished-actions">
        <div class="finished-buttons">
          <button
            type="button"
            class="btn btn-primary btn-large"
            onClick={onPlayAgain}
            disabled={disabled}
            aria-busy={pending === 'room.play_again'}
          >
            {pending === 'room.play_again' ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Готовим лобби…
              </>
            ) : (
              'Сыграть ещё'
            )}
          </button>
          <button
            type="button"
            class="btn btn-ghost btn-large"
            onClick={onChangeGame}
            disabled={disabled}
            aria-busy={pending === 'room.clear_game'}
          >
            {pending === 'room.clear_game' ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Открываем выбор игры…
              </>
            ) : (
              'Выбрать другую игру'
            )}
          </button>
          <button
            type="button"
            class="btn btn-danger btn-large"
            onClick={onClose}
            disabled={disabled}
          >
            Закрыть комнату
          </button>
        </div>
        <p class="finished-note">
          Игроки останутся в комнате, а новые смогут присоединиться в лобби.
        </p>
      </div>
    </section>
  );
}
