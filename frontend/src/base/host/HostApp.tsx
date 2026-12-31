import { useEffect, useRef, useState } from 'preact/hooks';
import type { ComponentChildren } from 'preact';

import { AppShell } from '../AppShell';
import type { GameModule } from '../gameModule';
import { useGameCatalog } from '../useGameCatalog';
import { useRoomSocket } from '../useRoomSocket';
import { useStoredSession } from '../useStoredSession';
import { HostLanding } from './HostLanding';
import { HostSetupScreen } from './HostSetupScreen';

interface HostSession {
  code: string;
  token: string;
}

const HOST_SESSION_KEY = 'party.host.v1';
// Старый ключ читаем и удаляем, чтобы открытые комнаты пережили обновление.
const LEGACY_HOST_SESSION_KEY = 'quiz.host.v1';

function parseHostSession(data: unknown): HostSession | null {
  if (!data || typeof data !== 'object') {
    return null;
  }
  const record = data as Record<string, unknown>;
  if (
    typeof record.code === 'string' &&
    record.code.length > 0 &&
    typeof record.token === 'string' &&
    record.token.length > 0
  ) {
    return { code: record.code, token: record.token };
  }
  return null;
}

export function HostApp({ games }: { games: GameModule[] }) {
  const {
    session,
    save: saveSession,
    clear: clearSession,
  } = useStoredSession<HostSession>(
    HOST_SESSION_KEY,
    LEGACY_HOST_SESSION_KEY,
    parseHostSession,
  );
  const [closed, setClosed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const pendingRef = useRef<string | null>(null);
  const prevRevision = useRef(0);
  const catalog = useGameCatalog();

  const socket = useRoomSocket('host', session?.code ?? null, session?.token ?? null);
  const { view, revision, status, authMessage, serverError, send, dismissError } = socket;

  const clearPending = () => {
    pendingRef.current = null;
    setPending(null);
  };

  // Комнату закрыли или сессия устарела — возвращаемся к настройке.
  useEffect(() => {
    if (status === 'auth_error' && session) {
      clearSession();
      clearPending();
      setNotice(authMessage || 'Комната не найдена или сессия устарела. Создайте новую комнату.');
    }
  }, [status, authMessage, session, clearSession]);

  useEffect(() => {
    if (status === 'closed' && session) {
      clearSession();
      clearPending();
      setClosed(true);
    }
  }, [status, session, clearSession]);

  // Новая ревизия, ошибка сервера или обрыв соединения снимают блокировку кнопки.
  useEffect(() => {
    if (revision !== prevRevision.current) {
      prevRevision.current = revision;
      pendingRef.current = null;
      setPending(null);
    }
  }, [revision]);

  useEffect(() => {
    if (serverError) {
      pendingRef.current = null;
      setPending(null);
    }
  }, [serverError]);

  useEffect(() => {
    if (status !== 'open') {
      pendingRef.current = null;
      setPending(null);
    }
  }, [status]);

  const handleCreated = (code: string, token: string) => {
    const next = { code, token };
    saveSession(next);
    clearPending();
    setNotice(null);
    setClosed(false);
  };

  const handleCommand = (type: string, payload?: Record<string, unknown>) => {
    if (!session || pendingRef.current !== null || status !== 'open') {
      return;
    }
    pendingRef.current = type;
    setPending(type);
    if (!send({ ...payload, type })) {
      clearPending();
    }
  };

  const handleConfigure = (gameId: string, settings: Record<string, unknown>) => {
    handleCommand('room.configure', { game_id: gameId, settings });
  };

  const handleClose = () => {
    if (pendingRef.current !== null || status !== 'open') {
      return;
    }
    if (window.confirm('Закрыть комнату? Все игроки увидят, что игра завершена.')) {
      handleCommand('room.close');
    }
  };

  const handleNewRoom = () => {
    clearPending();
    setNotice(null);
    setClosed(false);
  };

  const handleForgetSession = () => {
    clearSession();
    clearPending();
    setNotice('Не удалось подключиться к сохранённой комнате. Создайте новую.');
  };

  const gameModule =
    view && view.room.game_id !== null
      ? (games.find((game) => game.id === view.room.game_id) ?? null)
      : null;
  const disabled = status !== 'open' || pending !== null;
  const showClosed = closed || status === 'closed';

  const handleRoomAction = (action: 'close' | 'play_again' | 'change_game') => {
    if (action === 'close') {
      handleClose();
    } else if (action === 'change_game') {
      handleCommand('room.clear_game');
    } else {
      handleCommand('room.play_again');
    }
  };

  let content: ComponentChildren = null;

  if (showClosed) {
    content = (
      <div class="center-screen">
        <div class="panel center-card">
          <p class="eyebrow">Сессия завершена</p>
          <h1>Комната закрыта</h1>
          <p class="muted">
            Игроки увидели, что игра завершена. Можно создать новую комнату и позвать всех заново.
          </p>
          <button type="button" class="btn btn-primary btn-large" onClick={handleNewRoom}>
            Создать новую комнату
          </button>
        </div>
      </div>
    );
  } else if (!session || status === 'auth_error') {
    content = (
      <HostLanding
        notice={
          notice ?? (status === 'auth_error' ? authMessage || 'Сессия устарела.' : null)
        }
        games={catalog.games}
        gamesLoading={catalog.loading}
        gamesError={catalog.error}
        onRetryGames={catalog.reload}
        onCreated={handleCreated}
      />
    );
  } else if (!view) {
    content = (
      <div class="center-screen">
        <div class="panel center-card">
          <p class="eyebrow">Подключение</p>
          <h1>Подключаемся…</h1>
          <p class="center-title">
            <span class="spinner" aria-hidden="true" />
            Открываем комнату <span class="mono">{session.code}</span>
          </p>
          {status === 'reconnecting' ? (
            <p class="muted">Сервер пока не отвечает. Проверьте, что он запущен.</p>
          ) : null}
          <button
            type="button"
            class="btn btn-ghost btn-small"
            onClick={handleForgetSession}
          >
            Начать с новой комнаты
          </button>
        </div>
      </div>
    );
  } else if (view.room.phase === 'lobby' && view.room.game_id === null) {
    content = (
      <HostSetupScreen
        view={view}
        games={catalog.games}
        modules={games}
        loading={catalog.loading}
        error={catalog.error}
        onRetry={catalog.reload}
        disabled={disabled}
        pending={pending}
        onConfigure={handleConfigure}
      />
    );
  } else if (!gameModule) {
    content = (
      <div class="center-screen">
        <div class="panel center-card">
          <p class="eyebrow">Комната {view.room.code}</p>
          <h1>Игра не найдена</h1>
          <p class="muted">
            Эта версия приложения не знает игру{' '}
            <span class="mono">{view.room.game_id ?? '—'}</span>.
          </p>
          <button
            type="button"
            class="btn btn-primary btn-large"
            onClick={handleForgetSession}
          >
            Начать с новой комнаты
          </button>
        </div>
      </div>
    );
  } else if (view.room.phase === 'lobby') {
    content = (
      <gameModule.HostLobby
        room={view.room}
        lobby={view.lobby}
        disabled={disabled}
        pending={pending}
        onStart={() => handleCommand('room.start')}
        onChangeGame={() => handleCommand('room.clear_game')}
        onClose={handleClose}
      />
    );
  } else {
    content = (
      <gameModule.HostGame
        game={view.game}
        revision={revision}
        disabled={disabled}
        pending={pending}
        onGameAction={(action) => handleCommand(`game.${action}`)}
        onRoomAction={handleRoomAction}
      />
    );
  }

  return (
    <AppShell
      variant="host"
      roomCode={session && !showClosed ? session.code : null}
      reconnecting={session !== null && view !== null && status === 'reconnecting'}
      error={serverError?.message ?? null}
      onDismissError={dismissError}
    >
      {content}
    </AppShell>
  );
}
