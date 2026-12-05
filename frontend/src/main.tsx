import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './app/App';
import './styles/tokens.css';
import './styles/layout.css';
import './styles/components.css';
import './styles/workspace.css';
import './styles/desk.css';

const rootEl = document.getElementById('root');
if (rootEl) {
  const loading = document.createElement('p');
  loading.className = 'workspace-loading';
  loading.setAttribute('role', 'status');
  loading.textContent = 'Opening your career workspace…';
  rootEl.append(loading);
  createRoot(rootEl).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}
