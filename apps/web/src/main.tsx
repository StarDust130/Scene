import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './index.css';

const apiBase = import.meta.env.VITE_API_BASE_URL;
if (apiBase) {
  try {
    const origin = new URL(apiBase).origin;
    if (origin !== window.location.origin) {
      const preconnect = document.createElement('link');
      preconnect.rel = 'preconnect';
      preconnect.href = origin;
      preconnect.crossOrigin = 'anonymous';
      document.head.append(preconnect);
    }
  } catch {
    // A malformed optional base URL is reported by the normal API request path.
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode><App /></StrictMode>,
);
