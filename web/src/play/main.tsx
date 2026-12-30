import { render } from 'preact';

import '../styles/base.css';

function PlayApp() {
  return (
    <main class="placeholder">
      <div>
        <h1>Телефон игрока</h1>
        <p>Каркас интерфейса готов. Здесь появится вход в комнату и ответы.</p>
      </div>
    </main>
  );
}

render(<PlayApp />, document.getElementById('app')!);
