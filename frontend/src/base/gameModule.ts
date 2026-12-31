import type { ComponentType } from 'preact';

import type { RoomState } from './types';

export interface GameSettingsProps {
  disabled: boolean;
  submitting: boolean;
  onSubmit: (settings: Record<string, unknown>) => void;
}

export interface HostLobbyProps {
  room: RoomState;
  lobby: unknown;
  disabled: boolean;
  pending: string | null;
  onStart: () => void;
  onChangeGame: () => void;
  onClose: () => void;
}

export interface PlayerLobbyProps {
  room: RoomState;
  lobby: unknown;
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
  HostLobby: ComponentType<HostLobbyProps>;
  HostGame: ComponentType<HostGameProps>;
  PlayerLobby: ComponentType<PlayerLobbyProps>;
  PlayerGame: ComponentType<PlayerGameProps>;
}
