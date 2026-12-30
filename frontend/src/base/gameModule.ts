import type { ComponentType } from 'preact';

export interface GameSetupProps {
  notice: string | null;
  onCreated: (code: string, token: string) => void;
}

export interface LobbyDetailsProps {
  data: unknown;
}

export interface HostGameProps {
  game: unknown;
  revision: number;
  disabled: boolean;
  pending: string | null;
  onGameAction: (action: string) => void;
  onRoomAction: (action: 'close' | 'play_again') => void;
}

export interface PlayerGameProps {
  game: unknown;
  revision: number;
  playerId: string;
  disabled: boolean;
  errorId: number;
  onGameAction: (action: string, payload?: Record<string, unknown>) => boolean;
}

/**
 * Интерфейс встроенной игры для оболочки ведущего и игрока.
 * База знает только этот контракт и не импортирует конкретные игры.
 */
export interface GameModule {
  id: string;
  title: string;
  Setup: ComponentType<GameSetupProps>;
  HostLobby: ComponentType<LobbyDetailsProps>;
  HostGame: ComponentType<HostGameProps>;
  PlayerLobby: ComponentType<LobbyDetailsProps>;
  PlayerGame: ComponentType<PlayerGameProps>;
}
