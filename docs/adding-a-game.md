# Как добавить новую игру

База ничего не знает о правилах конкретных игр. Игра подключается в двух местах:
описание для бэкенда и модуль интерфейса для фронтенда. Идентификатор игры
(`id`) должен совпадать с обеих сторон.

Готовый минимальный пример лежит в `backend/src/backend/games/_template/` и
`frontend/src/games/_template/`. Он не зарегистрирован в приложении, но его
проверяют `backend/tests/test_game_template.py` и `npm run typecheck`, поэтому
шаблон остаётся рабочим. Проще всего скопировать эти папки и переименовать игру.

## Как устроена комната

1. Ведущий создаёт пустую комнату: `POST /api/rooms`. Игроки могут входить в неё
   сразу, пока комната в фазе `lobby`.
2. В лобби ведущий выбирает игру и её настройки командой WebSocket
   `room.configure`: `{ "type": "room.configure", "game_id": "<id>", "settings": {...} }`.
   Бэкенд проверяет настройки через `validate_settings`, сохраняет их и рассылает
   всем новое состояние (`lobby` — результат `lobby_view`).
3. `room.start` запускает партию: база передаёт игроков в `create_session`.
4. Во время партии ведущий шлёт `game.<action>` — они попадают в
   `host_command(action, payload, now)`, игроки — в
   `player_command(player_id, action, payload, now)`. Идентификатор игрока база
   берёт из его подключения, а не из тела сообщения.
5. После финала ведущий может:
   - `room.play_again` — вернуться в лобби с той же игрой и настройками;
   - `room.clear_game` — вернуться к выбору игры, сохранив код и игроков;
   - `room.close` — закрыть комнату.
6. Сервер присылает клиентам полные снимки состояния (`view`):
   `{ room, lobby, game }`. `room` общий, `lobby` и `game` — то, что вернули
   методы игры. В `host_view` и `player_view` не должно быть секретов, которые
   игрок не должен видеть до нужного момента.

## Бэкенд

Контракт описан в `backend/src/backend/base/game.py`.

### `GameDefinition`

- `id`, `title`, `description`, `min_players` — метаданные для выбора игры.
- `validate_settings(raw) -> settings` — проверить настройки из лобби. Ошибки
  бросайте через `GameError(code, message, status)`, например
  `GameError("invalid_seconds", "Время партии — от 5 до 60 секунд", 422)`.
- `lobby_view(settings) -> dict` — что показать в лобби до старта.
- `create_session(settings, players, rng, now) -> GameSession` — создать партию.

### `GameSession`

- `finished` — окончена ли партия.
- `next_deadline` — ближайший дедлайн по часам базы или `None`.
- `sync(now)` — перевести состояние через наступившие дедлайны; вернуть `True`,
  если что-то изменилось. База сама вызывает `sync` по таймеру и перед
  командами.
- `host_command(action, payload, now)` и
  `player_command(player_id, action, payload, now)` — команды во время партии.
- `host_view(now)` и `player_view(player_id, now)` — снимки для ведущего и
  игрока.

Время всегда передаётся параметром `now`; не берите реальные часы внутри правил,
иначе тесты не смогут двигать время без `sleep`.

### Регистрация игры

1. Скопируйте `backend/src/backend/games/_template/` в
   `backend/src/backend/games/<id>/` (латиница, цифры, подчёркивания).
2. Переименуйте `TEMPLATE_GAME_ID`, классы и `title`/`description`.
3. Если игре нужны файлы (наборы вопросов, картинки), положите их в
   `materials/<id>/`. Путь к корню материалов приходит в `build_game_plugins`.
4. Добавьте игру в `build_game_plugins` в
   `backend/src/backend/games/__init__.py`:

```python
from backend.games.my_game import MyGameDefinition

def build_game_plugins(materials_dir: Path) -> list[GamePlugin]:
    quiz_packs_dir = materials_dir / "quiz"
    return [
        GamePlugin(
            definition=QuizGameDefinition(quiz_packs_dir),
            router=create_quiz_router(quiz_packs_dir),
        ),
        GamePlugin(definition=MyGameDefinition(materials_dir / "my_game")),
    ]
```

Если игре нужен собственный HTTP-API (например, список наборов для формы
настроек), сделайте фабрику `APIRouter` в `games/<id>/api.py` с префиксом
`/api/games/<id>` и передайте её в `GamePlugin(router=...)`. `main.py` сам
подключит роутер.

