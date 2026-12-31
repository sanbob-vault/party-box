import { expect, test } from '@playwright/test';
import type { Browser, BrowserContext, Locator, Page } from '@playwright/test';

const PHONE_VIEWPORT = { width: 360, height: 780 };
const HOST_VIEWPORT = { width: 1280, height: 720 };

interface PlayerSession {
  context: BrowserContext;
  page: Page;
}

async function assertNoHorizontalOverflow(page: Page) {
  const metrics = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(
    metrics.scrollWidth,
    `горизонтальная прокрутка на ${page.url()}: ${metrics.scrollWidth} > ${metrics.clientWidth}`,
  ).toBeLessThanOrEqual(metrics.clientWidth);
}

/**
 * Страница не должна прокручиваться целиком: контент либо помещается,
 * либо прокручивается только внутренняя область экрана.
 */
async function assertNoVerticalScroll(page: Page) {
  const metrics = await page.evaluate(() => {
    const doc = document.documentElement;
    const body = document.body;
    const pageEl = document.querySelector<HTMLElement>('.page');
    return {
      docScroll: doc.scrollHeight,
      docClient: doc.clientHeight,
      bodyScroll: body.scrollHeight,
      bodyClient: body.clientHeight,
      pageScroll: pageEl?.scrollHeight ?? 0,
      pageClient: pageEl?.clientHeight ?? 0,
    };
  });
  expect(
    metrics.docScroll,
    `вертикальная прокрутка документа на ${page.url()}: ${metrics.docScroll} > ${metrics.docClient}`,
  ).toBeLessThanOrEqual(metrics.docClient);
  expect(
    metrics.bodyScroll,
    `вертикальная прокрутка body на ${page.url()}: ${metrics.bodyScroll} > ${metrics.bodyClient}`,
  ).toBeLessThanOrEqual(metrics.bodyClient);
  if (metrics.pageClient > 0) {
    expect(
      metrics.pageScroll,
      `вертикальная прокрутка .page на ${page.url()}: ${metrics.pageScroll} > ${metrics.pageClient}`,
    ).toBeLessThanOrEqual(metrics.pageClient);
  }
}

async function openHost(browser: Browser): Promise<PlayerSession> {
  const context = await browser.newContext({ viewport: HOST_VIEWPORT, locale: 'ru-RU' });
  const page = await context.newPage();
  return { context, page };
}

async function openPlayer(browser: Browser): Promise<PlayerSession> {
  const context = await browser.newContext({ viewport: PHONE_VIEWPORT, locale: 'ru-RU' });
  const page = await context.newPage();
  return { context, page };
}

async function joinPlayer(page: Page, code: string, name: string) {
  await page.goto('/play');
  await page.locator('.join-code-input').fill(code);
  await page.locator('.join-name-input').fill(name);
  await page.getByRole('button', { name: 'Войти в комнату' }).click();
  await expect(page.getByText('Вы вошли как')).toBeVisible();
}

function answerButton(page: Page, text: string): Locator {
  return page.locator('.play-answer').filter({ hasText: text });
}

