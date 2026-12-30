import type { GameModule } from '../base/gameModule';
import { quizGameModule } from './quiz';

/** Единственное место, где оболочка узнаёт о встроенных играх. */
export const gameModules: GameModule[] = [quizGameModule];
