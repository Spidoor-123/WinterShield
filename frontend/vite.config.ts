import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  // Dev only: lets a phone on the same Wi-Fi use the local API through Vite
  // (run with VITE_API_URL= so requests stay same-origin).
  server: {
    proxy: { '/api': 'http://localhost:8000' },
  },
})
