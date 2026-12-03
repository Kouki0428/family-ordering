<template>
  <div class="glass-page">
    <div class="glass-shell">
      <div class="board">
        <section v-for="zone in zones" :key="zone.key" class="zone-col">
          <div class="zone-head glass glass-lip" :class="zone.tone">
            <span class="zone-emoji">{{ zone.icon }}</span>
            <div>
              <h2>{{ zone.label }}</h2>
              <p>{{ zone.desc }}</p>
            </div>
            <span class="zone-count">{{ zone.items.length }}</span>
          </div>
          <div class="zone-body">
            <div v-for="entry in zone.items" :key="`${entry.order.id}-${entry.index}`" class="dish-card glass glass-lip">
              <div class="dish-top">
                <strong>{{ entry.item.name }}</strong>
                <span class="qty">× {{ entry.item.quantity }}</span>
              </div>
              <div class="dish-meta-line">
                <span class="chip">{{ entry.order.meal_type }}</span>
                <span class="chip warm">{{ entry.order.meal_time || '07:00' }} 用餐</span>
                <span class="chip">{{ entry.item.assignee_name || '全体' }}</span>
              </div>
              <div class="dish-from">{{ entry.order.username || '家人' }} 点的 · #{{ entry.order.id }}</div>
              <div v-if="entry.order.note" class="dish-note">备注：{{ entry.order.note }}</div>
              <div class="dish-action">
                <el-button v-if="zone.key === '待认领'" type="success" size="small" :disabled="entry.item.assignee_id !== user.id" @click="act(entry, '待掌勺')">
                  {{ entry.item.assignee_id === user.id ? '认领' : `等 ${entry.item.assignee_name} 认领` }}
                </el-button>
                <el-button v-if="zone.key === '待掌勺'" type="primary" size="small" @click="act(entry, '制作中')">开始制作</el-button>
                <el-button v-if="zone.key === '制作中'" type="success" size="small" @click="act(entry, '已完成')">出餐完成</el-button>
              </div>
            </div>
            <div v-if="!zone.items.length" class="zone-empty">{{ zone.empty }}</div>
          </div>
        </section>
      </div>
    </div>

    <MobileTabbar active="kitchen" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { orderApi } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'
import MobileTabbar from '../components/MobileTabbar.vue'

const router = useRouter()
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const orders = ref<any[]>([])

const entries = computed(() => {
  const out: any[] = []
  for (const order of orders.value) {
    order.items.forEach((item: any, index: number) => {
      if (item.zone) out.push({ order, item, index })
    })
  }
  return out
})
const zones = computed(() => [
  { key: '待认领', label: '待认领', icon: '✋', desc: '等指定的人认领', tone: 'warm', empty: '没人待认领', items: entries.value.filter(e => e.item.zone === '待认领') },
  { key: '待掌勺', label: '待掌勺', icon: '👨‍🍳', desc: '可以开始做了', tone: 'teal', empty: '暂时没菜', items: entries.value.filter(e => e.item.zone === '待掌勺') },
  { key: '制作中', label: '制作中', icon: '🔥', desc: '正在锅里', tone: 'coral', empty: '没在做', items: entries.value.filter(e => e.item.zone === '制作中') },
  { key: '已完成', label: '已完成', icon: '✅', desc: '可以出餐', tone: '', empty: '还没完成', items: entries.value.filter(e => e.item.zone === '已完成') },
])

const loadOrders = async () => { try { orders.value = await orderApi.listActive() } catch { ElMessage.error('加载后厨看板失败') } }
const act = async (entry: any, zone: string) => {
  try {
    await orderApi.updateItemZone(entry.order.id, entry.index, zone)
    ElMessage.success(zone === '已完成' ? '出餐完成' : '状态已更新')
    loadOrders()
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '更新失败') }
}

let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  loadOrders()
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'item_zone_changed' || data.type === 'order_status_changed' || data.type === 'order_cancelled') {
      loadOrders()
      if (data.type === 'order_created') showNotification('新报餐', `订单 #${data.data?.order?.id} 已提交`, 'warning')
    }
  })
  refreshTimer = setInterval(loadOrders, 30000)
})
onUnmounted(() => {
  if (removeCallback) removeCallback()
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<style scoped>
.dish-card { padding: var(--spacing-12) var(--spacing-16); border-radius: var(--r-md); }
.dish-top { display: flex; justify-content: space-between; align-items: center; font-size: var(--text-body); }
.qty { color: var(--color-focus); }
.dish-meta-line { display: flex; gap: var(--spacing-8); margin-top: var(--spacing-8); flex-wrap: wrap; }
.dish-from { margin-top: var(--spacing-8); font-size: var(--text-label); color: var(--ink-faint); }
.dish-note { margin-top: 6px; font-size: var(--text-label); color: var(--warm-deep); }
.dish-action { margin-top: 10px; display: flex; justify-content: flex-end; }
</style>
