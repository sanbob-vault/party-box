import { withPlural } from '../format';

interface LobbyWaitingLineProps {
  playersCount: number;
  minPlayers: number | null;
  class?: string;
}

export function LobbyWaitingLine({
  playersCount,
  minPlayers,
  class: className,
}: LobbyWaitingLineProps) {
  const enough = minPlayers !== null && playersCount >= minPlayers;
  const text = enough
    ? 'Все на месте. Ждём, пока ведущий начнёт игру…'
    : minPlayers !== null
      ? `Ждём остальных игроков. Для старта нужно минимум ${withPlural(minPlayers, 'игрок', 'игрока', 'игроков')}.`
      : 'Ждём, пока ведущий начнёт игру…';
  const lineClass = ['waiting-line', className].filter(Boolean).join(' ');

  return (
    <div class={lineClass} role="status">
      <span class="spinner" aria-hidden="true" />
      <span>{text}</span>
    </div>
  );
}
