import { useCallback, useState } from 'preact/hooks';

export interface StoredSession<T> {
  session: T | null;
  save: (session: T) => void;
  clear: () => void;
}

export function useStoredSession<T>(
  key: string,
  legacyKey: string,
  parse: (data: unknown) => T | null,
): StoredSession<T> {
  const [session, setSession] = useState<T | null>(() => {
    try {
      const raw = window.localStorage.getItem(key) ?? window.localStorage.getItem(legacyKey);
      if (!raw) {
        return null;
      }
      const data: unknown = JSON.parse(raw);
      return parse(data);
    } catch {
      return null;
    }
  });

  const save = useCallback(
    (next: T) => {
      try {
        window.localStorage.setItem(key, JSON.stringify(next));
        window.localStorage.removeItem(legacyKey);
      } catch {
        // Без localStorage сессия проживёт до перезагрузки страницы.
      }
      setSession(next);
    },
    [key, legacyKey],
  );

  const clear = useCallback(() => {
    try {
      window.localStorage.removeItem(key);
      window.localStorage.removeItem(legacyKey);
    } catch {
      // Нечего чистить.
    }
    setSession(null);
  }, [key, legacyKey]);

  return { session, save, clear };
}
