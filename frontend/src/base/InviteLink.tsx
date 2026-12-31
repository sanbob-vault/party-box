import { useEffect, useRef, useState } from 'preact/hooks';

async function copyText(text: string): Promise<boolean> {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(text);
      return true;
    } catch {
      // Пробуем запасной способ ниже.
    }
  }

  const area = document.createElement('textarea');
  area.value = text;
  area.setAttribute('readonly', '');
  area.style.position = 'fixed';
  area.style.top = '0';
  area.style.left = '0';
  area.style.opacity = '0';
  document.body.appendChild(area);
  area.focus();
  area.select();
  let copied = false;
  try {
    copied = document.execCommand('copy');
  } catch {
    copied = false;
  }
  document.body.removeChild(area);
  return copied;
}

type CopyStatus = 'idle' | 'copied' | 'failed';

interface InviteLinkProps {
  url: string;
  hint: string;
}

export function InviteLink({ url, hint }: InviteLinkProps) {
  const [status, setStatus] = useState<CopyStatus>('idle');
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    setStatus('idle');
  }, [url]);

  useEffect(
    () => () => {
      if (timer.current !== undefined) {
        window.clearTimeout(timer.current);
      }
    },
    [],
  );

  const handleCopy = async () => {
    const copied = await copyText(url);
    setStatus(copied ? 'copied' : 'failed');
    if (timer.current !== undefined) {
      window.clearTimeout(timer.current);
    }
    timer.current = window.setTimeout(() => setStatus('idle'), 2400);
  };

  const buttonLabel =
    status === 'copied'
      ? 'Скопировано'
      : status === 'failed'
        ? 'Не удалось скопировать'
        : 'Скопировать ссылку';

  return (
    <div class="join-address">
      <span class="join-label">Ссылка для телефонов</span>
      <div class="invite-line">
        <div class="address-value">{url}</div>
        <button
          type="button"
          class="btn btn-ghost btn-small invite-copy"
          onClick={handleCopy}
        >
          {buttonLabel}
        </button>
      </div>
      <p class="join-hint">{hint}</p>
    </div>
  );
}
