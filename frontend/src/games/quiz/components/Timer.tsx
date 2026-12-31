import { useRef } from 'preact/hooks';

import { secondsLeft, useCountdown } from '../../../base/useCountdown';

interface TimerNumberProps {
  remainingMs: number;
  syncKey: number;
  urgentAt?: number;
}

export function TimerNumber({ remainingMs, syncKey, urgentAt }: TimerNumberProps) {
  const ms = useCountdown(remainingMs, syncKey);
  const seconds = secondsLeft(ms);
  const urgent = urgentAt !== undefined && seconds <= urgentAt;
  return <span class={urgent ? 'timer-number is-urgent' : 'timer-number'}>{seconds}</span>;
}

const RING_RADIUS = 42;
const RING_CIRCUMFERENCE = 2 * Math.PI * RING_RADIUS;

/**
 * Кольцо таймера для большого экрана. Полную длительность раунда сервер
 * не присылает, поэтому за 100% берём наибольшее увиденное оставшееся время.
 */
export function TimerRing({ remainingMs, syncKey, urgentAt }: TimerNumberProps) {
  const ms = useCountdown(remainingMs, syncKey);
  const seconds = secondsLeft(ms);
  const urgent = urgentAt !== undefined && seconds <= urgentAt;
  const maxRef = useRef(0);
  const max = Math.max(maxRef.current, ms);
  maxRef.current = max;
  const fraction = max > 0 ? Math.min(1, ms / max) : 0;

  return (
    <div class={urgent ? 'timer-ring-wrap timer-ring is-urgent' : 'timer-ring-wrap timer-ring'}>
      <svg viewBox="0 0 100 100" aria-hidden="true">
        <circle class="timer-ring-track" cx="50" cy="50" r={RING_RADIUS} />
        <circle
          class="timer-ring-value"
          cx="50"
          cy="50"
          r={RING_RADIUS}
          strokeDasharray={RING_CIRCUMFERENCE}
          strokeDashoffset={RING_CIRCUMFERENCE * (1 - fraction)}
        />
      </svg>
      <span class="timer-ring-number">{seconds}</span>
    </div>
  );
}
