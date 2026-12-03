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
    sourcemap: false,
    rollupOptions: {
      output: {
        // 拆出长期缓存的 vendor，避免每次业务更新都让整个依赖包失效
        manualChunks(id) {
          // 不要把 element-plus 分到独立 chunk：它从 element-plus/es 桶文件按名导入，
          // 手动成块会让 Rollup 桶文件无法 tree-shake，反而把整包打进来（曾涨到 947KB）。
          if (id.includes('/node_modules/vue-router/')) return 'router'
          if (id.includes('/node_modules/vue/') || id.includes('/node_modules/@vue/')) return 'vue'
          if (id.includes('/node_modules/axios/')) return 'axios'
        },
      },
    },
  }
})
