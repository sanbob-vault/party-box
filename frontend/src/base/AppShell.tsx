import type { ComponentChildren } from 'preact';

import { Garland } from './decor/Garland';

interface AppShellProps {
  variant: 'host' | 'play';
  roomCode: string | null;
  reconnecting: boolean;
  error: string | null;
  onDismissError: () => void;
  children: ComponentChildren;
}

export function AppShell({
  variant,
  roomCode,
  reconnecting,
  error,
  onDismissError,
  children,
}: AppShellProps) {
  const pageClass = variant === 'play' ? 'page play-page' : 'page';
  const mainClass = variant === 'play' ? 'play-main' : 'host-main';

  return (
    <div class={pageClass}>
      <Garland />
      <header class="topbar">
        <div class="brand">
          <span class="brand-mark" aria-hidden="true" />
          Игры для компании
        </div>
        {roomCode ? (
          <div class="room-pill">
            Комната <strong>{roomCode}</strong>
          </div>
        ) : null}
      </header>

      <main class={mainClass}>{children}</main>

      {reconnecting ? (
        <div class="reconnect-bar" role="status">
          <span class="spinner" aria-hidden="true" />
          Связь потеряна — переподключаемся…
        </div>
      ) : null}

      {error ? (
        <div class="toast" role="alert">
          <span>{error}</span>
          <button
            type="button"
            class="toast-close"
            onClick={onDismissError}
            aria-label="Скрыть сообщение"
          >
            ×
          </button>
        </div>
      ) : null}
    </div>
  );
}
