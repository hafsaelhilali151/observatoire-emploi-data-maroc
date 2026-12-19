import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// En développement, Vite redirige /api vers FastAPI (port 8000) :
// le front appelle simplement fetch('/api/...'), sans se soucier du port.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
