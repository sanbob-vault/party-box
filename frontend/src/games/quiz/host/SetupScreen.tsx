import { useEffect, useState } from 'preact/hooks';

import { ApiError, createRoom } from '../../../base/api';
import { withPlural } from '../../../base/format';
import { fetchPacks } from '../api';
import { QUIZ_GAME_ID } from '../constants';
import type { PackIssue, PackSummary } from '../types';

interface SetupScreenProps {
  notice: string | null;
  onCreated: (code: string, token: string) => void;
}

function suggestedRounds(pack: PackSummary): number {
  return Math.min(8, pack.question_count);
}

export function SetupScreen({ notice, onCreated }: SetupScreenProps) {
  const [packs, setPacks] = useState<PackSummary[]>([]);
  const [issues, setIssues] = useState<PackIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [rounds, setRounds] = useState('');
  const [seconds, setSeconds] = useState('20');
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setLoadError('');

    fetchPacks()
      .then((data) => {
        if (cancelled) {
          return;
        }
        setPacks(data.packs);
        setIssues(data.errors);
        const first = data.packs[0] ?? null;
        setSelectedId(first ? first.id : null);
        setRounds(first ? String(suggestedRounds(first)) : '');
        setLoading(false);
      })
      .catch((error: unknown) => {
        if (cancelled) {
          return;
        }
        setPacks([]);
        setLoadError(
          error instanceof Error ? error.message : 'Не удалось загрузить список наборов.',
        );
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const selectedPack = packs.find((pack) => pack.id === selectedId) ?? null;

  const selectPack = (pack: PackSummary) => {
    setSelectedId(pack.id);
    setRounds(String(suggestedRounds(pack)));
    setFormError(null);
  };

  const handleSubmit = async (event: Event) => {
    event.preventDefault();
    if (!selectedPack || submitting) {
      return;
    }
    setFormError(null);

    const roundsText = rounds.trim();
    const secondsText = seconds.trim();
    if (!/^\d+$/.test(roundsText)) {
      setFormError(`Число раундов — целое число от 1 до ${selectedPack.question_count}.`);
      return;
    }
    const roundsValue = Number(roundsText);
    if (roundsValue < 1 || roundsValue > selectedPack.question_count) {
      setFormError(`Число раундов — от 1 до ${selectedPack.question_count}.`);
      return;
    }
    if (!/^\d+$/.test(secondsText)) {
      setFormError('Время на вопрос — целое число от 10 до 60 секунд.');
      return;
    }
    const secondsValue = Number(secondsText);
    if (secondsValue < 10 || secondsValue > 60) {
      setFormError('Время на вопрос — от 10 до 60 секунд.');
      return;
    }

    setSubmitting(true);
    try {
      const room = await createRoom(QUIZ_GAME_ID, {
        pack_id: selectedPack.id,
        rounds: roundsValue,
        question_seconds: secondsValue,
      });
      onCreated(room.code, room.host_token);
    } catch (error: unknown) {
      setFormError(
        error instanceof ApiError ? error.message : 'Не удалось создать комнату. Попробуйте ещё раз.',
      );
      setSubmitting(false);
    }
  };

  const showForm = !loading && !loadError && packs.length > 0;

  return (
    <section class="setup">
      <div class="setup-intro">
        <p class="eyebrow">Локальная игра для компании</p>
        <h1 class="hero-title">
          Интерактивный <em>квиз</em>
        </h1>
        <p class="hero-lead">
          Один экран для всей компании, телефоны вместо пультов. Вопросы лежат в JSON-файлах в
          папке materials/quiz — интернет не нужен.
        </p>
        <ol class="setup-steps">
          <li>
            <span class="step-num">01</span>
            <span>
              <strong>Создайте комнату.</strong> Выберите набор и длительность партии.
            </span>
          </li>
          <li>
            <span class="step-num">02</span>
            <span>
              <strong>Позовите игроков.</strong> Они открывают адрес с этого экрана и вводят код.
            </span>
          </li>
          <li>
            <span class="step-num">03</span>
            <span>
              <strong>Ведите партию.</strong> Вопросы сменяются по таймеру или по вашей команде.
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
          <p class="eyebrow">Новая партия</p>
          <h2 class="form-title">Параметры игры</h2>
        </div>

        {loading ? (
          <p class="loading-line" role="status">
            <span class="spinner" aria-hidden="true" />
            Загружаем наборы…
          </p>
        ) : null}

        {loadError ? (
          <div class="error-box" role="alert">
            <p>{loadError}</p>
            <button
              type="button"
              class="btn btn-ghost btn-small"
              onClick={() => setReloadKey((value) => value + 1)}
            >
              Повторить
            </button>
          </div>
        ) : null}

        {showForm ? (
          <form class="setup-form" onSubmit={handleSubmit} noValidate>
            <div class="form-section">
              <div class="form-section-head">
                <span class="field-label" id="pack-label">
                  Набор вопросов
                </span>
                <span class="form-hint">
                  {withPlural(packs.length, 'набор', 'набора', 'наборов')} в materials/quiz
                </span>
              </div>
              <div class="pack-list" role="radiogroup" aria-labelledby="pack-label">
                {packs.map((pack) => {
                  const selected = pack.id === selectedId;
                  return (
                    <label class={`pack-card${selected ? ' is-selected' : ''}`} key={pack.id}>
                      <input
                        type="radio"
                        name="pack"
                        value={pack.id}
                        checked={selected}
                        onChange={() => selectPack(pack)}
                      />
                      <span class="pack-body">
                        <span class="pack-title">{pack.title}</span>
                        <span class="pack-meta">
                          {withPlural(pack.question_count, 'вопрос', 'вопроса', 'вопросов')} ·{' '}
                          <span class="mono">{pack.id}</span>
                        </span>
                      </span>
                    </label>
                  );
                })}
              </div>
            </div>

            {issues.length > 0 ? (
              <div class="issues-panel">
                <h3>Не удалось загрузить</h3>
                <ul class="issue-list">
                  {issues.map((issue, index) => (
                    <li key={`${issue.file}-${index}`}>
                      <strong>{issue.file}</strong> — {issue.message}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div class="setup-fields">
              <label class="field">
                <span class="field-label">Раундов</span>
                <input
                  class="input"
                  type="number"
                  inputMode="numeric"
                  min={1}
                  max={selectedPack?.question_count ?? 1}
                  step={1}
                  value={rounds}
                  onInput={(event) => {
                    setRounds(event.currentTarget.value);
                    setFormError(null);
                  }}
                />
                <span class="field-hint">
                  От 1 до {selectedPack?.question_count ?? 0}. По умолчанию —{' '}
                  {selectedPack ? suggestedRounds(selectedPack) : 0}.
                </span>
              </label>
              <label class="field">
                <span class="field-label">Секунд на вопрос</span>
                <input
                  class="input"
                  type="number"
                  inputMode="numeric"
                  min={10}
                  max={60}
                  step={1}
                  value={seconds}
                  onInput={(event) => {
                    setSeconds(event.currentTarget.value);
                    setFormError(null);
                  }}
                />
                <span class="field-hint">От 10 до 60. По умолчанию — 20.</span>
              </label>
            </div>

            {formError ? (
              <div class="error-box" role="alert">
                {formError}
              </div>
            ) : null}

            <button
              type="submit"
              class="btn btn-primary btn-large btn-block"
              disabled={submitting || !selectedPack}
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
          </form>
        ) : null}

        {!loading && !loadError && packs.length === 0 ? (
          <>
            <div class="empty-packs">
              В папке <code>materials/quiz/</code> нет готовых наборов. Добавьте туда JSON-файл в формате из
              README — сервер подхватит его без перезапуска.
            </div>
            {issues.length > 0 ? (
              <div class="issues-panel">
                <h3>Не удалось загрузить</h3>
                <ul class="issue-list">
                  {issues.map((issue, index) => (
                    <li key={`${issue.file}-${index}`}>
                      <strong>{issue.file}</strong> — {issue.message}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            <button
              type="button"
              class="btn btn-ghost"
              onClick={() => setReloadKey((value) => value + 1)}
            >
              Проверить снова
            </button>
          </>
        ) : null}
      </div>
    </section>
  );
}
