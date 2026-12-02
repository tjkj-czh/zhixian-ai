import { defineConfig } from 'vite'

// 前端唯一正式入口：index.html / admin.html + public 下的 app.js、style.css、assets。
// 旧 Vue 版本源码（src/）已按统一入口要求清除，不再保留、不参与打包。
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
