import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// When running inside Docker the proxy must target the service name, not localhost.
const API_TARGET = process.env.VITE_PROXY_TARGET || 'http://localhost:8000'
const WS_TARGET = process.env.VITE_WS_TARGET || 'ws://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',   // required when running inside a container
    proxy: {
      '/api': {
        target: API_TARGET,
        changeOrigin: true,
      },
      '/ws': {
        target: WS_TARGET,
        ws: true,
      },
    },
  },
})
