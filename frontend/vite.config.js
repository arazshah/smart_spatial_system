import { normalizeApiBase } from './src/api/baseUrl.js'
import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import process from 'node:process'

export default defineConfig(({mode}) => {
  const env = loadEnv(mode, process.cwd(), '')
  if (env.VITE_API_KEY || process.env.VITE_API_KEY) {
    throw new Error('VITE_API_KEY is no longer supported. Keep service keys on a server-side gateway.')
  }
  normalizeApiBase(env.VITE_API_BASE_URL || process.env.VITE_API_BASE_URL || '')
  return {
    base: './',
    plugins: [react()],
    server: { proxy: { '/api': { target: 'http://127.0.0.1:8000', rewrite: path => path.replace(/^\/api/, '') } } },
    test: { exclude: ['**/node_modules/**', '**/e2e/**'] },
  }
})
