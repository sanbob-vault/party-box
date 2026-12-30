import { secondsLabel, withPlural } from '../../../base/format';
import type { QuizLobby } from '../types';

export function HostLobbyDetails({ data }: { data: unknown }) {
  const lobby = data as QuizLobby;

  return (
    <>
      <h1 class="lobby-title">{lobby.title}</h1>
      <div class="lobby-meta">
        <span class="meta-chip">
          {withPlural(lobby.settings.rounds, 'раунд', 'раунда', 'раундов')}
        </span>
        <span class="meta-chip">
          {secondsLabel(lobby.settings.question_seconds)} на вопрос
        </span>
        <span class="meta-chip">
          {withPlural(lobby.question_count, 'вопрос', 'вопроса', 'вопросов')} в наборе
        </span>
      </div>
    </>
  );
}
