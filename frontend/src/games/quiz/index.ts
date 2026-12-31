import './styles/host.css';
import './styles/play.css';

import type { GameModule } from '../../base/gameModule';
import { QUIZ_GAME_ID } from './constants';
import { QuizSettings } from './host/Settings';
import { QuizHostLobby } from './host/LobbyScreen';
import { QuizHostGame } from './host/QuizHostGame';
import { QuizPlayerLobby } from './play/LobbyScreen';
import { QuizPlayerGame } from './play/QuizPlayerGame';

export const quizGameModule: GameModule = {
  id: QUIZ_GAME_ID,
  Settings: QuizSettings,
  HostLobby: QuizHostLobby,
  HostGame: QuizHostGame,
  PlayerLobby: QuizPlayerLobby,
  PlayerGame: QuizPlayerGame,
};
