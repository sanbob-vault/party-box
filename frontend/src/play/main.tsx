import { render } from 'preact';

import '../styles/fonts.css';
import '../styles/base.css';
import '../styles/play.css';
import { PlayApp } from '../base/play/PlayApp';
import { gameModules } from '../games';

render(<PlayApp games={gameModules} />, document.getElementById('app')!);
