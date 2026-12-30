interface GarlandProps {
  round: number;
  total: number;
}

export function Garland({ round, total }: GarlandProps) {
  if (total > 16) {
    return null;
  }
  return (
    <div class="garland" aria-hidden="true">
      {Array.from({ length: total }, (_, index) => {
        const number = index + 1;
        const className =
          number < round ? 'bulb is-done' : number === round ? 'bulb is-current' : 'bulb';
        return <span key={number} class={className} />;
      })}
    </div>
  );
}
