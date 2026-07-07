import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

// The dev server proxies /api to the Django backend so the SPA is same-origin
// with the API (session cookies work, no CORS needed on the backend).
// changeOrigin is FALSE deliberately: the forwarded Host header must stay the
// browser's host (localhost:<port>) so it MATCHES the browser's Origin header.
// Django's CSRF middleware does a strict Origin-vs-Host check on unsafe methods
// (the first write-from-UI is an approval decision); rewriting Host to the
// target would make Origin (localhost) != Host (127.0.0.1:8000) and every
// authenticated POST would 403. Preserving Host mirrors production (SPA + API
// share an origin) so the CSRF Origin check passes natively; DEBUG allows the
// localhost Host.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8000',
        changeOrigin: false,
      },
    },
  },
  test: {
    environment: 'node',
    globals: true,
  },
});
