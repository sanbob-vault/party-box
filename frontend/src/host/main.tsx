import { render } from 'preact';

import '../styles/fonts.css';
import '../styles/base.css';
import '../styles/host.css';
import { HostApp } from '../base/host/HostApp';
import { gameModules } from '../games';

render(<HostApp games={gameModules} />, document.getElementById('app')!);
