import { render } from 'preact';

import '../styles/base.css';
import '../styles/play.css';
import { PlayApp } from './PlayApp';

render(<PlayApp />, document.getElementById('app')!);
