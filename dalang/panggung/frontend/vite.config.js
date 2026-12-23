import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// base './' agar aset ikut terlayani dari server FastAPI di akar "/"
export default defineConfig({
  plugins: [react()],
  base: './',
  build: { outDir: 'dist', emptyOutDir: true },
  server: { proxy: { '/api': 'http://localhost:8766', '/events': 'http://localhost:8766', '/fonts': 'http://localhost:8766' } },
})
