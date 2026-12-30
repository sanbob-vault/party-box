import type { PlayerGameProps } from '../../../base/gameModule';
import { FinishedScreen, QuestionScreen, RevealScreen } from './PlayScreens';
import type { QuizGameView } from '../types';

export function QuizPlayerGame({
  game,
  revision,
  playerId,
  disabled,
  errorId,
  onGameAction,
}: PlayerGameProps) {
  const view = game as QuizGameView;

  if (view.phase === 'finished') {
    return <FinishedScreen view={view} playerId={playerId} />;
  }

  if (view.phase === 'reveal') {
    return <RevealScreen view={view} revision={revision} playerId={playerId} />;
  }

  return (
    <QuestionScreen
      view={view}
      revision={revision}
      disabled={disabled}
      errorId={errorId}
      onAction={onGameAction}
    />
  );
}
