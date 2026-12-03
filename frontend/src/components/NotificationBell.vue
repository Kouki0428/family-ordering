<template>
  <div :class="inline ? 'nb-root nb-inline' : 'nb-root'" v-if="inline ? showDock : showDock && !isOrderPage && unreadCount">
    <button class="nb-bell" type="button" :aria-label="`通知，${unreadCount} 条未读`" @click="open = !open">
      <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
        <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9"/>
        <path d="M13.7 21a2 2 0 0 1-3.4 0"/>
      </svg>
      <span v-if="inline" class="nb-label">未读消息</span>
      <span v-if="unreadCount" class="nb-badge">{{ unreadCount > 99 ? '99+' : unreadCount }}</span>
    </button>

    <Transition name="nb">
      <div v-if="open" class="nb-panel glass glass-lip" @click.stop>
        <div class="nb-head">
          <strong>消息通知</strong>
          <button v-if="unreadCount" class="nb-clear" type="button" @click="clearUnread">全部已读</button>
        </div>
        <div v-if="!items.length" class="nb-empty">暂无未读消息</div>
        <div v-else class="nb-list">
          <div v-for="it in items" :key="it.id" class="nb-item" @click="removeUnread(it.id)">
            <span class="nb-dot" :class="`dot-${it.type}`" />
            <div class="nb-body">
              <div class="nb-title">{{ it.title }}</div>
              <div class="nb-msg">{{ it.message }}</div>
              <div class="nb-time">{{ formatTs(it.ts) }}</div>
            </div>
            <span class="nb-x">×</span>
          </div>
        </div>
      </div>
    </Transition>

    <div v-if="open" class="nb-mask" @click="open = false" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute } from 'vue-router'
import { useNotifications } from '../composables/useNotifications'

const props = withDefaults(defineProps<{ inline?: boolean }>(), { inline: false })
const route = useRoute()
const showDock = computed(() => route.path !== '/login')
const isOrderPage = computed(() => route.path === '/order')
const { items, unreadCount, clearUnread, removeUnread, formatTs } = useNotifications()
const open = ref(false)
</script>

<style scoped>
.nb-root { position: fixed; top: calc(8px + var(--safe-top)); left: 12px; z-index: 2500; }
/* 嵌入模式：作为报餐页顶部胶囊，不固定定位 */
.nb-inline { position: relative; top: auto; left: auto; z-index: auto; }
.nb-inline .nb-bell { box-sizing: border-box; width: auto; height: 36px; border-radius: var(--radius-buttons-and-navigation); padding: 0 14px; gap: 7px; border: 1px solid var(--glass-hi); background: var(--color-glass-mist); box-shadow: none; font-size: var(--text-label); color: var(--ink); }
.nb-inline .nb-badge { top: -6px; right: -6px; }
.nb-inline .nb-panel { top: 44px; left: 0; }
.nb-label { white-space: nowrap; }
.nb-bell {
  position: relative; width: 42px; height: 42px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 50%; border: 1px solid rgba(255,255,255,0.85);
  background: rgba(228,239,235,0.82);
  backdrop-filter: blur(10px) saturate(150%); -webkit-backdrop-filter: blur(10px) saturate(150%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,0.95), 0 6px 18px -8px rgba(19,37,41,0.32);
  color: #25414A; cursor: pointer;
}
.nb-badge {
  position: absolute; top: -4px; right: -4px; min-width: 18px; height: 18px;
  padding: 0 5px; border-radius: 9px; background: #C85C5C; color: #fff;
  font-size: 11px; line-height: 18px; text-align: center; font-weight: 600;
}
.nb-panel {
  position: absolute; top: 50px; left: 0; width: min(360px, calc(100vw - 24px));
  z-index: 2501; /* 必须高于 nb-mask(2400)，否则遮罩盖住面板文字 */
  max-height: min(70vh, 520px); overflow-y: auto;
  padding: var(--spacing-16); border-radius: var(--radius-cards);
  color: var(--ink);
  /* 液态玻璃外框：半透明填充 + 边缘折射高光 + 背景模糊 */
  background: linear-gradient(160deg, rgb(255 255 255 / 78%), rgb(228 239 235 / 86%));
  border: 1px solid rgb(255 255 255 / 92%);
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 98%),
    inset 0 -1px 0 rgb(37 65 74 / 10%),
    0 18px 48px -16px rgb(8 24 38 / 32%);
  backdrop-filter: blur(14px) saturate(160%);
  -webkit-backdrop-filter: blur(14px) saturate(160%);
}
/* 顶缘定向高光：液态玻璃的厚度标志 */
.nb-panel::before {
  content: ''; position: absolute; left: 8%; right: 8%; top: 0; height: 1px;
  border-radius: inherit; pointer-events: none;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.95) 25%, rgba(255,255,255,0.4) 70%, transparent);
}
.nb-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--spacing-12); }
.nb-head strong { font-size: var(--text-body); }
.nb-clear { border: 0; background: transparent; color: var(--color-focus); font: inherit; font-size: var(--text-label); cursor: pointer; }
.nb-empty { padding: 24px 0; text-align: center; color: var(--ink-faint); font-size: var(--text-label); }
.nb-list { display: flex; flex-direction: column; gap: var(--spacing-8); }
.nb-item {
  display: flex; align-items: flex-start; gap: var(--spacing-8);
  padding: var(--spacing-12); border-radius: var(--r-sm);
  background: rgba(255,255,255,0.6); border: 1px solid rgba(37,65,74,0.06);
  cursor: pointer; transition: background 140ms ease;
}
.nb-item:active { background: rgba(255,255,255,0.9); }
.nb-dot { flex: 0 0 8px; width: 8px; height: 8px; margin-top: 6px; border-radius: 50%; background: var(--color-focus); }
.nb-dot.dot-warning { background: var(--warm); }
.nb-dot.dot-success { background: var(--teal); }
.nb-dot.dot-error { background: var(--coral); }
.nb-body { flex: 1 1 auto; min-width: 0; }
.nb-title { font-size: var(--text-body); font-weight: 600; }
.nb-msg { margin-top: 3px; font-size: var(--text-label); color: var(--ink-soft); word-break: break-word; }
.nb-time { margin-top: 4px; font-size: 11px; color: var(--ink-faint); }
.nb-x { color: var(--ink-faint); font-size: 16px; line-height: 1; }
.nb-mask { position: fixed; inset: 0; z-index: 2400; }

.nb-enter-active, .nb-leave-active { transition: opacity 160ms ease, transform 160ms ease; }
.nb-enter-from, .nb-leave-to { opacity: 0; transform: translateY(-8px); }
</style>
