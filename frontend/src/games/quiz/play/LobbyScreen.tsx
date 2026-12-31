import { withPlural } from '../../../base/format';
import type { PlayerLobbyProps } from '../../../base/gameModule';
import { LobbyWaitingLine } from '../../../base/lobby/LobbyWaitingLine';
import { PlayersPanel } from '../../../base/lobby/PlayersPanel';
import type { QuizLobby } from '../types';

export function QuizPlayerLobby({ room, lobby }: PlayerLobbyProps) {
  const data = lobby as QuizLobby;
  const you = room.you;

  return (
    <section class="play-screen play-lobby quiz-lobby quiz-lobby-play" aria-label="Лобби">
      <div class="quiz-play-hero">
        <p class="eyebrow">Комната {room.code} · Квиз</p>
        <h1 class="play-title">{data.title}</h1>

        <div class="quiz-play-stats" aria-label="Настройки квиза">
          <div class="quiz-play-stat">
            <span class="quiz-play-stat-value">{data.settings.rounds}</span>
            <span class="quiz-play-stat-label">
              {withPlural(data.settings.rounds, 'раунд', 'раунда', 'раундов')}
            </span>
          </div>
          <div class="quiz-play-stat">
            <span class="quiz-play-stat-value">{data.settings.question_seconds}</span>
            <span class="quiz-play-stat-label">
              {withPlural(data.settings.question_seconds, 'секунда', 'секунды', 'секунд')} на
              вопрос
            </span>
          </div>
        </div>

        {you ? (
          <p class="play-sub">
            Вы вошли как <strong>{you.name}</strong>
          </p>
        ) : null}
      </div>

      <PlayersPanel room={room} variant="player" class="quiz-play-players">
        <LobbyWaitingLine playersCount={room.players.length} minPlayers={room.min_players} />
      </PlayersPanel>
    </section>
  );
}
