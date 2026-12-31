import { useState } from 'preact/hooks';

import { isLocalhost, withPlural } from '../format';
import type { GameModule } from '../gameModule';
import type { GameSummary, RoomView } from '../types';

interface HostSetupScreenProps {
  view: RoomView;
  games: GameSummary[];
  modules: GameModule[];
  loading: boolean;
  error: string;
  onRetry: () => void;
  disabled: boolean;
  pending: string | null;
  onConfigure: (gameId: string, settings: Record<string, unknown>) => void;
}

export function HostSetupScreen({
  view,
  games,
  modules,
  loading,
  error,
  onRetry,
  disabled,
  pending,
  onConfigure,
}: HostSetupScreenProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const { room } = view;
  const origin = window.location.origin;
  const local = isLocalhost(window.location.hostname);
  const exampleHost = `http://192.168.1.10${window.location.port ? `:${window.location.port}` : ''}/host`;

  const selectedSummary = games.find((game) => game.id === selectedId) ?? null;
  const selectedModule = modules.find((game) => game.id === selectedId) ?? null;

  return (
    <section class="setup">
      <div class="setup-intro">
        <p class="eyebrow">
          Комната {room.code} · {withPlural(room.players.length, 'игрок', 'игрока', 'игроков')}
        </p>
        <h1 class="hero-title">
          Что <em>играем?</em>
        </h1>
        <p class="hero-lead">
          Игроки уже могут подключаться к комнате. Выберите игру и настройте партию — она сразу
          появится у всех в лобби.
        </p>

        <div class="panel setup-room">
          <div class="setup-room-code">
            <span class="join-label">Код комнаты</span>
            <div class="room-code" aria-label={`Код комнаты ${room.code}`}>
              {room.code}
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

        {local ? (
          <div class="warn-panel" role="status">
            <span>
              <strong>Открыто через localhost.</strong> Для телефонов откройте страницу по IP
              компьютера в Wi-Fi, например <code>{exampleHost}</code>. Как узнать IP — в README.
            </span>
          </div>
        ) : null}
      </div>

      <div class="panel setup-panel">
        {selectedSummary && selectedModule ? (
          <>
            <button
              type="button"
              class="btn btn-ghost btn-small setup-back"
              onClick={() => setSelectedId(null)}
              disabled={disabled}
            >
              ← Все игры
            </button>
            <div>
              <p class="eyebrow">Настройки игры</p>
              <h2 class="form-title">{selectedSummary.title}</h2>
              <p class="muted setup-game-desc">{selectedSummary.description}</p>
            </div>
            <selectedModule.Settings
              disabled={disabled}
              submitting={pending === 'room.configure'}
              onSubmit={(settings) => onConfigure(selectedSummary.id, settings)}
            />
          </>
        ) : (
          <>
            <div>
              <p class="eyebrow">Новая партия</p>
              <h2 class="form-title">Выберите игру</h2>
            </div>

            {loading ? (
              <p class="loading-line" role="status">
                <span class="spinner" aria-hidden="true" />
                Загружаем список игр…
              </p>
            ) : null}

            {error ? (
              <div class="error-box" role="alert">
                <p>{error}</p>
                <button type="button" class="btn btn-ghost btn-small" onClick={onRetry}>
                  Повторить
                </button>
              </div>
            ) : null}

            {!loading && !error && games.length > 0 ? (
              <div class="game-list" aria-label="Доступные игры">
                {games.map((game) => {
                  const available = modules.some((module) => module.id === game.id);
                  return (
                    <button
                      type="button"
                      class="game-card"
                      key={game.id}
                      disabled={disabled || !available}
                      onClick={() => setSelectedId(game.id)}
                    >
                      <span class="game-card-head">
                        <span class="game-card-title">{game.title}</span>
                        <span class="meta-chip">
                          от {withPlural(game.min_players, 'игрока', 'игроков', 'игроков')}
                        </span>
                      </span>
                      <span class="game-card-desc">{game.description}</span>
                      {available ? null : (
                        <span class="game-card-warn">
                          Эта версия приложения не умеет показывать эту игру.
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            ) : null}

            {!loading && !error && games.length === 0 ? (
              <div class="empty-packs">
                Сервер не сообщил ни об одной игре. Добавьте игру в реестр и обновите страницу.
              </div>
            ) : null}
          </>
        )}
      </div>
    </section>
  );
}
