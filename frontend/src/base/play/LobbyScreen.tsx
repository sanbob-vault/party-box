import type { ComponentType } from 'preact';

import { withPlural } from '../format';
import type { LobbyDetailsProps } from '../gameModule';
import type { RoomView } from '../types';

const AVATAR_COLORS = ['#f4b860', '#86b6de', '#82d3aa', '#e8a0b3', '#c9abe9', '#ecd07c'];

function initial(name: string): string {
  const chars = Array.from(name.trim());
  return chars.length > 0 ? chars[0].toUpperCase() : '?';
}

interface LobbyScreenProps {
  view: RoomView;
  LobbyDetails: ComponentType<LobbyDetailsProps> | null;
}

export function LobbyScreen({ view, LobbyDetails }: LobbyScreenProps) {
  const { room } = view;
  const you = room.you;
  const hasGame = room.game_id !== null;
  const minPlayers = room.min_players;
  const enough = minPlayers !== null && room.players.length >= minPlayers;
  const waitingText = !hasGame
    ? 'Ведущий выбирает игру. Как только выберет, здесь появится описание.'
    : enough
      ? 'Все на месте. Ждём, пока ведущий начнёт игру…'
      : `Ждём остальных игроков. Для старта нужно минимум ${withPlural(minPlayers ?? 0, 'игрок', 'игрока', 'игроков')}.`;

  return (
    <section class="play-screen play-lobby" aria-label="Лобби">
      <div class="play-heading">
        <p class="eyebrow">Комната {room.code}</p>
        {LobbyDetails ? (
          <LobbyDetails data={view.lobby} />
        ) : (
          <h1 class="play-title">Игра ещё не выбрана</h1>
        )}
        {you ? (
          <p class="play-sub">
            Вы вошли как <strong>{you.name}</strong>
          </p>
        ) : null}
      </div>

      <div class="panel play-panel">
        <div class="panel-head">
          <h2>Игроки</h2>
          <span class="badge">{room.players.length}</span>
        </div>

        <ul class="play-players" aria-label="Игроки в комнате">
          {room.players.map((player, index) => {
            const isYou = you !== undefined && player.id === you.id;
            return (
              <li class={`play-player${isYou ? ' is-you' : ''}`} key={player.id}>
                <span
                  class="play-avatar"
                  aria-hidden="true"
                  style={{ background: AVATAR_COLORS[index % AVATAR_COLORS.length] }}
                >
                  {initial(player.name)}
                </span>
                <span class="play-player-name">{player.name}</span>
                {isYou ? <span class="you-tag">вы</span> : null}
              </li>
            );
          })}
        </ul>

        <div class="waiting-line" role="status">
          <span class="spinner" aria-hidden="true" />
          <span>{waitingText}</span>
        </div>
      </div>
    </section>
  );
}
