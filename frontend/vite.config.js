import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The app talks to the Embrace backend through /api. Both `npm run dev` and
// `npm run preview` forward /api to it, so no extra settings are needed.
const API = process.env.EMBRACE_API || 'http://localhost:8000';
const proxy = { '/api': { target: API, changeOrigin: true } };

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, fs: { allow: ['..'] }, proxy },
  preview: { port: 4173, proxy },
});
