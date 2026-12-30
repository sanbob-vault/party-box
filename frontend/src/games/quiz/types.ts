export interface PackSummary {
  id: string;
  title: string;
  question_count: number;
}

export interface PackIssue {
  file: string;
  message: string;
}

export interface PacksResponse {
  packs: PackSummary[];
  errors: PackIssue[];
}

export interface QuizSettings {
  rounds: number;
  question_seconds: number;
}

export interface QuizLobby {
  title: string;
  question_count: number;
  settings: QuizSettings;
}

export interface LeaderboardEntry {
  player_id: string;
  name: string;
  score: number;
}

interface QuizViewBase {
  title: string;
}

interface RoundViewBase extends QuizViewBase {
  phase: 'question' | 'reveal';
  round: number;
  rounds_total: number;
  prompt: string;
  options: string[];
  remaining_ms: number;
  answered_count: number;
  players_count: number;
  your_answer?: number | null;
}

export interface QuestionView extends RoundViewBase {
  phase: 'question';
}

export interface RevealView extends RoundViewBase {
  phase: 'reveal';
  correct_index: number;
  note: string | null;
  counts: number[];
  leaderboard: LeaderboardEntry[];
  was_correct?: boolean;
  your_score?: number;
}

export interface FinishedView extends QuizViewBase {
  phase: 'finished';
  leaderboard: LeaderboardEntry[];
  your_score?: number;
}

export type QuizGameView = QuestionView | RevealView | FinishedView;
