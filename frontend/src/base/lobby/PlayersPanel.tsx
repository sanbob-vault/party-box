import type { ComponentChildren } from 'preact';

import { PlayerAvatar } from '../PlayerAvatar';
import type { RoomState } from '../types';

interface PlayersPanelProps {
  room: RoomState;
  variant: 'host' | 'player';
  class?: string;
  children?: ComponentChildren;
}

export function PlayersPanel({
  room,
  variant,
  class: className,
  children,
}: PlayersPanelProps) {
  const isHost = variant === 'host';
  const { players, you } = room;
  const panelClass = ['panel', isHost ? 'players-panel' : 'play-panel', className]
    .filter(Boolean)
    .join(' ');

  return (
    <div class={panelClass}>
      <div class="panel-head">
        <h2>Игроки</h2>
        <span class="badge" aria-label={`Игроков: ${players.length}`}>
          {players.length}
        </span>
      </div>

      {players.length === 0 ? (
        <div class="empty-state">
          <strong>Пока никого</strong>
          <span>Игроки вводят код комнаты на странице /play — они появятся здесь сразу.</span>
        </div>
      ) : isHost ? (
        <ul class="player-list" aria-label="Подключившиеся игроки">
          {players.map((player, index) => (
            <li class="player-chip" key={player.id}>
              <PlayerAvatar name={player.name} index={index} class="player-avatar" />
              <span class="player-name">{player.name}</span>
            </li>
          ))}
        </ul>
      ) : (
        <ul class="play-players" aria-label="Игроки в комнате">
          {players.map((player, index) => {
            const isYou = you !== undefined && player.id === you.id;
            return (
              <li class={`play-player${isYou ? ' is-you' : ''}`} key={player.id}>
                <PlayerAvatar name={player.name} index={index} class="play-avatar" />
                <span class="play-player-name">{player.name}</span>
                {isYou ? <span class="you-tag">вы</span> : null}
              </li>
            );
          })}
        </ul>
      )}

      {children}

      {isHost ? (
        <p class="players-tip">
          Ведущий тоже может играть с телефона — просто введите код комнаты на своём устройстве.
        </p>
      ) : null}
    </div>
  );
}
