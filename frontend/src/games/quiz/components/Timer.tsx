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
