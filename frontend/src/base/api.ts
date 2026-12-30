import type {
  CreateRoomResponse,
  GamesResponse,
  JoinRoomResponse,
} from './types';

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, init);
  } catch {
    throw new ApiError('Сервер недоступен. Проверьте, что он запущен, и попробуйте ещё раз.', 0);
  }

  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const detail =
      payload && typeof payload === 'object' && 'detail' in payload
        ? String((payload as { detail: unknown }).detail)
        : '';
    throw new ApiError(detail || 'Не удалось выполнить запрос. Попробуйте ещё раз.', response.status);
  }

  return payload as T;
}

export function fetchGames(): Promise<GamesResponse> {
  return request<GamesResponse>('/api/games');
}

export function createRoom(
  gameId: string,
  settings: Record<string, unknown>,
): Promise<CreateRoomResponse> {
  return request<CreateRoomResponse>('/api/rooms', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ game_id: gameId, settings }),
  });
}

export function joinRoom(code: string, name: string): Promise<JoinRoomResponse> {
  return request<JoinRoomResponse>(`/api/rooms/${encodeURIComponent(code)}/join`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
}
