import { render } from 'preact';

import '../styles/base.css';

function HostApp() {
  return (
    <main class="placeholder">
      <div>
        <h1>Экран ведущего</h1>
        <p>Каркас интерфейса готов. Здесь появится управление квизом.</p>
      </div>
    </main>
  );
}

render(<HostApp />, document.getElementById('app')!);
