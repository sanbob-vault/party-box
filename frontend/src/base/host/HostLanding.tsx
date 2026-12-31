import { useState } from 'preact/hooks';

import { ApiError, createRoom } from '../api';
import { withPlural } from '../format';
import type { GameSummary } from '../types';

interface HostLandingProps {
  notice: string | null;
  games: GameSummary[];
  gamesLoading: boolean;
  gamesError: string;
  onRetryGames: () => void;
  onCreated: (code: string, token: string) => void;
}

export function HostLanding({
  notice,
  games,
  gamesLoading,
  gamesError,
  onRetryGames,
  onCreated,
}: HostLandingProps) {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCreate = async () => {
    if (submitting) {
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const room = await createRoom();
      onCreated(room.code, room.host_token);
    } catch (caught: unknown) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : 'Не удалось создать комнату. Попробуйте ещё раз.',
      );
      setSubmitting(false);
    }
  };

  return (
    <section class="setup">
      <div class="setup-intro">
        <p class="eyebrow">Локальные игры для компании</p>
        <h1 class="hero-title">
          Вечер в <em>одной комнате</em>
        </h1>
        <p class="hero-lead">
          Компьютер показывает общий экран, телефоны превращаются в пульты. Создайте комнату и
          выберите игру — после финала можно сразу запустить следующую с теми же игроками.
        </p>
        <ol class="setup-steps">
          <li>
            <span class="step-num">01</span>
            <span>
              <strong>Создайте комнату.</strong> Игроки подключаются по коду и ссылке.
            </span>
          </li>
          <li>
            <span class="step-num">02</span>
            <span>
              <strong>Выберите игру.</strong> Настройте партию прямо в лобби.
            </span>
          </li>
          <li>
            <span class="step-num">03</span>
            <span>
              <strong>Играйте и меняйте игру.</strong> Игроки и код комнаты остаются на месте.
            </span>
          </li>
        </ol>
      </div>

      <div class="panel setup-panel">
        {notice ? (
          <div class="warn-panel" role="status">
            {notice}
          </div>
        ) : null}

        <div>
          <p class="eyebrow">Новая комната</p>
          <h2 class="form-title">Начать вечер</h2>
        </div>

        {gamesLoading ? (
          <p class="loading-line" role="status">
            <span class="spinner" aria-hidden="true" />
            Загружаем список игр…
          </p>
        ) : null}

        {gamesError ? (
          <div class="error-box" role="alert">
            <p>{gamesError}</p>
            <button type="button" class="btn btn-ghost btn-small" onClick={onRetryGames}>
              Повторить
            </button>
          </div>
        ) : null}

        {!gamesLoading && !gamesError && games.length > 0 ? (
          <div class="form-section">
            <span class="field-label">Доступные игры</span>
            <ul class="landing-games">
              {games.map((game) => (
                <li key={game.id}>
                  <span class="landing-game-head">
                    <strong>{game.title}</strong>
                    <span class="form-hint">
                      от {withPlural(game.min_players, 'игрока', 'игроков', 'игроков')}
                    </span>
                  </span>
                  <span class="landing-game-desc">{game.description}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        {!gamesLoading && !gamesError && games.length === 0 ? (
          <div class="empty-packs">
            В приложении пока нет доступных игр. Комнату создать можно, но выбрать будет нечего.
          </div>
        ) : null}

        {error ? (
          <div class="error-box" role="alert">
            {error}
          </div>
        ) : null}

        <button
          type="button"
          class="btn btn-primary btn-large btn-block"
          onClick={handleCreate}
          disabled={submitting}
          aria-busy={submitting}
        >
          {submitting ? (
            <>
              <span class="spinner" aria-hidden="true" />
              Создаём комнату…
            </>
          ) : (
            'Создать комнату'
          )}
        </button>
      </div>
    </section>
  );
}
