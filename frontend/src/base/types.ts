export type RoomPhase = 'lobby' | 'playing' | 'finished';

export interface RoomPlayer {
  id: string;
  name: string;
}

export interface RoomState {
  code: string;
  game_id: string | null;
  phase: RoomPhase;
  min_players: number | null;
  players: RoomPlayer[];
  you?: RoomPlayer;
}

/**
 * Состояние комнаты. Блоки lobby и game принадлежат модулю игры
 * и не разбираются базой.
 */
export interface RoomView {
  room: RoomState;
  lobby: unknown;
  game: unknown;
}

export type ServerMessage =
  | { type: 'state'; revision: number; view: RoomView }
  | { type: 'error'; message: string }
  | { type: 'closed' }
  | { type: 'auth_error'; message: string };

export interface GameSummary {
  id: string;
  title: string;
  description: string;
  min_players: number;
}

export interface GamesResponse {
  games: GameSummary[];
}

export interface CreateRoomResponse {
  code: string;
  host_token: string;
}

export interface JoinRoomResponse {
  player_id: string;
  player_token: string;
}
