export const OPTION_LETTERS = ['А', 'Б', 'В', 'Г', 'Д', 'Е'];

export function optionLetter(index: number): string {
  return OPTION_LETTERS[index] ?? String(index + 1);
}

export function plural(count: number, one: string, few: string, many: string): string {
  const mod100 = Math.abs(count) % 100;
  const mod10 = mod100 % 10;
  if (mod100 >= 11 && mod100 <= 14) {
    return many;
  }
  if (mod10 === 1) {
    return one;
  }
  if (mod10 >= 2 && mod10 <= 4) {
    return few;
  }
  return many;
}

export function withPlural(count: number, one: string, few: string, many: string): string {
  return `${count} ${plural(count, one, few, many)}`;
}

export function secondsLabel(seconds: number): string {
  return withPlural(seconds, 'секунда', 'секунды', 'секунд');
}

export function isLocalhost(hostname: string): boolean {
  return (
    hostname === 'localhost' ||
    hostname === '127.0.0.1' ||
    hostname === '[::1]' ||
    hostname === '::1'
  );
}

export function normalizeRoomCodeInput(raw: string): string {
  return raw.replace(/\s+/g, '').toUpperCase().slice(0, 4);
}

export function inviteUrl(code: string): string {
  return `${window.location.origin}/play?code=${encodeURIComponent(code)}`;
}
