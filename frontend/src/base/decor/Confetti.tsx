import { useEffect, useRef } from 'preact/hooks';

const COLORS = ['#f6c56a', '#ffdf9e', '#ee7b74', '#5ecb95', '#7fb3e0', '#c3a1e8', '#f7f0e1'];

interface Piece {
  x: number;
  y: number;
  vx: number;
  vy: number;
  gravity: number;
  w: number;
  h: number;
  color: string;
  angle: number;
  spin: number;
  wobble: number;
  phase: number;
}

function randomBetween(min: number, max: number): number {
  return min + Math.random() * (max - min);
}

/** Разовый залп конфетти: «пушки» снизу по углам + дождь сверху. */
export function Confetti({ count = 140 }: { count?: number }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      return;
    }
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) {
      return;
    }

    const width = window.innerWidth;
    const height = window.innerHeight;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.round(width * dpr);
    canvas.height = Math.round(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const pieces: Piece[] = [];
    const cannonCount = Math.round(count * 0.32);
    for (let i = 0; i < count; i += 1) {
      const base = {
        w: randomBetween(6, 11),
        h: randomBetween(9, 15),
        color: COLORS[i % COLORS.length],
        angle: randomBetween(0, Math.PI * 2),
        spin: randomBetween(-8, 8),
        wobble: randomBetween(1.2, 3.4),
        phase: randomBetween(0, Math.PI * 2),
      };
      if (i < cannonCount) {
        const left = i % 2 === 0;
        pieces.push({
          ...base,
          x: left ? -8 : width + 8,
          y: height + 8,
          vx: (left ? 1 : -1) * randomBetween(260, 620),
          vy: -randomBetween(560, 1050),
          gravity: 760,
        });
      } else {
        pieces.push({
          ...base,
          x: randomBetween(0, width),
          y: randomBetween(-height * 0.5, -16),
          vx: randomBetween(-50, 50),
          vy: randomBetween(110, 260),
          gravity: 70,
        });
      }
    }

    const duration = 4600;
    let raf = 0;
    let last = performance.now();
    const started = last;

    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - last) / 1000);
      last = now;
      const elapsed = now - started;
      const fade = elapsed > duration - 700 ? Math.max(0, (duration - elapsed) / 700) : 1;
      const seconds = elapsed / 1000;

      ctx.clearRect(0, 0, width, height);
      ctx.globalAlpha = fade;
      for (const piece of pieces) {
        piece.vy += piece.gravity * dt;
        piece.vx *= 1 - 0.4 * dt;
        piece.x += (piece.vx + Math.sin(seconds * piece.wobble + piece.phase) * 40) * dt;
        piece.y += piece.vy * dt;
        piece.angle += piece.spin * dt;

        ctx.save();
        ctx.translate(piece.x, piece.y);
        ctx.rotate(piece.angle);
        ctx.scale(1, Math.cos(seconds * piece.wobble * 1.6 + piece.phase));
        ctx.fillStyle = piece.color;
        ctx.fillRect(-piece.w / 2, -piece.h / 2, piece.w, piece.h);
        ctx.restore();
      }

      if (elapsed < duration) {
        raf = requestAnimationFrame(tick);
      } else {
        ctx.clearRect(0, 0, width, height);
      }
    };

    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
    };
  }, [count]);

  return <canvas class="confetti" ref={canvasRef} aria-hidden="true" />;
}
