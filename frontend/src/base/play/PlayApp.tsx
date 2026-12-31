import { useEffect, useRef, useState } from 'preact/hooks';
import type { ComponentChildren } from 'preact';

import { Garland } from '../decor/Garland';
import type { GameModule } from '../gameModule';
import { normalizeRoomCodeInput } from '../format';
import { useRoomSocket } from '../useRoomSocket';
import { JoinScreen } from './JoinScreen';
import type { PlayerSession } from './JoinScreen';
import { WaitingLobby } from './WaitingLobby';

const PLAYER_SESSION_KEY = 'party.player.v1';
// Старый ключ читаем и удаляем, чтобы вход в комнату пережил обновление.
const LEGACY_PLAYER_SESSION_KEY = 'quiz.player.v1';

function readStoredSession(): PlayerSession | null {
  try {
    const raw =
      window.localStorage.getItem(PLAYER_SESSION_KEY) ??
      window.localStorage.getItem(LEGACY_PLAYER_SESSION_KEY);
    if (!raw) {
      return null;
    }
    const data: unknown = JSON.parse(raw);
    if (data && typeof data === 'object') {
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
    }
  } catch {
    // Повреждённое или недоступное хранилище — начинаем со входа.
  }
  return null;
}

function saveStoredSession(session: PlayerSession): void {
  try {
    window.localStorage.setItem(PLAYER_SESSION_KEY, JSON.stringify(session));
    window.localStorage.removeItem(LEGACY_PLAYER_SESSION_KEY);
  } catch {
    // Без localStorage сессия проживёт до перезагрузки страницы.
  }
}

function clearStoredSession(): void {
  try {
    window.localStorage.removeItem(PLAYER_SESSION_KEY);
    window.localStorage.removeItem(LEGACY_PLAYER_SESSION_KEY);
  } catch {
    // Нечего чистить.
  }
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
  const initialSession = useRef<PlayerSession | null>(readStoredSession());
  const [session, setSession] = useState<PlayerSession | null>(initialSession.current);
  const [closed, setClosed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const socket = useRoomSocket('play', session?.code ?? null, session?.token ?? null);
  const { view, revision, status, authMessage, serverError, send, dismissError } = socket;

  useEffect(() => {
    if (status === 'auth_error' && session) {
      clearStoredSession();
      setSession(null);
      setNotice(
        authMessage ||
          'Комната не найдена или сессия устарела. Возможно, ведущий закрыл игру.',
      );
    }
  }, [status, authMessage, session]);

  useEffect(() => {
    if (status === 'closed' && session) {
      clearStoredSession();
      setSession(null);
      setClosed(true);
    }
  }, [status, session]);

  useEffect(() => {
    if (!serverError) {
      return;
    }
    const timer = window.setTimeout(() => dismissError(), 4500);
    return () => window.clearTimeout(timer);
  }, [serverError, dismissError]);

  const handleJoined = (next: PlayerSession) => {
    saveStoredSession(next);
    setNotice(null);
    setClosed(false);
    setSession(next);
  };

  const handleNewRoom = () => {
    setClosed(false);
    setNotice(null);
  };

  const handleForgetSession = () => {
    clearStoredSession();
    setSession(null);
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
    <div class="page play-page">
      <Garland />
      <header class="topbar">
        <div class="brand">
          <span class="brand-mark" aria-hidden="true" />
          Игры для компании
        </div>
        {session && !showClosed ? (
          <div class="room-pill">
            Комната <strong>{session.code}</strong>
          </div>
        ) : null}
      </header>

      <main class="play-main">{content}</main>

      {session && view && status === 'reconnecting' ? (
        <div class="reconnect-bar" role="status">
          <span class="spinner" aria-hidden="true" />
          Связь потеряна — переподключаемся…
        </div>
      ) : null}

      {serverError ? (
        <div class="toast" role="alert">
          <span>{serverError.message}</span>
          <button
            type="button"
            class="toast-close"
            onClick={dismissError}
            aria-label="Скрыть сообщение"
          >
            ×
          </button>
        </div>
      ) : null}
    </div>
  );
}
