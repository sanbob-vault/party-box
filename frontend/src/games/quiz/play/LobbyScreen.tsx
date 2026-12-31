import { secondsLabel, withPlural } from '../../../base/format';
import type { PlayerLobbyProps } from '../../../base/gameModule';
import { LobbyWaitingLine } from '../../../base/lobby/LobbyWaitingLine';
import { PlayersPanel } from '../../../base/lobby/PlayersPanel';
import type { QuizLobby } from '../types';

export function QuizPlayerLobby({ room, lobby }: PlayerLobbyProps) {
  const data = lobby as QuizLobby;
  const you = room.you;

  return (
    <section class="play-screen play-lobby quiz-lobby quiz-lobby-play" aria-label="Лобби">
      <div class="play-heading">
        <p class="eyebrow">Комната {room.code}</p>
        <h1 class="play-title">{data.title}</h1>
        <div class="play-meta">
          <span class="meta-chip">
            {withPlural(data.settings.rounds, 'раунд', 'раунда', 'раундов')}
          </span>
          <span class="meta-chip">
            {secondsLabel(data.settings.question_seconds)} на вопрос
          </span>
        </div>
        {you ? (
          <p class="play-sub">
            Вы вошли как <strong>{you.name}</strong>
          </p>
        ) : null}
      </div>

      <PlayersPanel room={room} variant="player">
        <LobbyWaitingLine playersCount={room.players.length} minPlayers={room.min_players} />
      </PlayersPanel>
    </section>
  );
}
