import type { ComponentType } from 'preact';

export interface GameSettingsProps {
  disabled: boolean;
  submitting: boolean;
  onSubmit: (settings: Record<string, unknown>) => void;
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
  onRoomAction: (action: 'close' | 'play_again' | 'change_game') => void;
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
  Settings: ComponentType<GameSettingsProps>;
  HostLobby: ComponentType<LobbyDetailsProps>;
  HostGame: ComponentType<HostGameProps>;
  PlayerLobby: ComponentType<LobbyDetailsProps>;
  PlayerGame: ComponentType<PlayerGameProps>;
}
