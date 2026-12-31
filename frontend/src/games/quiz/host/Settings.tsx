import { useEffect, useState } from 'preact/hooks';

import { withPlural } from '../../../base/format';
import type { GameSettingsProps } from '../../../base/gameModule';
import { fetchPacks } from '../api';
import type { PackIssue, PackSummary } from '../types';

function suggestedRounds(pack: PackSummary): number {
  return Math.min(8, pack.question_count);
}

export function QuizSettings({ disabled, submitting, onSubmit }: GameSettingsProps) {
  const [packs, setPacks] = useState<PackSummary[]>([]);
  const [issues, setIssues] = useState<PackIssue[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [rounds, setRounds] = useState('');
  const [seconds, setSeconds] = useState('20');
  const [formError, setFormError] = useState<string | null>(null);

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

  const handleSubmit = (event: Event) => {
    event.preventDefault();
    if (!selectedPack || disabled || submitting) {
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

    onSubmit({
      pack_id: selectedPack.id,
      rounds: roundsValue,
      question_seconds: secondsValue,
    });
  };

  const showForm = !loading && !loadError && packs.length > 0;

  return (
    <>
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
                      disabled={disabled}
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
                disabled={disabled}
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
                disabled={disabled}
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
            disabled={disabled || submitting || !selectedPack}
            aria-busy={submitting}
          >
            {submitting ? (
              <>
                <span class="spinner" aria-hidden="true" />
                Сохраняем…
              </>
            ) : (
              'Показать игрокам'
            )}
          </button>
        </form>
      ) : null}

      {!loading && !loadError && packs.length === 0 ? (
        <>
          <div class="empty-packs">
            В папке <code>materials/quiz/</code> нет готовых наборов. Добавьте туда JSON-файл в
            формате из README — сервер подхватит его без перезапуска.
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
    </>
  );
}
