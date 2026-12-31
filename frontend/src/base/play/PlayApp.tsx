import { useEffect, useState } from 'preact/hooks';
import type { ComponentChildren } from 'preact';

import { AppShell } from '../AppShell';
import type { GameModule } from '../gameModule';
import { normalizeRoomCodeInput } from '../format';
import { useRoomSocket } from '../useRoomSocket';
import { useStoredSession } from '../useStoredSession';
import { JoinScreen } from './JoinScreen';
import type { PlayerSession } from './JoinScreen';
import { WaitingLobby } from './WaitingLobby';

const PLAYER_SESSION_KEY = 'party.player.v1';
// Старый ключ читаем и удаляем, чтобы вход в комнату пережил обновление.
const LEGACY_PLAYER_SESSION_KEY = 'quiz.player.v1';

function parsePlayerSession(data: unknown): PlayerSession | null {
  if (!data || typeof data !== 'object') {
    return null;
  }
  const record = data as Record<string, unknown>;
  if (
    typeof record.code === 'string' &&
    record.code.length > 0 &&
    typeof record.token === 'string' &&
    record.token.length > 0 &&
    typeof record.playerId === 'string' &&
    record.playerId.length > 0 &&
    typeof record.name === 'string'
  ) {
    return {
      code: record.code,
      token: record.token,
      playerId: record.playerId,
      name: record.name,
    };
  }
  return null;
}

function codeFromUrl(): string {
  try {
    const params = new URLSearchParams(window.location.search);
    return normalizeRoomCodeInput(params.get('code') ?? '');
  } catch {
    return '';
  }
}

export function PlayApp({ games }: { games: GameModule[] }) {
  const {
    session,
    save: saveSession,
    clear: clearSession,
  } = useStoredSession<PlayerSession>(
    PLAYER_SESSION_KEY,
    LEGACY_PLAYER_SESSION_KEY,
    parsePlayerSession,
  );
  const [closed, setClosed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const socket = useRoomSocket('play', session?.code ?? null, session?.token ?? null);
  const { view, revision, status, authMessage, serverError, send, dismissError } = socket;

  useEffect(() => {
    if (status === 'auth_error' && session) {
      clearSession();
      setNotice(
        authMessage ||
          'Комната не найдена или сессия устарела. Возможно, ведущий закрыл игру.',
      );
    }
  }, [status, authMessage, session, clearSession]);

  useEffect(() => {
    if (status === 'closed' && session) {
      clearSession();
      setClosed(true);
    }
  }, [status, session, clearSession]);

  const handleJoined = (next: PlayerSession) => {
    saveSession(next);
    setNotice(null);
    setClosed(false);
  };

  const handleNewRoom = () => {
    setClosed(false);
    setNotice(null);
  };

  const handleForgetSession = () => {
    clearSession();
    setNotice('Не удалось подключиться к сохранённой комнате. Войдите заново.');
  };

  const gameModule =
    view && view.room.game_id !== null
      ? (games.find((game) => game.id === view.room.game_id) ?? null)
      : null;
  const showClosed = closed || status === 'closed';
  let content: ComponentChildren = null;

  if (showClosed) {
    content = (
      <div class="play-center">
        <div class="panel play-center-card">
          <p class="eyebrow">Игра завершена</p>
          <h1>Комната закрыта</h1>
          <p class="muted">Ведущий закрыл комнату. Спасибо за игру!</p>
          <button type="button" class="btn btn-primary btn-large btn-block" onClick={handleNewRoom}>
            Войти в другую комнату
          </button>
        </div>
      </div>
    );
  } else if (!session || status === 'auth_error') {
    content = (
      <JoinScreen
        initialCode={codeFromUrl()}
        notice={
          notice ??
          (status === 'auth_error' ? authMessage || 'Сессия устарела.' : null)
        }
        onJoined={handleJoined}
      />
    );
  } else if (!view) {
    content = (
      <div class="play-center">
        <div class="panel play-center-card">
          <p class="eyebrow">Подключение</p>
          <h1>Подключаемся…</h1>
          <p class="center-title">
            <span class="spinner" aria-hidden="true" />
            Открываем комнату <span class="mono">{session.code}</span>
          </p>
          {status === 'reconnecting' ? (
            <p class="muted">Связь потеряна. Пробуем переподключиться…</p>
          ) : null}
          <button type="button" class="btn btn-ghost btn-small" onClick={handleForgetSession}>
            Войти в другую комнату
          </button>
        </div>
      </div>
    );
  } else if (view.room.phase === 'lobby' && view.room.game_id === null) {
    content = <WaitingLobby room={view.room} />;
  } else if (!gameModule) {
    content = (
      <div class="play-center">
        <div class="panel play-center-card">
          <p class="eyebrow">Комната {view.room.code}</p>
          <h1>Игра не найдена</h1>
          <p class="muted">
            Эта версия приложения не знает игру{' '}
            <span class="mono">{view.room.game_id ?? '—'}</span>.
          </p>
          <button type="button" class="btn btn-primary btn-large btn-block" onClick={handleForgetSession}>
            Войти в другую комнату
          </button>
        </div>
      </div>
    );
  } else if (view.room.phase === 'lobby') {
    content = <gameModule.PlayerLobby room={view.room} lobby={view.lobby} />;
  } else {
    content = (
      <gameModule.PlayerGame
        game={view.game}
        revision={revision}
        playerId={session.playerId}
        disabled={status !== 'open'}
        errorId={serverError?.id ?? 0}
        onGameAction={(action, payload) => send({ type: `game.${action}`, ...payload })}
      />
    );
  }

  return (
    <AppShell
      variant="play"
      roomCode={session && !showClosed ? session.code : null}
      reconnecting={session !== null && view !== null && status === 'reconnecting'}
      error={serverError?.message ?? null}
      onDismissError={dismissError}
    >
      {content}
    </AppShell>
  );
}
