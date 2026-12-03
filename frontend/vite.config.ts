import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'node:path'

// 正式前端：Vue 3 应用（路由 / 权限 / 状态 / API）+ V3.3 派生视图引擎。
// public/style.css 与 public/assets 不进入打包链，由 index.html 原样引用，保证视觉 1:1。
export default defineConfig({
  plugins: [vue()],
  publicDir: 'public',
  server: {
    host: '127.0.0.1',
    port: 5180,
    strictPort: true,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    emptyOutDir: true,
    rollupOptions: {
      // P0-01：正式应用单入口。admin.html / voice-lab.html 已改为历史地址重定向，
      // 由 public/voice-lab.html 与根 admin.html 的内联脚本完成，不再参与打包。
      input: {
        main: resolve(process.cwd(), 'index.html'),
      },
    },
  },
})
