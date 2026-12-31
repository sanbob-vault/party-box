import type { HostGameProps } from '../../../base/gameModule';
import { FinishedScreen } from './FinishedScreen';
import { QuestionScreen, RevealScreen } from './GameScreens';
import type { QuizGameView } from '../types';

export function QuizHostGame({
  game,
  revision,
  disabled,
  pending,
  onGameAction,
  onRoomAction,
}: HostGameProps) {
  const view = game as QuizGameView;

  if (view.phase === 'finished') {
    return (
      <FinishedScreen
        view={view}
        disabled={disabled}
        pending={pending}
        onPlayAgain={() => onRoomAction('play_again')}
        onChangeGame={() => onRoomAction('change_game')}
        onClose={() => onRoomAction('close')}
      />
    );
  }

  if (view.phase === 'reveal') {
    return (
      <RevealScreen
        view={view}
        revision={revision}
        disabled={disabled}
        pending={pending}
        onAdvance={() => onGameAction('advance')}
        onClose={() => onRoomAction('close')}
      />
    );
  }

  return (
    <QuestionScreen
      view={view}
      revision={revision}
      disabled={disabled}
      pending={pending}
      onAdvance={() => onGameAction('advance')}
      onClose={() => onRoomAction('close')}
    />
  );
}
