import type { GameModule } from '../../base/gameModule';
import { QUIZ_GAME_ID } from './constants';
import { SetupScreen } from './host/SetupScreen';
import { HostLobbyDetails } from './host/LobbyDetails';
import { QuizHostGame } from './host/QuizHostGame';
import { PlayerLobbyDetails } from './play/LobbyDetails';
import { QuizPlayerGame } from './play/QuizPlayerGame';

export const quizGameModule: GameModule = {
  id: QUIZ_GAME_ID,
  title: 'Квиз',
  Setup: SetupScreen,
  HostLobby: HostLobbyDetails,
  HostGame: QuizHostGame,
  PlayerLobby: PlayerLobbyDetails,
  PlayerGame: QuizPlayerGame,
};
