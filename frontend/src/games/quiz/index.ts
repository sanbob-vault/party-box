import './styles/host.css';
import './styles/play.css';

import type { GameModule } from '../../base/gameModule';
import { QUIZ_GAME_ID } from './constants';
import { QuizSettings } from './host/Settings';
import { HostLobbyDetails } from './host/LobbyDetails';
import { QuizHostGame } from './host/QuizHostGame';
import { PlayerLobbyDetails } from './play/LobbyDetails';
import { QuizPlayerGame } from './play/QuizPlayerGame';

export const quizGameModule: GameModule = {
  id: QUIZ_GAME_ID,
  Settings: QuizSettings,
  HostLobby: HostLobbyDetails,
  HostGame: QuizHostGame,
  PlayerLobby: PlayerLobbyDetails,
  PlayerGame: QuizPlayerGame,
};
