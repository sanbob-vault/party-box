interface RoundProgressProps {
  round: number;
  total: number;
}

export function RoundProgress({ round, total }: RoundProgressProps) {
  if (total > 16) {
    return null;
  }
  return (
    <div class="round-progress" aria-hidden="true">
      {Array.from({ length: total }, (_, index) => {
        const number = index + 1;
        const className =
          number < round
            ? 'round-dot is-done'
            : number === round
              ? 'round-dot is-current'
              : 'round-dot';
        return <span key={number} class={className} />;
      })}
    </div>
  );
}
