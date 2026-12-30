import { isLocalhost, secondsLabel, withPlural } from '../shared/format';
import type { LobbyView } from '../shared/types';
import type { HostCommand } from './commands';

interface LobbyScreenProps {
  view: LobbyView;
  disabled: boolean;
  pending: HostCommand | null;
  onCommand: (command: HostCommand) => void;
  onClose: () => void;
}

const AVATAR_COLORS = ['#f4b860', '#86b6de', '#82d3aa', '#e8a0b3', '#c9abe9', '#ecd07c'];

function initial(name: string): string {
  const chars = Array.from(name.trim());
  return chars.length > 0 ? chars[0].toUpperCase() : '?';
}

export function LobbyScreen({ view, disabled, pending, onCommand, onClose }: LobbyScreenProps) {
  const origin = window.location.origin;
  const local = isLocalhost(window.location.hostname);
  const exampleHost = `http://192.168.1.10${window.location.port ? `:${window.location.port}` : ''}/host`;
  const canStart = view.players.length >= view.min_players;
  const busy = disabled || pending !== null;

  return (
    <section class="lobby">
      {local ? (
        <div class="warn-panel" role="status">
          <span>
            <strong>Открыто через localhost.</strong> Для телефонов откройте страницу по IP
            компьютера в Wi-Fi, например <code>{exampleHost}</code>. Как узнать IP — в README.
          </span>
        </div>
      ) : null}

      <div class="lobby-grid">
        <div class="panel join-panel">
          <div>
            <p class="eyebrow">Комната открыта</p>
            <h1 class="lobby-title">{view.title}</h1>
            <div class="lobby-meta">
              <span class="meta-chip">
                {withPlural(view.settings.rounds, 'раунд', 'раунда', 'раундов')}
              </span>
              <span class="meta-chip">
                {secondsLabel(view.settings.question_seconds)} на вопрос
              </span>
              {typeof view.question_count === 'number' ? (
                <span class="meta-chip">
                  {withPlural(view.question_count, 'вопрос', 'вопроса', 'вопросов')} в наборе
                </span>
              ) : null}
            </div>
          </div>

          <div class="join-code-block">
            <span class="join-label">Код комнаты</span>
            <div class="room-code" aria-label={`Код комнаты ${view.code}`}>
              {view.code}
            </div>
          </div>

          <div class="join-address">
            <span class="join-label">Страница для телефонов</span>
            <div class="address-value">{origin}/play</div>
            <p class="join-hint">
              Откройте её на телефоне и введите код комнаты. Телефон и этот компьютер должны быть
              в одной сети Wi-Fi.
            </p>
          </div>
        </div>

        <div class="panel players-panel">
          <div class="panel-head">
            <h2>Игроки</h2>
            <span class="badge" aria-label={`Игроков: ${view.players.length}`}>
              {view.players.length}
            </span>
          </div>

          {view.players.length === 0 ? (
            <div class="empty-state">
              <strong>Пока никого</strong>
              <span>Игроки вводят код комнаты на странице /play — они появятся здесь сразу.</span>
            </div>
          ) : (
            <ul class="player-list" aria-label="Подключившиеся игроки">
              {view.players.map((player, index) => (
                <li class="player-chip" key={player.id}>
                  <span
                    class="player-avatar"
                    aria-hidden="true"
                    style={{ background: AVATAR_COLORS[index % AVATAR_COLORS.length] }}
                  >
                    {initial(player.name)}
                  </span>
                  <span class="player-name">{player.name}</span>
                </li>
              ))}
            </ul>
          )}

          <p class="players-tip">
            Ведущий тоже может играть с телефона — просто введите код комнаты на своём устройстве.
          </p>
        </div>
      </div>

      <footer class="lobby-footer">
        <button
          type="button"
          class="btn btn-danger btn-small"
          onClick={onClose}
          disabled={busy}
        >
          Закрыть комнату
        </button>
        <div class="footer-group">
          <span class={canStart ? 'footer-hint is-ready' : 'footer-hint'}>
            {canStart
              ? 'Все на месте — можно начинать'
              : `Минимум для старта — ${withPlural(view.min_players, 'игрок', 'игрока', 'игроков')}`}
          </span>
          <button
            type="button"
            class="btn btn-primary btn-large"
            onClick={() => onCommand('start')}
            disabled={!canStart || busy}
            aria-busy={pending === 'start'}
          >
            {pending === 'start' ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Запускаем…
              </>
            ) : (
              'Начать игру'
            )}
          </button>
        </div>
      </footer>
    </section>
  );
}
