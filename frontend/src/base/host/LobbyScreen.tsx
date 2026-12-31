import type { ComponentType } from 'preact';

import { isLocalhost, withPlural } from '../format';
import type { LobbyDetailsProps } from '../gameModule';
import type { RoomView } from '../types';

interface LobbyScreenProps {
  view: RoomView;
  LobbyDetails: ComponentType<LobbyDetailsProps>;
  disabled: boolean;
  pending: string | null;
  onCommand: (type: string) => void;
  onClose: () => void;
}

const AVATAR_COLORS = ['#f4b860', '#86b6de', '#82d3aa', '#e8a0b3', '#c9abe9', '#ecd07c'];

function initial(name: string): string {
  const chars = Array.from(name.trim());
  return chars.length > 0 ? chars[0].toUpperCase() : '?';
}

export function LobbyScreen({
  view,
  LobbyDetails,
  disabled,
  pending,
  onCommand,
  onClose,
}: LobbyScreenProps) {
  const { room } = view;
  const origin = window.location.origin;
  const local = isLocalhost(window.location.hostname);
  const exampleHost = `http://192.168.1.10${window.location.port ? `:${window.location.port}` : ''}/host`;
  const minPlayers = room.min_players;
  const canStart = minPlayers !== null && room.players.length >= minPlayers;
  const busy = disabled || pending !== null;

  return (
    <section class="lobby">
      {local ? (
        <div class="warn-panel" role="status">
          <span>
            <strong>Открыто через localhost.</strong> Для телефонов откройте страницу по IP
            компьютера в Wi-Fi, например <code>{exampleHost}</code>. Как узнать IP — в README.
          </span>
        </div>
      ) : null}

      <div class="lobby-grid">
        <div class="panel join-panel">
          <div>
            <p class="eyebrow">Комната открыта</p>
            <LobbyDetails data={view.lobby} />
          </div>

          <div class="join-code-block">
            <span class="join-label">Код комнаты</span>
            <div class="room-code" aria-label={`Код комнаты ${room.code}`}>
              {room.code}
            </div>
          </div>

          <div class="join-address">
            <span class="join-label">Страница для телефонов</span>
            <div class="address-value">{origin}/play</div>
            <p class="join-hint">
              Откройте её на телефоне и введите код комнаты. Телефон и этот компьютер должны быть
              в одной сети Wi-Fi.
            </p>
          </div>
        </div>

        <div class="panel players-panel">
          <div class="panel-head">
            <h2>Игроки</h2>
            <span class="badge" aria-label={`Игроков: ${room.players.length}`}>
              {room.players.length}
            </span>
          </div>

          {room.players.length === 0 ? (
            <div class="empty-state">
              <strong>Пока никого</strong>
              <span>Игроки вводят код комнаты на странице /play — они появятся здесь сразу.</span>
            </div>
          ) : (
            <ul class="player-list" aria-label="Подключившиеся игроки">
              {room.players.map((player, index) => (
                <li class="player-chip" key={player.id}>
                  <span
                    class="player-avatar"
                    aria-hidden="true"
                    style={{ background: AVATAR_COLORS[index % AVATAR_COLORS.length] }}
                  >
                    {initial(player.name)}
                  </span>
                  <span class="player-name">{player.name}</span>
                </li>
              ))}
            </ul>
          )}

          <p class="players-tip">
            Ведущий тоже может играть с телефона — просто введите код комнаты на своём устройстве.
          </p>
        </div>
      </div>

      <footer class="lobby-footer">
        <div class="lobby-footer-left">
          <button
            type="button"
            class="btn btn-ghost btn-small"
            onClick={() => onCommand('room.clear_game')}
            disabled={busy}
            aria-busy={pending === 'room.clear_game'}
          >
            {pending === 'room.clear_game' ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Меняем игру…
              </>
            ) : (
              'Сменить игру'
            )}
          </button>
          <button
            type="button"
            class="btn btn-danger btn-small"
            onClick={onClose}
            disabled={busy}
          >
            Закрыть комнату
          </button>
        </div>
        <div class="footer-group">
          <span class={canStart ? 'footer-hint is-ready' : 'footer-hint'}>
            {canStart
              ? 'Все на месте — можно начинать'
              : minPlayers !== null
                ? `Минимум для старта — ${withPlural(minPlayers, 'игрок', 'игрока', 'игроков')}`
                : 'Сначала выберите игру'}
          </span>
          <button
            type="button"
            class="btn btn-primary btn-large"
            onClick={() => onCommand('room.start')}
            disabled={!canStart || busy}
            aria-busy={pending === 'room.start'}
          >
            {pending === 'room.start' ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Запускаем…
              </>
            ) : (
              'Начать игру'
            )}
          </button>
        </div>
      </footer>
    </section>
  );
}
