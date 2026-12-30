import { useState } from 'preact/hooks';

import { ApiError, joinRoom } from '../shared/api';
import { normalizeRoomCodeInput } from '../shared/format';

export interface PlayerSession {
  code: string;
  token: string;
  playerId: string;
  name: string;
}

interface JoinScreenProps {
  initialCode: string;
  notice: string | null;
  onJoined: (session: PlayerSession) => void;
}

export function JoinScreen({ initialCode, notice, onJoined }: JoinScreenProps) {
  const [code, setCode] = useState(initialCode);
  const [name, setName] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (event: Event) => {
    event.preventDefault();
    if (submitting) {
      return;
    }
    setError(null);

    const normalizedCode = normalizeRoomCodeInput(code);
    const displayName = name.trim().replace(/\s+/g, ' ');
    if (normalizedCode.length !== 4) {
      setError('Введите код комнаты из 4 символов.');
      return;
    }
    if (displayName.length < 1 || displayName.length > 24) {
      setError('Введите имя — от 1 до 24 символов.');
      return;
    }

    setSubmitting(true);
    try {
      const result = await joinRoom(normalizedCode, displayName);
      onJoined({
        code: normalizedCode,
        token: result.player_token,
        playerId: result.player_id,
        name: displayName,
      });
    } catch (caught: unknown) {
      if (caught instanceof ApiError && caught.status === 404) {
        setError('Комната не найдена. Проверьте код на экране ведущего.');
      } else if (caught instanceof ApiError) {
        setError(caught.message);
      } else {
        setError('Не удалось войти. Попробуйте ещё раз.');
      }
      setSubmitting(false);
    }
  };

  return (
    <section class="join-screen">
      <div class="join-hero">
        <p class="eyebrow">Вход в игру</p>
        <h1 class="join-title">
          Ваш телефон — <em>пульт</em>
        </h1>
        <p class="join-lead">
          Введите код комнаты с экрана ведущего и своё имя. Вопросы и варианты появятся здесь.
        </p>
      </div>

      <div class="panel join-card">
        {notice ? (
          <div class="warn-panel" role="status">
            {notice}
          </div>
        ) : null}

        <form class="join-form" onSubmit={handleSubmit} noValidate>
          <label class="field">
            <span class="field-label">Код комнаты</span>
            <input
              class="input join-code-input"
              type="text"
              value={code}
              onInput={(event) => {
                setCode(normalizeRoomCodeInput(event.currentTarget.value));
                setError(null);
              }}
              placeholder="ABCD"
              maxLength={4}
              autoCapitalize="characters"
              autoComplete="off"
              autoCorrect="off"
              spellcheck={false}
              enterKeyHint="next"
            />
          </label>

          <label class="field">
            <span class="field-label">Ваше имя</span>
            <input
              class="input join-name-input"
              type="text"
              value={name}
              onInput={(event) => {
                setName(event.currentTarget.value);
                setError(null);
              }}
              placeholder="Как вас зовут?"
              maxLength={24}
              autoComplete="nickname"
              enterKeyHint="done"
            />
            <span class="field-hint">От 1 до 24 символов, имя должно быть уникальным в комнате.</span>
          </label>

          {error ? (
            <div class="error-box" role="alert">
              {error}
            </div>
          ) : null}

          <button
            type="submit"
            class="btn btn-primary btn-large btn-block"
            disabled={submitting}
            aria-busy={submitting}
          >
            {submitting ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Входим…
              </>
            ) : (
              'Войти в комнату'
            )}
          </button>
        </form>
      </div>

      <p class="join-footnote">
        Код комнаты — четыре символа на большом экране. Если вы уже входили с этого телефона, игра
        откроется сама.
      </p>
    </section>
  );
}
