import { defineConfig } from 'vite'

// 前端入口为 V3.3 原型（纯静态：index.html / admin.html + public 下的 app.js、style.css、assets）。
// 不再构建 Vue 源码，src/ 目录仅作历史版本保留，不参与打包。
export default defineConfig({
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
      input: {
        main: 'index.html',
        admin: 'admin.html',
      },
    },
  },
})
