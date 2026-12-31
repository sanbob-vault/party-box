import { PlayersPanel } from '../lobby/PlayersPanel';
import type { RoomState } from '../types';

export function WaitingLobby({ room }: { room: RoomState }) {
  const you = room.you;

  return (
    <section class="play-screen play-lobby" aria-label="Лобби">
      <div class="play-heading">
        <p class="eyebrow">Комната {room.code}</p>
        <h1 class="play-title">Игра ещё не выбрана</h1>
        {you ? (
          <p class="play-sub">
            Вы вошли как <strong>{you.name}</strong>
          </p>
        ) : null}
      </div>

      <PlayersPanel room={room} variant="player">
        <div class="waiting-line" role="status">
          <span class="spinner" aria-hidden="true" />
          <span>Ведущий выбирает игру. Как только выберет, здесь появится описание.</span>
        </div>
      </PlayersPanel>
    </section>
  );
}