test('ведущий и два игрока проходят партию, переигрывают и закрывают комнату', async ({
  browser,
}) => {
  const hostSession = await openHost(browser);
  const host = hostSession.page;
  const aliceSession = await openPlayer(browser);
  const alice = aliceSession.page;
  const borisSession = await openPlayer(browser);
  const boris = borisSession.page;

  try {
    // --- Создание комнаты и выбор игры прямо в лобби ---
    await host.goto('/host');
    await expect(host.getByRole('button', { name: 'Создать комнату' })).toBeVisible();
    await expect(host.locator('.landing-games')).toContainText('Квиз');
    await assertNoVerticalScroll(host);
    await host.getByRole('button', { name: 'Создать комнату' }).click();
    await expect(host.locator('.room-code')).toBeVisible();

    const code = (await host.locator('.room-code').innerText()).trim();
    expect(code).toHaveLength(4);
    const origin = new URL(host.url()).origin;
    const invite = `${origin}/play?code=${code}`;
    await expect(host.locator('.address-value')).toHaveText(invite);
    await expect(host.locator('.warn-panel')).toContainText('Открыто через localhost.');
    await host.context().grantPermissions(['clipboard-read', 'clipboard-write']);
    await host.getByRole('button', { name: 'Скопировать ссылку' }).click();
    await expect(host.getByRole('button', { name: 'Скопировано' })).toBeVisible();
    expect(await host.evaluate(() => navigator.clipboard.readText())).toBe(invite);
    await expect(host.getByRole('heading', { name: 'Выберите игру' })).toBeVisible();
    await assertNoHorizontalOverflow(host);
    await assertNoVerticalScroll(host);

    // Ссылка из лобби сразу подставляет код комнаты.
    const linkSession = await openPlayer(browser);
    try {
      await linkSession.page.goto(`/play?code=${code.toLowerCase()}`);
      await expect(linkSession.page.locator('.join-code-input')).toHaveValue(code);
    } finally {
      await linkSession.context.close();
    }

    // Игрок может войти в комнату, пока ведущий ещё выбирает игру.
    await alice.goto('/play');
    await expect(alice.getByRole('button', { name: 'Войти в комнату' })).toBeVisible();
    await assertNoVerticalScroll(alice);
    await alice.locator('.join-code-input').fill('ZZZZ');
    await alice.locator('.join-name-input').fill('Аня');
    await alice.getByRole('button', { name: 'Войти в комнату' }).click();
    await expect(alice.getByRole('alert')).toContainText('Комната не найдена');
    await assertNoHorizontalOverflow(alice);
    await assertNoVerticalScroll(alice);

    await alice.locator('.join-code-input').fill(code.toLowerCase());
    await alice.getByRole('button', { name: 'Войти в комнату' }).click();
    await expect(alice.getByText('Вы вошли как')).toBeVisible();
    await expect(alice.locator('.play-player-name')).toHaveText(['Аня']);
    await expect(alice.getByRole('heading', { name: 'Игра ещё не выбрана' })).toBeVisible();
    await expect(
      alice.getByText('Ведущий выбирает игру. Как только выберет, здесь появится описание.'),
    ).toBeVisible();
    await assertNoVerticalScroll(alice);

    // --- Настройка квиза в лобби ---
    await expect(host.locator('.game-card')).toHaveCount(1);
    await host.locator('.game-card').filter({ hasText: 'Квиз' }).click();
    await expect(host.locator('.pack-card')).toHaveCount(2);
    await expect(host.locator('.issues-panel')).toContainText('broken.json');
    await expect(host.locator('.issues-panel')).toContainText(
      'answer должен совпадать с одним из вариантов',
    );
    await assertNoVerticalScroll(host);

    await host.locator('.pack-card').filter({ hasText: 'Тестовый квиз' }).click();
    const roundsInput = host.locator('.setup-fields input[type="number"]').nth(0);
    const secondsInput = host.locator('.setup-fields input[type="number"]').nth(1);
    await expect(roundsInput).toHaveValue('4');

    await roundsInput.fill('99');
    await host.getByRole('button', { name: 'Показать игрокам' }).click();
    await expect(host.getByRole('alert')).toContainText('Число раундов — от 1 до 4.');
    await expect(host.locator('.lobby-title')).toHaveCount(0);

    await roundsInput.fill('2');
    await secondsInput.fill('15');
    await host.getByRole('button', { name: 'Показать игрокам' }).click();
    await expect(host.locator('.lobby-title')).toHaveText('Тестовый квиз');
    await expect(host.locator('.quiz-lobby-host')).toBeVisible();
    await expect(alice.locator('.quiz-lobby-play')).toBeVisible();
    await expect(host.locator('.room-code')).toHaveText(code);
    await expect(host.locator('.address-value')).toHaveText(invite);
    await expect(host.locator('.footer-hint')).toContainText('Минимум для старта — 2 игрока');
    await expect(host.getByRole('button', { name: 'Начать игру' })).toBeDisabled();
    await expect(host.locator('.player-chip')).toHaveCount(1);
    await expect(alice.locator('.play-title')).toHaveText('Тестовый квиз');
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);

    await boris.goto('/play');
    await boris.locator('.join-code-input').fill(code);
    await boris.locator('.join-name-input').fill('аня');
    await boris.getByRole('button', { name: 'Войти в комнату' }).click();
    await expect(boris.getByRole('alert')).toContainText('Это имя уже занято');

    await boris.locator('.join-name-input').fill('Борис');
    await boris.getByRole('button', { name: 'Войти в комнату' }).click();
    await expect(boris.getByText('Вы вошли как')).toBeVisible();
    await expect(boris.locator('.play-title')).toHaveText('Тестовый квиз');
    await expect(host.locator('.player-chip')).toHaveCount(2);
    await expect(host.getByRole('button', { name: 'Начать игру' })).toBeEnabled();
    await expect(alice.getByText('Все на месте. Ждём, пока ведущий начнёт игру…')).toBeVisible();
    await expect(alice.locator('.play-player-name')).toHaveText(['Аня', 'Борис']);
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);

    // --- Вопрос 1: старт, отказ опоздавшему, ответ и перезагрузки ---
    await host.getByRole('button', { name: 'Начать игру' }).click();
    await expect(host.getByText('Вопрос 1 из 2')).toBeVisible();
    await expect(host.locator('.question-prompt')).toHaveText(
      'Какой город является столицей Франции?',
    );
    await expect(host.locator('.option-card')).toHaveCount(4);
    await expect(host.locator('.option-card.is-correct')).toHaveCount(0);
    await expect(host.locator('.option-count')).toHaveCount(0);
    await expect(host.getByText('Пояснение')).toHaveCount(0);

    for (const player of [alice, boris]) {
      await expect(player.getByText('Вопрос 1 из 2')).toBeVisible();
      await expect(player.locator('.play-answer')).toHaveCount(4);
      await expect(player.locator('.play-result-option')).toHaveCount(0);
      await expect(player.locator('.result-banner')).toHaveCount(0);
      await expect(player.getByText('Пояснение')).toHaveCount(0);
      await expect(player.getByText('Париж — столица Франции.')).toHaveCount(0);
      await expect(player.getByText('Какая планета самая большая в Солнечной системе?')).toHaveCount(0);
    }
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    const lateSession = await openPlayer(browser);
    try {
      await lateSession.page.goto('/play');
      await lateSession.page.locator('.join-code-input').fill(code);
      await lateSession.page.locator('.join-name-input').fill('Вика');
      await lateSession.page.getByRole('button', { name: 'Войти в комнату' }).click();
      await expect(lateSession.page.getByRole('alert')).toContainText(
        'Игра уже идёт. Новых игроков можно добавить только в лобби',
      );
    } finally {
      await lateSession.context.close();
    }

    await answerButton(alice, 'Париж').click();
    await expect(alice.locator('.play-answer.is-accepted')).toContainText('Париж');
    await expect(alice.getByText('Ответ принят. Ждём остальных…')).toBeVisible();
    const disabledFlags = await alice
      .locator('.play-answer')
      .evaluateAll((buttons) => buttons.map((button) => (button as HTMLButtonElement).disabled));
    expect(disabledFlags).toEqual([true, true, true, true]);
    await expect(alice.locator('.result-banner')).toHaveCount(0);

    // Чужой выбор не виден второму игроку до вскрытия.
    await expect(boris.locator('.play-answer.is-accepted')).toHaveCount(0);
    await expect(boris.locator('.play-answer').first()).toBeEnabled();
    for (const player of [alice, boris]) {
      await expect(player.locator('.play-result-option')).toHaveCount(0);
      await expect(player.getByText('Вопрос 2 из 2')).toHaveCount(0);
    }

    const hostAnswered = host.locator('.answered-text');
    await expect(hostAnswered).toContainText('1');
    await expect(hostAnswered).toContainText('из 2');
    await expect(host.locator('.option-card.is-correct')).toHaveCount(0);

    // Перезагрузка ведущего и игрока возвращает тот же экран и зафиксированный ответ.
    await host.reload();
    await expect(host.getByText('Вопрос 1 из 2')).toBeVisible();
    await expect(host.locator('.question-prompt')).toHaveText(
      'Какой город является столицей Франции?',
    );
    await expect(host.locator('.answered-text')).toContainText('1');
    await expect(host.getByRole('button', { name: 'Показать ответ' })).toBeEnabled();

    await alice.reload();
    await expect(alice.locator('.play-answer.is-accepted')).toContainText('Париж');
    await expect(alice.getByText('Ответ принят. Ждём остальных…')).toBeVisible();
    await expect(alice.locator('.play-answer').nth(1)).toBeDisabled();
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);

    // --- Вскрытие вопроса 1 ---
    await answerButton(boris, 'Лондон').click();

    await expect(host.locator('.option-card.is-correct')).toContainText('Париж');
    await expect(host.locator('.option-card.is-correct .option-count')).toHaveText('1 ответ');
    await expect(
      host.locator('.option-card.is-wrong').filter({ hasText: 'Лондон' }).locator('.option-count'),
    ).toHaveText('1 ответ');
    await expect(host.locator('.note-card')).toContainText(
      'Париж — столица Франции.',
    );
    await expect(host.locator('.answer-callout')).toContainText('Париж');
    await expect(host.locator('.score-row').filter({ hasText: 'Аня' })).toContainText('1');
    await expect(host.locator('.score-row').filter({ hasText: 'Борис' })).toContainText('0');

    await expect(alice.locator('.result-banner')).toContainText('Верно!');
    await expect(alice.locator('.result-banner')).toContainText('+1 балл');
    await expect(alice.locator('.play-result-option.is-correct')).toContainText('Париж');
    await expect(alice.locator('.play-result-option.is-correct')).toContainText(
      'Ваш ответ · верно',
    );
    await expect(alice.locator('.score-row.is-you')).toContainText('1');

    await expect(boris.locator('.result-banner')).toContainText('Не угадали');
    await expect(boris.locator('.play-result-option.is-correct')).toContainText(
      'Правильный ответ',
    );
    await expect(boris.locator('.play-result-option.is-wrong')).toContainText('Ваш выбор');
    await expect(boris.locator('.play-result-option.is-wrong')).toContainText('Лондон');
    await expect(boris.getByText('Какая планета самая большая в Солнечной системе?')).toHaveCount(0);
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoHorizontalOverflow(boris);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    // --- Вопрос 2: ведущий листает, затем работает таймер вскрытия ---
    await host.getByRole('button', { name: 'Следующий вопрос' }).click();
    for (const page of [host, alice, boris]) {
      await expect(page.getByText('Вопрос 2 из 2')).toBeVisible();
      await expect(page.getByText('Какая планета самая большая в Солнечной системе?')).toBeVisible();
      await expect(page.locator('.note-card')).toHaveCount(0);
      await expect(page.locator('.option-card.is-correct')).toHaveCount(0);
      await expect(page.locator('.result-banner')).toHaveCount(0);
    }
    await expect(host.locator('.answered-text')).toContainText('0');
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    await answerButton(alice, 'Юпитер').click();
    await expect(alice.locator('.play-answer.is-accepted')).toContainText('Юпитер');
    await answerButton(boris, 'Марс').click();

    await expect(host.locator('.option-card.is-correct')).toContainText('Юпитер');
    await expect(host.locator('.note-card')).toContainText('Юпитер — газовый гигант и самая большая планета.');
    await expect(host.locator('.score-row').filter({ hasText: 'Аня' })).toContainText('2');
    await expect(alice.locator('.result-banner')).toContainText('Верно!');
    await expect(boris.locator('.result-banner')).toContainText('Не угадали');
    await expect(alice.locator('.play-result-option.is-correct')).toContainText('Юпитер');

    // Вскрытие длится 5 секунд и само сменяется финалом.
    await expect(host.getByRole('heading', { name: 'Финал' })).toBeVisible({ timeout: 9_000 });
    await expect(alice.getByRole('heading', { name: 'Финал' })).toBeVisible();
    await expect(boris.getByRole('heading', { name: 'Финал' })).toBeVisible();

    await expect(host.locator('.winners-names')).toHaveText('Аня');
    await expect(host.locator('.winners-line')).toContainText('2 очка');
    await expect(host.locator('.final-row')).toHaveCount(2);
    await expect(host.locator('.final-row.is-leader')).toContainText('Аня');
    await expect(host.locator('.final-row.is-leader')).toContainText('2');

    await expect(alice.locator('.play-result-card')).toContainText('Вы победили!');
    await expect(alice.locator('.your-score-number')).toHaveText('2');
    await expect(alice.locator('.play-place')).toHaveText('Ваше место: 1 из 2');
    await expect(alice.locator('.score-row.is-you')).toContainText('2');

    await expect(boris.locator('.play-result-card')).toContainText('Победитель: Аня');
    await expect(boris.locator('.your-score-number')).toHaveText('0');
    await expect(boris.locator('.play-place')).toHaveText('Ваше место: 2 из 2');
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoHorizontalOverflow(boris);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    // --- Сыграть ещё раз: та же игра и те же игроки ---
    await host.getByRole('button', { name: 'Сыграть ещё' }).click();
    await expect(host.locator('.lobby-title')).toHaveText('Тестовый квиз');
    await expect(host.locator('.room-code')).toHaveText(code);
    await expect(host.locator('.player-chip')).toHaveCount(2);
    for (const page of [alice, boris]) {
      await expect(page.getByText('Вы вошли как')).toBeVisible();
      await expect(page.locator('.play-title')).toHaveText('Тестовый квиз');
    }

    // --- Сменить игру: та же комната и игроки, снова выбор игры ---
    await host.getByRole('button', { name: 'Сменить игру' }).click();
    await expect(host.getByRole('heading', { name: 'Выберите игру' })).toBeVisible();
    await expect(host.locator('.room-code')).toHaveText(code);
    await expect(host.locator('.setup-intro .eyebrow')).toContainText('2 игрока');
    await assertNoVerticalScroll(host);
    for (const page of [alice, boris]) {
      await expect(page.getByRole('heading', { name: 'Игра ещё не выбрана' })).toBeVisible();
    }

    await host.locator('.game-card').filter({ hasText: 'Квиз' }).click();
    await host.locator('.pack-card').filter({ hasText: 'Тестовый квиз' }).click();
    await host.locator('.setup-fields input[type="number"]').nth(0).fill('2');
    await host.locator('.setup-fields input[type="number"]').nth(1).fill('15');
    await host.getByRole('button', { name: 'Показать игрокам' }).click();
    await expect(host.locator('.lobby-title')).toHaveText('Тестовый квиз');
    await expect(host.locator('.player-chip')).toHaveCount(2);
    for (const page of [alice, boris]) {
      await expect(page.locator('.play-title')).toHaveText('Тестовый квиз');
    }

    const vikaSession = await openPlayer(browser);
    try {
      await joinPlayer(vikaSession.page, code, 'Вика');
      await expect(host.locator('.player-chip')).toHaveCount(3);
      await expect(alice.locator('.play-player-name')).toHaveText(['Аня', 'Борис', 'Вика']);

      await host.getByRole('button', { name: 'Начать игру' }).click();
      await expect(host.getByText('Вопрос 1 из 2')).toBeVisible();
      await expect(vikaSession.page.locator('.play-answer')).toHaveCount(4);

      // --- Закрытие комнаты посреди партии ---
      host.once('dialog', (dialog) => dialog.accept());
      await host.getByRole('button', { name: 'Закрыть комнату' }).click();
      await expect(host.getByRole('heading', { name: 'Комната закрыта' })).toBeVisible();
      await assertNoVerticalScroll(host);
      for (const page of [alice, boris, vikaSession.page]) {
        await expect(page.getByRole('heading', { name: 'Комната закрыта' })).toBeVisible();
        await expect(page.getByText('Ведущий закрыл комнату. Спасибо за игру!')).toBeVisible();
        await assertNoVerticalScroll(page);
      }

      await host.getByRole('button', { name: 'Создать новую комнату' }).click();
      await expect(host.getByRole('button', { name: 'Создать комнату' })).toBeVisible();

      await alice.getByRole('button', { name: 'Войти в другую комнату' }).click();
      await expect(alice.getByRole('button', { name: 'Войти в комнату' })).toBeVisible();
      await alice.locator('.join-code-input').fill(code);
      await alice.locator('.join-name-input').fill('Гоша');
      await alice.getByRole('button', { name: 'Войти в комнату' }).click();
      await expect(alice.getByRole('alert')).toContainText('Комната не найдена');
    } finally {
      await vikaSession.context.close();
    }
  } finally {
    await hostSession.context.close();
    await aliceSession.context.close();
    await borisSession.context.close();
  }
});

