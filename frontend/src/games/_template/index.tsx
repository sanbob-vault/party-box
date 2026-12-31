import { useState } from 'preact/hooks';

import { secondsLabel } from '../../base/format';
import type {
  GameModule,
  GameSettingsProps,
  HostGameProps,
  HostLobbyProps,
  PlayerGameProps,
  PlayerLobbyProps,
} from '../../base/gameModule';
import { HostLobbyControls } from '../../base/lobby/HostLobbyControls';
import { LobbyWaitingLine } from '../../base/lobby/LobbyWaitingLine';
import { LocalhostNotice } from '../../base/lobby/LocalhostNotice';
import { PlayersPanel } from '../../base/lobby/PlayersPanel';
import { RoomInvite } from '../../base/lobby/RoomInvite';
import type { TemplateGameView, TemplateLobby } from './types';
import './styles.css';

// Идентификатор должен совпадать с id игры в backend.
const TEMPLATE_GAME_ID = 'template';

function TemplateSettings({ disabled, submitting, onSubmit }: GameSettingsProps) {
  const [seconds, setSeconds] = useState('15');
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = (event: Event) => {
    event.preventDefault();
    if (disabled || submitting) {
      return;
    }
    const text = seconds.trim();
    if (!/^\d+$/.test(text)) {
      setError('Время партии — целое число от 5 до 60 секунд.');
      return;
    }
    const value = Number(text);
    if (value < 5 || value > 60) {
      setError('Время партии — от 5 до 60 секунд.');
      return;
    }
    setError(null);
    onSubmit({ seconds: value });
  };

  return (
    <form class="setup-form" onSubmit={handleSubmit} noValidate>
      <label class="field">
        <span class="field-label">Секунд на партию</span>
        <input
          class="input"
          type="number"
          inputMode="numeric"
          min={5}
          max={60}
          step={1}
          value={seconds}
          disabled={disabled}
          onInput={(event) => {
            setSeconds(event.currentTarget.value);
            setError(null);
          }}
        />
        <span class="field-hint">От 5 до 60. По умолчанию — 15.</span>
      </label>

      {error ? (
        <div class="error-box" role="alert">
          {error}
        </div>
      ) : null}

      <button
        type="submit"
        class="btn btn-primary btn-large btn-block"
        disabled={disabled || submitting}
        aria-busy={submitting}
      >
        {submitting ? 'Сохраняем…' : 'Показать игрокам'}
      </button>
    </form>
  );
}

function TemplateHostLobby({
  room,
  lobby,
  disabled,
  pending,
  onStart,
  onChangeGame,
  onClose,
}: HostLobbyProps) {
  const data = lobby as TemplateLobby;

  return (
    <section class="template-lobby">
      <LocalhostNotice />

      <div class="template-lobby-grid">
        <div class="panel template-lobby-main">
          <div>
            <p class="eyebrow">Комната открыта</p>
            <h1 class="lobby-title">{data.title}</h1>
            <div class="lobby-meta">
              <span class="meta-chip">{secondsLabel(data.seconds)} на партию</span>
            </div>
          </div>

          <RoomInvite code={room.code} />
        </div>

        <PlayersPanel room={room} variant="host" />
      </div>

      <HostLobbyControls
        room={room}
        disabled={disabled}
        pending={pending}
        onStart={onStart}
        onChangeGame={onChangeGame}
        onClose={onClose}
      />
    </section>
  );
}

function TemplatePlayerLobby({ room, lobby }: PlayerLobbyProps) {
  const data = lobby as TemplateLobby;
  const you = room.you;

  return (
    <section class="play-screen play-lobby template-lobby" aria-label="Лобби">
      <div class="play-heading">
        <p class="eyebrow">Комната {room.code}</p>
        <h1 class="play-title">{data.title}</h1>
        <div class="play-meta">
          <span class="meta-chip">{secondsLabel(data.seconds)} на партию</span>
        </div>
        {you ? (
          <p class="play-sub">
            Вы вошли как <strong>{you.name}</strong>
          </p>
        ) : null}
      </div>

      <PlayersPanel room={room} variant="player">
        <LobbyWaitingLine playersCount={room.players.length} minPlayers={room.min_players} />
      </PlayersPanel>
    </section>
  );
}

function TemplateHostGame({
  game,
  disabled,
  pending,
  onGameAction,
  onRoomAction,
}: HostGameProps) {
  const view = game as TemplateGameView;

  if (view.phase === 'finished') {
    return (
      <section class="template-game">
        <p class="eyebrow">{view.title} · Партия окончена</p>
        <h1 class="template-title">Финал</h1>
        <ol class="template-board panel">
          {view.leaderboard.map((entry) => (
            <li key={entry.player_id}>
              <span>{entry.name}</span>
              <strong>{entry.score}</strong>
            </li>
          ))}
        </ol>
        <div class="template-actions">
          <button
            type="button"
            class="btn btn-primary btn-large"
            onClick={() => onRoomAction('play_again')}
            disabled={disabled}
            aria-busy={pending === 'room.play_again'}
          >
            Сыграть ещё
          </button>
          <button
            type="button"
            class="btn btn-ghost btn-large"
            onClick={() => onRoomAction('change_game')}
            disabled={disabled}
          >
            Выбрать другую игру
          </button>
          <button
            type="button"
            class="btn btn-danger btn-large"
            onClick={() => onRoomAction('close')}
            disabled={disabled}
          >
            Закрыть комнату
          </button>
        </div>
      </section>
    );
  }

  return (
    <section class="template-game">
      <p class="eyebrow">{view.title}</p>
      <h1 class="template-title">
        Осталось {Math.ceil((view.remaining_ms ?? 0) / 1000)} с
      </h1>
      <ol class="template-board panel">
        {view.leaderboard.map((entry) => (
          <li key={entry.player_id}>
            <span>{entry.name}</span>
            <strong>{entry.score}</strong>
          </li>
        ))}
      </ol>
      <div class="template-actions">
        <button
          type="button"
          class="btn btn-primary btn-large"
          onClick={() => onGameAction('finish')}
          disabled={disabled}
        >
          Завершить игру
        </button>
      </div>
    </section>
  );
}

function TemplatePlayerGame({ game, disabled, onGameAction }: PlayerGameProps) {
  const view = game as TemplateGameView;

  if (view.phase === 'finished') {
    return (
      <section class="template-game">
        <p class="eyebrow">{view.title} · Игра окончена</p>
        <h1 class="template-title">Ваш результат: {view.your_score ?? 0}</h1>
      </section>
    );
  }

  return (
    <section class="template-game">
      <p class="eyebrow">{view.title}</p>
      <h1 class="template-title">Нажатий: {view.your_score ?? 0}</h1>
      <p class="muted">Осталось {Math.ceil((view.remaining_ms ?? 0) / 1000)} с</p>
      <button
        type="button"
        class="btn btn-primary btn-large btn-block template-tap"
        onClick={() => onGameAction('tap')}
        disabled={disabled}
      >
        Нажать!
      </button>
    </section>
  );
}

// Скопируйте папку, поменяйте TEMPLATE_GAME_ID на id своей игры
// и добавьте модуль в frontend/src/games/index.ts.
export const templateGameModule: GameModule = {
  id: TEMPLATE_GAME_ID,
  Settings: TemplateSettings,
  HostLobby: TemplateHostLobby,
  HostGame: TemplateHostGame,
  PlayerLobby: TemplatePlayerLobby,
  PlayerGame: TemplatePlayerGame,
};
