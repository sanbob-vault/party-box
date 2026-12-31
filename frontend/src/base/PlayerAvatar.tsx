const AVATAR_COLORS = ['#f4b860', '#86b6de', '#82d3aa', '#e8a0b3', '#c9abe9', '#ecd07c'];

function initial(name: string): string {
  const chars = Array.from(name.trim());
  return chars.length > 0 ? chars[0].toUpperCase() : '?';
}

interface PlayerAvatarProps {
  name: string;
  index: number;
  class?: string;
}

export function PlayerAvatar({ name, index, class: className }: PlayerAvatarProps) {
  return (
    <span
      class={className}
      aria-hidden="true"
      style={{ background: AVATAR_COLORS[index % AVATAR_COLORS.length] }}
    >
      {initial(name)}
    </span>
  );
}
