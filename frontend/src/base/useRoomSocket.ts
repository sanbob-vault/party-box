import { useCallback, useEffect, useRef, useState } from 'preact/hooks';

import type { RoomView, ServerMessage } from './types';

export type SocketStatus = 'idle' | 'connecting' | 'open' | 'reconnecting' | 'closed' | 'auth_error';

export interface SocketError {
  id: number;
  message: string;
}

export interface RoomSocket {
  view: RoomView | null;
  revision: number;
  status: SocketStatus;
  authMessage: string;
  serverError: SocketError | null;
  send: (payload: Record<string, unknown>) => boolean;
  dismissError: () => void;
}

const RETRY_DELAYS = [400, 1000, 2000, 3000, 5000];

export function useRoomSocket(
  role: 'host' | 'play',
  code: string | null,
  token: string | null,
): RoomSocket {
  const [view, setView] = useState<RoomView | null>(null);
  const [revision, setRevision] = useState(0);
  const [status, setStatus] = useState<SocketStatus>('idle');
  const [authMessage, setAuthMessage] = useState('');
  const [serverError, setServerError] = useState<SocketError | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const errorSeq = useRef(0);

  useEffect(() => {
    if (!serverError) {
      return;
    }
    const timer = window.setTimeout(() => setServerError(null), 4500);
    return () => window.clearTimeout(timer);
  }, [serverError]);

  useEffect(() => {
    setView(null);
    setRevision(0);
    setServerError(null);
    setAuthMessage('');

    if (!code || !token) {
      setStatus('idle');
      return;
    }

    let stopped = false;
    let everOpened = false;
    let attempt = 0;
    let retryTimer: number | undefined;
    let current: WebSocket | null = null;

    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const url = `${protocol}//${window.location.host}/ws/${role}/${encodeURIComponent(code)}?token=${encodeURIComponent(token)}`;

    const clearRetry = () => {
      if (retryTimer !== undefined) {
        window.clearTimeout(retryTimer);
        retryTimer = undefined;
      }
    };

    const connect = () => {
      if (stopped) {
        return;
      }
      setStatus(everOpened ? 'reconnecting' : 'connecting');
      const ws = new WebSocket(url);
      current = ws;
      socketRef.current = ws;

      ws.onopen = () => {
        if (stopped || current !== ws) {
          return;
        }
        everOpened = true;
        attempt = 0;
        setStatus('open');
      };

      ws.onmessage = (event) => {
        if (stopped || current !== ws) {
          return;
        }
        let message: ServerMessage;
        try {
          message = JSON.parse(String(event.data)) as ServerMessage;
        } catch {
          return;
        }
        switch (message.type) {
          case 'state':
            setView(message.view);
            setRevision(message.revision);
            break;
          case 'error':
            errorSeq.current += 1;
            setServerError({ id: errorSeq.current, message: message.message });
            break;
          case 'closed':
            stopped = true;
            setView(null);
            setStatus('closed');
            break;
          case 'auth_error':
            stopped = true;
            setAuthMessage(message.message);
            setView(null);
            setStatus('auth_error');
            break;
        }
      };

      ws.onclose = (event) => {
        if (socketRef.current === ws) {
          socketRef.current = null;
        }
        if (stopped || current !== ws) {
          return;
        }
        if (event.code === 4401) {
          stopped = true;
          setAuthMessage((previous) => previous || 'Комната не найдена или сессия устарела');
          setView(null);
          setStatus('auth_error');
          return;
        }
        const delay = RETRY_DELAYS[Math.min(attempt, RETRY_DELAYS.length - 1)];
        attempt += 1;
        setStatus('reconnecting');
        clearRetry();
        retryTimer = window.setTimeout(connect, delay);
      };
    };

    connect();

    return () => {
      stopped = true;
      clearRetry();
      const ws = current;
      current = null;
      socketRef.current = null;
      if (ws) {
        ws.onopen = null;
        ws.onmessage = null;
        ws.onclose = null;
        ws.onerror = null;
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close();
        }
      }
    };
  }, [role, code, token]);

  const send = useCallback((payload: Record<string, unknown>): boolean => {
    const ws = socketRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      return false;
    }
    ws.send(JSON.stringify(payload));
    return true;
  }, []);

  const dismissError = useCallback(() => setServerError(null), []);

  return { view, revision, status, authMessage, serverError, send, dismissError };
}