test('длинные тексты и шесть вариантов не ломают вёрстку', async ({ browser }) => {
  const hostSession = await openHost(browser);
  const host = hostSession.page;
  const aliceSession = await openPlayer(browser);
  const alice = aliceSession.page;
  const borisSession = await openPlayer(browser);
  const boris = borisSession.page;

  try {
    await host.goto('/host');
    await host.getByRole('button', { name: 'Создать комнату' }).click();
    await expect(host.locator('.room-code')).toBeVisible();
    const code = (await host.locator('.room-code').innerText()).trim();
    await assertNoHorizontalOverflow(host);
    await assertNoVerticalScroll(host);

    await host.locator('.game-card').filter({ hasText: 'Квиз' }).click();
    await host
      .locator('.pack-card')
      .filter({ hasText: 'Очень длинный квиз' })
      .click();
    const roundsInput = host.locator('.setup-fields input[type="number"]').nth(0);
    await expect(roundsInput).toHaveValue('1');
    await assertNoHorizontalOverflow(host);
    await assertNoVerticalScroll(host);

    await host.getByRole('button', { name: 'Показать игрокам' }).click();
    await expect(host.locator('.lobby-title')).toHaveText(
      'Очень длинный квиз для проверки вёрстки на большом экране и телефоне',
    );
    await expect(host.locator('.room-code')).toHaveText(code);
    await assertNoHorizontalOverflow(host);
    await assertNoVerticalScroll(host);

    await joinPlayer(alice, code, 'Александра Оченьдлинная');
    await joinPlayer(boris, code, 'Борис');
    await expect(host.locator('.player-chip')).toHaveCount(2);
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);

    await host.getByRole('button', { name: 'Начать игру' }).click();
    await expect(host.getByText('Вопрос 1 из 1')).toBeVisible();
    await expect(host.locator('.question-prompt')).toContainText('В этот вечер мы решили проверить');
    await expect(host.locator('.option-card')).toHaveCount(6);
    await expect(host.locator('.option-card').last()).toContainText(
      'Шестой, самый последний длинный вариант',
    );
    await expect(alice.locator('.play-answer')).toHaveCount(6);
    await expect(alice.locator('.play-prompt')).toContainText('В этот вечер мы решили проверить');
    await expect(alice.locator('.play-answer').last()).toContainText(
      'Шестой, самый последний длинный вариант',
    );
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoHorizontalOverflow(boris);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    await alice.locator('.play-answer').first().click();
    await expect(alice.locator('.play-answer.is-accepted')).toBeVisible();
    await boris.locator('.play-answer').first().click();
    await expect(boris.locator('.result-banner')).toContainText('Верно!');

    await expect(host.locator('.option-card.is-correct')).toContainText(
      'Очень длинный вариант ответа номер один',
    );
    await expect(host.locator('.option-card.is-correct .option-count')).toHaveText('2 ответа');
    await expect(host.locator('.note-card')).toContainText('Это длинное пояснение к вопросу');
    await expect(alice.locator('.note-card')).toContainText('Это длинное пояснение к вопросу');
    await expect(alice.locator('.result-banner')).toContainText('Верно!');
    await expect(alice.locator('.play-result-option')).toHaveCount(6);
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoHorizontalOverflow(boris);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    await expect(host.getByRole('heading', { name: 'Финал' })).toBeVisible({ timeout: 9_000 });
    await expect(alice.getByRole('heading', { name: 'Финал' })).toBeVisible();
    await assertNoHorizontalOverflow(host);
    await assertNoHorizontalOverflow(alice);
    await assertNoHorizontalOverflow(boris);
    await assertNoVerticalScroll(host);
    await assertNoVerticalScroll(alice);
    await assertNoVerticalScroll(boris);

    // «Выбрать другую игру» из финала возвращает к выбору с теми же игроками.
    await host.getByRole('button', { name: 'Выбрать другую игру' }).click();
    await expect(host.getByRole('heading', { name: 'Выберите игру' })).toBeVisible();
    await expect(host.locator('.room-code')).toHaveText(code);
    for (const page of [alice, boris]) {
      await expect(page.getByRole('heading', { name: 'Игра ещё не выбрана' })).toBeVisible();
    }
    await assertNoHorizontalOverflow(host);
    await assertNoVerticalScroll(host);
  } finally {
    await hostSession.context.close();
    await aliceSession.context.close();
    await borisSession.context.close();
  }
});

