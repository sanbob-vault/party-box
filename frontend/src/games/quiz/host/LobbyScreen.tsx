import { secondsLabel, withPlural } from '../../../base/format';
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
    <section class="lobby quiz-lobby quiz-lobby-host">
      <LocalhostNotice />

      <div class="lobby-grid">
        <div class="panel join-panel">
          <div>
            <p class="eyebrow">Комната открыта</p>
            <h1 class="lobby-title">{data.title}</h1>
            <div class="lobby-meta">
              <span class="meta-chip">
                {withPlural(data.settings.rounds, 'раунд', 'раунда', 'раундов')}
              </span>
              <span class="meta-chip">
                {secondsLabel(data.settings.question_seconds)} на вопрос
              </span>
              <span class="meta-chip">
                {withPlural(data.question_count, 'вопрос', 'вопроса', 'вопросов')} в наборе
              </span>
            </div>
          </div>

          <RoomInvite code={room.code} />
        </div>

        <PlayersPanel room={room} variant="host" />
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
