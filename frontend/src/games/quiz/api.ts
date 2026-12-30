import { request } from '../../base/api';
import type { PacksResponse } from './types';

export function fetchPacks(): Promise<PacksResponse> {
  return request<PacksResponse>('/api/games/quiz/packs');
}
