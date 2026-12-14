import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// GitHub Pages serves the site under /<repo>/; local dev serves it at /.
export default defineConfig({
  base: process.env.CARSCOPE_BASE ?? '/',
  plugins: [react()],
})