Добавьте тесты в `backend/tests/`: удобно использовать `RoomManager` и
`FakeConnection` из `tests/helpers.py` — см. `test_game_template.py` и
`test_base_contract.py`.

## Фронтенд

Контракт описан в `frontend/src/base/gameModule.ts`.

`GameModule` содержит:

- `id` — совпадает с `id` из бэкенда;
- `Settings` — форма настроек в лобби. Получает `{ disabled, submitting,
  onSubmit }`. Проверяйте поля сами и вызывайте `onSubmit(settings)`; комнату
  создавать не нужно — база сама отправит `room.configure`;
- `HostLobby`, `PlayerLobby` — полноэкранные лобби игры, когда она уже выбрана.
  Получают `{ room, lobby }`: `room` — общее состояние комнаты, `lobby` — результат
  `lobby_view`. `HostLobby` дополнительно получает `{ disabled, pending, onStart,
  onChangeGame, onClose }`. База не диктует вёрстку и стили лобби: игра сама решает,
  где разместить код комнаты, ссылку, игроков и кнопки;
- `HostGame` — экран ведущего во время партии. Получает `{ game, revision,
  disabled, pending, onGameAction, onRoomAction }`: `game` — снимок `host_view`,
  `revision` — ревизия состояния, `onGameAction(action)` отправит `game.<action>`,
  `onRoomAction` принимает `'play_again' | 'change_game' | 'close'`;
- `PlayerGame` — экран игрока. Получает `{ game, revision, playerId, disabled,
  errorId, onGameAction }`: `game` — снимок `player_view`, `playerId` — id игрока,
  `errorId` — идентификатор последней ошибки сервера (`0`, если ошибок не было),
  `onGameAction(action, payload?)` отправит `game.<action>` с полями `payload` и
  вернёт `true`, если сообщение удалось отправить.

Пока идёт команда или пропала связь, `disabled` равен `true`; `pending` содержит
тип текущей комнатной команды (например, `room.play_again`), если нужно показать
спиннер.

Пока игра не выбрана, база показывает своё общее лобби: ведущему — выбор игры и
настройки, игроку — ожидание. После выбора `HostLobby` / `PlayerLobby` полностью
заменяют его.

### Общие элементы лобби

Чтобы не копировать разметку комнаты, используйте готовые компоненты из
`frontend/src/base/lobby/` (их можно расставлять в любом порядке и дополнять
своими):

- `LocalhostNotice` — предупреждение, если хост открыт через `localhost`;
- `RoomInvite` — код комнаты и ссылка-приглашение с кнопкой копирования;
- `PlayersPanel` — панель игроков с аватарами (`variant="host" | "player"`);
  игроку внутрь можно передать `LobbyWaitingLine`;
- `HostLobbyControls` — кнопки «Начать игру», «Сменить игру», «Закрыть комнату»
  и подсказка про минимальное число игроков;
- `LobbyWaitingLine` — строка ожидания для игрока.

Их стили лежат в `frontend/src/styles/host.css` и `play.css`. Свою обёртку лобби
и дополнительные элементы оформляйте в стилях игры, как в
`frontend/src/games/quiz/`.

### Регистрация игры

1. Скопируйте `frontend/src/games/_template/` в `frontend/src/games/<id>/`.
2. Поменяйте `TEMPLATE_GAME_ID` и типы представлений под свой `host_view` /
   `player_view`.
3. Стили игры держите в её папке (в шаблоне — `styles.css`, подключается из
   `index.tsx`). Общие классы и разметка лежат в `frontend/src/styles/base.css`,
   `host.css` и `play.css`; стили квиза — в `frontend/src/games/quiz/styles/`.
4. Добавьте модуль в `frontend/src/games/index.ts`:

```ts
import { myGameModule } from './my_game';

export const gameModules: GameModule[] = [quizGameModule, myGameModule];
```

5. Обновите `materials/.gitignore`, если в `materials/<id>/` должен попасть в
   репозиторий демо-набор.

Проверки описаны в разделе «Проверки» в `README.md`.

Игра появится в списке выбора в лобби автоматически, если её `id` есть и на
бэкенде, и во фронтенде. Если модуль интерфейса не найден, карточка игры будет
недоступна с понятным предупреждением.
