import { withPlural } from '../../../base/format';
import type { HostLobbyProps } from '../../../base/gameModule';
import { HostLobbyControls } from '../../../base/lobby/HostLobbyControls';
import { LocalhostNotice } from '../../../base/lobby/LocalhostNotice';
import { PlayersPanel } from '../../../base/lobby/PlayersPanel';
import { RoomInvite } from '../../../base/lobby/RoomInvite';
import type { QuizLobby } from '../types';

export function QuizHostLobby({
  room,
  lobby,
  disabled,
  pending,
  onStart,
  onChangeGame,
  onClose,
}: HostLobbyProps) {
  const data = lobby as QuizLobby;

  return (
    <section class="quiz-lobby quiz-lobby-host">
      <LocalhostNotice />

      <div class="quiz-lobby-grid">
        <div class="quiz-lobby-hero">
          <div class="quiz-lobby-hero-head">
            <div>
              <p class="eyebrow">Комната открыта · Квиз</p>
              <h1 class="lobby-title">{data.title}</h1>
            </div>
            <span class="quiz-lobby-mark" aria-hidden="true">
              ?
            </span>
          </div>

          <dl class="quiz-lobby-stats" aria-label="Настройки квиза">
            <div class="quiz-lobby-stat">
              <dt class="quiz-lobby-stat-label">
                {withPlural(data.settings.rounds, 'раунд', 'раунда', 'раундов')}
              </dt>
              <dd class="quiz-lobby-stat-value">{data.settings.rounds}</dd>
            </div>
            <div class="quiz-lobby-stat">
              <dt class="quiz-lobby-stat-label">
                {withPlural(data.settings.question_seconds, 'секунда', 'секунды', 'секунд')} на
                вопрос
              </dt>
              <dd class="quiz-lobby-stat-value">{data.settings.question_seconds}</dd>
            </div>
            <div class="quiz-lobby-stat">
              <dt class="quiz-lobby-stat-label">
                {withPlural(data.question_count, 'вопрос', 'вопроса', 'вопросов')} в наборе
              </dt>
              <dd class="quiz-lobby-stat-value">{data.question_count}</dd>
            </div>
          </dl>
        </div>

        <div class="panel quiz-lobby-invite">
          <RoomInvite code={room.code} />
        </div>

        <PlayersPanel room={room} variant="host" class="quiz-lobby-players" />
      </div>

      <HostLobbyControls
        room={room}
        disabled={disabled}
        pending={pending}
        onStart={onStart}
        onChangeGame={onChangeGame}
        onClose={onClose}
      />
    </section>
  );
}
