import { optionLetter, withPlural } from '../shared/format';
import { TimerNumber } from '../shared/Timer';
import type { QuestionView, RevealView } from '../shared/types';
import type { HostCommand } from './commands';

interface ScreenBaseProps {
  revision: number;
  disabled: boolean;
  pending: HostCommand | null;
  onAdvance: () => void;
  onClose: () => void;
}

interface QuestionScreenProps extends ScreenBaseProps {
  view: QuestionView;
}

interface RevealScreenProps extends ScreenBaseProps {
  view: RevealView;
}

function Garland({ round, total }: { round: number; total: number }) {
  if (total > 16) {
    return null;
  }
  return (
    <div class="garland" aria-hidden="true">
      {Array.from({ length: total }, (_, index) => {
        const number = index + 1;
        const className =
          number < round ? 'bulb is-done' : number === round ? 'bulb is-current' : 'bulb';
        return <span key={number} class={className} />;
      })}
    </div>
  );
}

function promptClass(prompt: string, extra?: string): string {
  const length = prompt.length;
  const size = length > 220 ? 'is-long' : length > 110 ? 'is-medium' : '';
  return ['question-prompt', extra, size].filter(Boolean).join(' ');
}

interface RoundHeadProps {
  round: number;
  total: number;
  remainingMs: number;
  revision: number;
  urgentAt?: number;
}

function RoundHead({ round, total, remainingMs, revision, urgentAt }: RoundHeadProps) {
  return (
    <div class="round-head">
      <div class="round-meta">
        <p class="eyebrow">
          Вопрос {round} из {total}
        </p>
        <Garland round={round} total={total} />
      </div>
      <div class="timer">
        <TimerNumber remainingMs={remainingMs} syncKey={revision} urgentAt={urgentAt} />
        <span class="timer-unit">сек</span>
      </div>
    </div>
  );
}

export function QuestionScreen({
  view,
  revision,
  disabled,
  pending,
  onAdvance,
  onClose,
}: QuestionScreenProps) {
  const progress =
    view.players_count > 0
      ? Math.min(100, Math.round((view.answered_count / view.players_count) * 100))
      : 0;

  return (
    <section class="game" aria-label="Вопрос">
      <RoundHead
        round={view.round}
        total={view.rounds_total}
        remainingMs={view.remaining_ms}
        revision={revision}
        urgentAt={5}
      />

      <h1 class={promptClass(view.prompt)}>{view.prompt}</h1>

      <ol class="options-grid" aria-label="Варианты ответа">
        {view.options.map((option, index) => (
          <li class="option-card" key={index}>
            <span class="option-letter" aria-hidden="true">
              {optionLetter(index)}
            </span>
            <span class="option-text">{option}</span>
          </li>
        ))}
      </ol>

      <footer class="game-footer">
        <div class="footer-group">
          <button
            type="button"
            class="btn btn-danger btn-small"
            onClick={onClose}
            disabled={disabled}
          >
            Закрыть комнату
          </button>
          <div class="answered">
            <span class="answered-text">
              Ответили: <strong>{view.answered_count}</strong> из {view.players_count}
            </span>
            <span class="answered-bar" aria-hidden="true">
              <span class="answered-bar-fill" style={{ width: `${progress}%` }} />
            </span>
          </div>
        </div>
        <button
          type="button"
          class="btn btn-primary btn-large"
          onClick={onAdvance}
          disabled={disabled}
          aria-busy={pending === 'advance'}
        >
          {pending === 'advance' ? (
            <>
              <span class="spinner" aria-hidden="true" />
              Переходим…
            </>
          ) : (
            'Показать ответ'
          )}
        </button>
      </footer>
    </section>
  );
}

export function RevealScreen({
  view,
  revision,
  disabled,
  pending,
  onAdvance,
  onClose,
}: RevealScreenProps) {
  const correctOption = view.options[view.correct_index] ?? '';
  const nextLabel = view.round < view.rounds_total ? 'Следующий вопрос' : 'К финалу';

  return (
    <section class="game" aria-label="Правильный ответ">
      <RoundHead
        round={view.round}
        total={view.rounds_total}
        remainingMs={view.remaining_ms}
        revision={revision}
      />

      <h1 class={promptClass(view.prompt, 'is-reveal')}>{view.prompt}</h1>

      <ol class="options-grid" aria-label="Варианты ответа">
        {view.options.map((option, index) => {
          const isCorrect = index === view.correct_index;
          const count = view.counts[index] ?? 0;
          return (
            <li class={`option-card${isCorrect ? ' is-correct' : ' is-wrong'}`} key={index}>
              <span class="option-letter" aria-hidden="true">
                {optionLetter(index)}
              </span>
              <span class="option-text">{option}</span>
              {isCorrect ? (
                <span class="correct-mark" aria-label="Правильный ответ">
                  ✓
                </span>
              ) : null}
              <span class="option-count">
                {withPlural(count, 'ответ', 'ответа', 'ответов')}
              </span>
            </li>
          );
        })}
      </ol>

      <div class={`reveal-details${view.note ? '' : ' is-single'}`}>
        {view.note ? (
          <div class="note-card">
            <span class="eyebrow">Пояснение</span>
            <p class="note-text">{view.note}</p>
          </div>
        ) : null}
        <div class="score-panel">
          <span class="eyebrow">Счёт</span>
          <ol class="score-list" aria-label="Таблица очков">
            {view.leaderboard.map((entry, index) => (
              <li class="score-row" key={entry.player_id}>
                <span class="score-rank">{index + 1}</span>
                <span class="score-name">{entry.name}</span>
                <span class="score-value">{entry.score}</span>
              </li>
            ))}
          </ol>
        </div>
      </div>

      <footer class="game-footer">
        <div class="footer-group">
          <button
            type="button"
            class="btn btn-danger btn-small"
            onClick={onClose}
            disabled={disabled}
          >
            Закрыть комнату
          </button>
          <div class="answer-callout">
            <span class="eyebrow">Правильный ответ</span>
            <strong>
              {optionLetter(view.correct_index)} · {correctOption}
            </strong>
          </div>
        </div>
        <button
          type="button"
          class="btn btn-primary btn-large"
          onClick={onAdvance}
          disabled={disabled}
          aria-busy={pending === 'advance'}
        >
          {pending === 'advance' ? (
            <>
              <span class="spinner" aria-hidden="true" />
              Переходим…
            </>
          ) : (
            nextLabel
          )}
        </button>
      </footer>
    </section>
  );
}