test('устаревшие сохранённые сессии возвращают к понятному экрану входа', async ({ browser }) => {
  const hostContext = await browser.newContext({ viewport: HOST_VIEWPORT, locale: 'ru-RU' });
  const host = await hostContext.newPage();
  const playerContext = await browser.newContext({ viewport: PHONE_VIEWPORT, locale: 'ru-RU' });
  const player = await playerContext.newPage();

  try {
    await host.goto('/host');
    await host.evaluate(() => {
      localStorage.setItem(
        'quiz.host.v1',
        JSON.stringify({ code: 'NOPE', token: 'stale-host-token' }),
      );
    });
    await host.reload();
    await expect(host.locator('.warn-panel')).toContainText('Комната не найдена или сессия устарела');
    await expect(host.getByRole('button', { name: 'Создать комнату' })).toBeVisible();
    await expect
      .poll(() => host.evaluate(() => localStorage.getItem('quiz.host.v1')))
      .toBeNull();

    await player.goto('/play');
    await player.evaluate(() => {
      localStorage.setItem(
        'quiz.player.v1',
        JSON.stringify({ code: 'NOPE', token: 'stale-player-token', playerId: 'p1', name: 'Гоша' }),
      );
    });
    await player.reload();
    await expect(player.locator('.warn-panel')).toContainText(
      'Комната не найдена или сессия устарела',
    );
    await expect(player.getByRole('button', { name: 'Войти в комнату' })).toBeVisible();
    await expect
      .poll(() => player.evaluate(() => localStorage.getItem('quiz.player.v1')))
      .toBeNull();
    await assertNoHorizontalOverflow(player);
    await assertNoVerticalScroll(player);
  } finally {
    await hostContext.close();
    await playerContext.close();
  }
});
