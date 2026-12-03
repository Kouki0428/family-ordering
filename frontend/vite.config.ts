import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

export default defineConfig({
  plugins: [
    vue(),
    // Element Plus 按需：模板组件由 Components 注入，ElMessage/ElNotification 等 API 由 AutoImport 注入
    // importStyle: false —— 样式统一在 main.ts 按固定顺序导入，保证 glass.css 最后覆盖
    AutoImport({
      resolvers: [ElementPlusResolver({ importStyle: false })],
      dts: 'src/auto-imports.d.ts',
    }),
    Components({
      resolvers: [ElementPlusResolver({ importStyle: false })],
      dts: 'src/components.d.ts',
    }),
  ],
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
