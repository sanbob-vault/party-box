const BULB_COLORS = ['#f6c56a', '#ee7b74', '#5ecb95', '#7fb3e0', '#c3a1e8', '#ffdf9e'];

const VIEW_W = 1200;
const VIEW_H = 34;
const BULBS = 18;
// Провисающая нить: квадратичная кривая от края до края.
const WIRE_START = 4;
const WIRE_SAG = 28;

function wireY(t: number): number {
  const inv = 1 - t;
  return inv * inv * WIRE_START + 2 * inv * t * WIRE_SAG + t * t * WIRE_START;
}

export function Garland() {
  const bulbs = Array.from({ length: BULBS }, (_, index) => {
    const t = (index + 0.5) / BULBS;
    const x = t * VIEW_W;
    const y = wireY(t);
    const color = BULB_COLORS[index % BULB_COLORS.length];
    return (
      <g key={index} transform={`translate(${x.toFixed(1)} ${y.toFixed(1)})`}>
        <line x1="0" y1="0" x2="0" y2="4" stroke="rgba(247, 240, 225, 0.28)" strokeWidth="1.4" />
        <circle
          class="garland-bulb"
          cx="0"
          cy="9"
          r="5.5"
          fill={color}
          style={{
            color,
            animationDelay: `${(index % 7) * 0.45}s`,
            animationDuration: `${2.6 + (index % 3) * 0.7}s`,
          }}
        />
        <circle cx="-1.7" cy="7.4" r="1.6" fill="rgba(255, 255, 255, 0.55)" />
      </g>
    );
  });

  return (
    <div class="garland" aria-hidden="true">
      <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} preserveAspectRatio="xMidYMid slice">
        <path
          d={`M0 ${WIRE_START} Q${VIEW_W / 2} ${WIRE_SAG} ${VIEW_W} ${WIRE_START}`}
          fill="none"
          stroke="rgba(247, 240, 225, 0.22)"
          strokeWidth="1.6"
        />
        {bulbs}
      </svg>
    </div>
  );
}
