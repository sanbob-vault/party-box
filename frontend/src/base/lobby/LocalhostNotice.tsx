import { isLocalhost } from '../format';

export function LocalhostNotice() {
  if (!isLocalhost(window.location.hostname)) {
    return null;
  }
  const exampleHost = `http://192.168.1.10${window.location.port ? `:${window.location.port}` : ''}/host`;

  return (
    <div class="warn-panel" role="status">
      <span>
        <strong>Открыто через localhost.</strong> Для телефонов откройте страницу по IP компьютера в
        Wi-Fi, например <code>{exampleHost}</code>. Как узнать IP — в README.
      </span>
    </div>
  );
}
