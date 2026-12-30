import { render } from 'preact';

import '../styles/base.css';
import '../styles/host.css';
import { HostApp } from './HostApp';

render(<HostApp />, document.getElementById('app')!);
