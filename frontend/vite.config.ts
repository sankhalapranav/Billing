import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // Frontend fetches use relative "/api/..." URLs (same-origin in the
    // built desktop app, where one FastAPI process serves both). In dev
    // mode the frontend and backend run as two separate servers, so proxy
    // /api through to the backend on :8000 instead.
    proxy: {
      '/api': 'http://127.0.0.1:8000',
    },
  },
})
