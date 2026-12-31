import { useCallback, useEffect, useState } from 'preact/hooks';

import { fetchGames } from './api';
import type { GameSummary } from './types';

export interface GameCatalog {
  games: GameSummary[];
  loading: boolean;
  error: string;
  reload: () => void;
}

export function useGameCatalog(): GameCatalog {
  const [games, setGames] = useState<GameSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError('');

    fetchGames()
      .then((data) => {
        if (cancelled) {
          return;
        }
        setGames(data.games);
        setLoading(false);
      })
      .catch((caught: unknown) => {
        if (cancelled) {
          return;
        }
        setGames([]);
        setError(
          caught instanceof Error ? caught.message : 'Не удалось загрузить список игр.',
        );
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const reload = useCallback(() => setReloadKey((value) => value + 1), []);

  return { games, loading, error, reload };
}
