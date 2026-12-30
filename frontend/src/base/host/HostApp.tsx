import { useEffect, useRef, useState } from 'preact/hooks';
import type { ComponentChildren } from 'preact';

import type { GameModule } from '../gameModule';
import { useRoomSocket } from '../useRoomSocket';
import { LobbyScreen } from './LobbyScreen';

interface HostSession {
  code: string;
  token: string;
}

const HOST_SESSION_KEY = 'party.host.v1';
// Старый ключ читаем и удаляем, чтобы открытые комнаты пережили обновление.
const LEGACY_HOST_SESSION_KEY = 'quiz.host.v1';

function readStoredSession(): HostSession | null {
  try {
    const raw =
      window.localStorage.getItem(HOST_SESSION_KEY) ??
      window.localStorage.getItem(LEGACY_HOST_SESSION_KEY);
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
        record.token.length > 0
      ) {
        return { code: record.code, token: record.token };
      }
    }
  } catch {
    // Повреждённое или недоступное хранилище — просто начинаем с настройки.
  }
  return null;
}

function saveStoredSession(session: HostSession): void {
  try {
    window.localStorage.setItem(HOST_SESSION_KEY, JSON.stringify(session));
    window.localStorage.removeItem(LEGACY_HOST_SESSION_KEY);
  } catch {
    // Без localStorage сессия проживёт до перезагрузки страницы.
  }
}

function clearStoredSession(): void {
  try {
    window.localStorage.removeItem(HOST_SESSION_KEY);
    window.localStorage.removeItem(LEGACY_HOST_SESSION_KEY);
  } catch {
    // Нечего чистить.
  }
}

export function HostApp({ games }: { games: GameModule[] }) {
  const initialSession = useRef<HostSession | null>(readStoredSession());
  const [session, setSession] = useState<HostSession | null>(initialSession.current);
  const [closed, setClosed] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState<string | null>(null);
  const pendingRef = useRef<string | null>(null);
  const prevRevision = useRef(0);

  const socket = useRoomSocket('host', session?.code ?? null, session?.token ?? null);
  const { view, revision, status, authMessage, serverError, send, dismissError } = socket;

  const clearPending = () => {
    pendingRef.current = null;
    setPending(null);
  };

  // Комнату закрыли или сессия устарела — возвращаемся к настройке.
  useEffect(() => {
    if (status === 'auth_error' && session) {
      clearStoredSession();
      clearPending();
      setSession(null);
      setNotice(authMessage || 'Комната не найдена или сессия устарела. Создайте новую комнату.');
    }
  }, [status, authMessage, session]);

  useEffect(() => {
    if (status === 'closed' && session) {
      clearStoredSession();
      clearPending();
      setSession(null);
      setClosed(true);
    }
  }, [status, session]);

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

  useEffect(() => {
    if (!serverError) {
      return;
    }
    const timer = window.setTimeout(() => dismissError(), 4500);
    return () => window.clearTimeout(timer);
  }, [serverError, dismissError]);

  const handleCreated = (code: string, token: string) => {
    const next = { code, token };
    saveStoredSession(next);
    clearPending();
    setNotice(null);
    setClosed(false);
    setSession(next);
  };

  const handleCommand = (type: string) => {
    if (!session || pendingRef.current !== null || status !== 'open') {
      return;
    }
    pendingRef.current = type;
    setPending(type);
    if (!send({ type })) {
      clearPending();
    }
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
    clearStoredSession();
    clearPending();
    setSession(null);
    setNotice('Не удалось подключиться к сохранённой комнате. Создайте новую.');
  };

  const setupModule = games[0] ?? null;
  const gameModule = view ? (games.find((game) => game.id === view.room.game_id) ?? null) : null;
  const disabled = status !== 'open' || pending !== null;
  const showClosed = closed || status === 'closed';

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
    content = setupModule ? (
      <setupModule.Setup
        notice={
          notice ?? (status === 'auth_error' ? authMessage || 'Сессия устарела.' : null)
        }
        onCreated={handleCreated}
      />
    ) : (
      <div class="center-screen">
        <div class="panel center-card">
          <h1>Нет доступных игр</h1>
          <p class="muted">В приложении не зарегистрировано ни одной игры.</p>
        </div>
      </div>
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
  } else if (!gameModule) {
    content = (
      <div class="center-screen">
        <div class="panel center-card">
          <p class="eyebrow">Комната {view.room.code}</p>
          <h1>Игра не найдена</h1>
          <p class="muted">
            Эта версия приложения не знает игру <span class="mono">{view.room.game_id}</span>.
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
      <LobbyScreen
        view={view}
        LobbyDetails={gameModule.HostLobby}
        disabled={disabled}
        pending={pending}
        onCommand={handleCommand}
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
        onRoomAction={(action) =>
          action === 'close' ? handleClose() : handleCommand('room.play_again')
        }
      />
    );
  }

  return (
    <div class="page">
      <header class="topbar">
        <div class="brand">
          <span class="brand-mark" aria-hidden="true" />
          Интерактивный квиз
        </div>
        {session && !showClosed ? (
          <div class="room-pill">
            Комната <strong>{session.code}</strong>
          </div>
        ) : null}
      </header>

      <main class="host-main">{content}</main>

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
