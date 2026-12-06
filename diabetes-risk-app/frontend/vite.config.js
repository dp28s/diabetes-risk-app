import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The browser talks to Vite (5173); /api is forwarded to Flask (5000), so no CORS or secrets in the frontend.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': 'http://localhost:5000' } },
});
