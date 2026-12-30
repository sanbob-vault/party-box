import { secondsLabel, withPlural } from '../../../base/format';
import type { QuizLobby } from '../types';

export function PlayerLobbyDetails({ data }: { data: unknown }) {
  const lobby = data as QuizLobby;

  return (
    <>
      <h1 class="play-title">{lobby.title}</h1>
      <div class="play-meta">
        <span class="meta-chip">
          {withPlural(lobby.settings.rounds, 'раунд', 'раунда', 'раундов')}
        </span>
        <span class="meta-chip">
          {secondsLabel(lobby.settings.question_seconds)} на вопрос
        </span>
      </div>
    </>
  );
}
