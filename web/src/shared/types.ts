export type Phase = 'lobby' | 'question' | 'reveal' | 'finished';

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

export interface RoomSettings {
  rounds: number;
  question_seconds: number;
}

export interface LobbyPlayer {
  id: string;
  name: string;
}

export interface LeaderboardEntry {
  player_id: string;
  name: string;
  score: number;
}

interface ViewBase {
  code: string;
  title: string;
}

export interface LobbyView extends ViewBase {
  phase: 'lobby';
  question_count?: number;
  settings: RoomSettings;
  min_players: number;
  players: LobbyPlayer[];
  you?: LobbyPlayer;
}

interface RoundViewBase extends ViewBase {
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

export interface FinishedView extends ViewBase {
  phase: 'finished';
  leaderboard: LeaderboardEntry[];
  your_score?: number;
}

export type View = LobbyView | QuestionView | RevealView | FinishedView;

export type ServerMessage =
  | { type: 'state'; revision: number; view: View }
  | { type: 'error'; message: string }
  | { type: 'closed' }
  | { type: 'auth_error'; message: string };

export interface CreateRoomResponse {
  code: string;
  host_token: string;
}

export interface JoinRoomResponse {
  player_id: string;
  player_token: string;
}
