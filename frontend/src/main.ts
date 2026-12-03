import { createApp } from 'vue'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import './styles/glass.css'
import App from './App.vue'
import router from './router'
import { installLiquidGlass } from './composables/useLiquidGlass'

// 注入基于 SDF 位移贴图的真实折射滤镜（卡片/胶囊/dock 共用）
installLiquidGlass()

const app = createApp(App)
app.use(router)
app.use(ElementPlus)
app.mount('#app')
