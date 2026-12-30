import { useEffect, useState } from 'preact/hooks';

/**
 * Локальный обратный отсчёт от последнего снимка сервера.
 * Каждый новый снимок (syncKey) заново выставляет дедлайн, поэтому
 * расхождение часов браузера и сервера не накапливается.
 */
export function useCountdown(remainingMs: number, syncKey: number): number {
  const [ms, setMs] = useState(remainingMs);

  useEffect(() => {
    const deadline = performance.now() + Math.max(0, remainingMs);
    setMs(Math.max(0, remainingMs));
    const timer = window.setInterval(() => {
      setMs(Math.max(0, deadline - performance.now()));
    }, 100);
    return () => window.clearInterval(timer);
  }, [remainingMs, syncKey]);

  return ms;
}

export function secondsLeft(ms: number): number {
  return Math.max(0, Math.ceil(ms / 1000));
}
