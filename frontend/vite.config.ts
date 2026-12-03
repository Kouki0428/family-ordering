import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  // APK 内 WebView 从本地目录加载，资源必须走相对路径
  base: './',
  server: {
    host: '0.0.0.0',
    port: 8888,
    proxy: {
      '/api': {
        target: 'http://localhost:8889',
        changeOrigin: true,
      },
      '/ws': {
        target: 'ws://localhost:8889',
        ws: true,
      }
    }
  },
  build: {
    outDir: 'dist',
    sourcemap: false
  }
})
