import { withPlural } from '../format';
import type { RoomState } from '../types';

interface HostLobbyControlsProps {
  room: RoomState;
  disabled: boolean;
  pending: string | null;
  onStart: () => void;
  onChangeGame: () => void;
  onClose: () => void;
}

export function HostLobbyControls({
  room,
  disabled,
  pending,
  onStart,
  onChangeGame,
  onClose,
}: HostLobbyControlsProps) {
  const minPlayers = room.min_players;
  const canStart = minPlayers !== null && room.players.length >= minPlayers;
  const busy = disabled || pending !== null;

  return (
    <footer class="lobby-footer">
      <div class="lobby-footer-left">
        <button
          type="button"
          class="btn btn-ghost btn-small"
          onClick={onChangeGame}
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
        <button type="button" class="btn btn-danger btn-small" onClick={onClose} disabled={busy}>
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
          onClick={onStart}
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
  );
}
