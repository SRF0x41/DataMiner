import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// In development, requests to /api/* are forwarded to the FastAPI server.
// The browser only ever talks to Vite (same origin), so the backend
// doesn't need CORS set up. /api/documents -> http://localhost:8000/documents
// In Docker Compose, API_PROXY_TARGET points it at the backend container instead.
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': {
        target: process.env.API_PROXY_TARGET ?? 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
})
