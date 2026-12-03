<template>
  <div id="app">
    <router-view v-slot="{ Component }">
      <Transition name="page" mode="out-in">
        <component :is="Component" :key="route.path" />
      </Transition>
    </router-view>
    <!-- 全局未读通知铃铛 -->
    <NotificationBell />
    <!-- 全局单例 dock：切页不重建，滑块连续移动，不会偏移/闪一下 -->
    <MobileTabbar v-if="showDock" :active="dockActive" />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted } from 'vue'
import { useRoute } from 'vue-router'
import MobileTabbar from './components/MobileTabbar.vue'
import NotificationBell from './components/NotificationBell.vue'
import { pullNativeUnread, initWebSocket } from './composables/useWebSocket'
import { checkNasReachable } from './composables/useConnectivity'
import { syncAll } from './composables/useSync'

// 启动时拉取 APK 后台期间缓存的未读消息；后台比对版本增量同步（不阻塞首屏）
const onVisible = () => {
  if (document.visibilityState === 'visible') {
    pullNativeUnread()
    // 后台轮询已在页面隐藏时暂停；回前台立即补一次探测与 WS 保活
    void checkNasReachable()
    initWebSocket()
    void syncAll()
  }
}
onMounted(() => {
  onVisible()
  document.addEventListener('visibilitychange', onVisible)
})
onUnmounted(() => document.removeEventListener('visibilitychange', onVisible))

const route = useRoute()
const showDock = computed(() => route.path !== '/login')
const dockActive = computed(() => {
  const name = route.name
  return name === 'kitchen' || name === 'admin' || name === 'profile' ? String(name) : 'order'
})
</script>

<style>
body {
  margin: 0;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

/* 页面切换：先淡出上移，再淡入轻微上浮，避免生硬跳变 */
.page-leave-active { transition: opacity 140ms ease, transform 140ms ease; }
.page-enter-active { transition: opacity 240ms ease, transform 240ms cubic-bezier(.22, .8, .28, 1); }
.page-enter-from { opacity: 0; transform: translateY(10px) scale(.996); }
.page-leave-to { opacity: 0; transform: translateY(-6px); }
@media (prefers-reduced-motion: reduce) {
  .page-leave-active, .page-enter-active { transition: none; }
}
</style>
