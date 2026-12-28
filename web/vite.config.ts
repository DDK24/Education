import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
  },
  server: {
    host: '127.0.0.1',
    port: 5173,
    // 开发模式下前端默认走真实后端，由 Vite 代理到 8000（单进程模式则同源直接命中）
    proxy: {
      '/api': { target: 'http://127.0.0.1:8000', changeOrigin: true },
    },
  },
  build: {
    // 构建产物直接输出到后端静态目录，由 FastAPI 单进程托管完整系统
    outDir: '../server/static',
    emptyOutDir: true,
  },
})
