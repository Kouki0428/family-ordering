<template>
  <div class="glass-page">
    <div class="glass-shell">
      <div class="glass glass-lip glass-topbar">
        <div class="glass-brand">
          <div class="glass-mark">👤</div>
          <div>
            <h1 class="glass-title">个人中心</h1>
            <p class="glass-subtitle">账户信息 · 历史报餐 · 登出</p>
          </div>
        </div>
        <div class="glass-actions">
          <nav class="desktop-nav">
            <button @click="router.push('/order')">🍽️ 报餐</button>
            <button @click="router.push('/kitchen')">🍳 后厨</button>
            <button v-if="isAdmin" @click="router.push('/admin')">⚙️ 管理</button>
            <button class="active">👤 我的</button>
          </nav>
          <span class="chip" :class="wsConnected ? 'teal' : 'coral'"><i class="dot"></i>{{ wsConnected ? '已连接' : '已断开' }}</span>
        </div>
      </div>

      <div class="panel glass glass-lip">
        <h2 class="panel-title">账户信息</h2>
        <div class="profile-card">
          <div class="avatar">{{ (user.username || '?').slice(0, 1).toUpperCase() }}</div>
          <div class="profile-info">
            <strong>{{ user.username }}</strong>
            <span class="chip" :class="isAdmin ? 'warm' : ''">{{ isAdmin ? '管理员' : '家庭成员' }}</span>
          </div>
          <el-button type="danger" text @click="logout">退出登录</el-button>
        </div>
      </div>

      <div class="panel glass glass-lip">
        <div class="panel-head">
          <h2 class="panel-title">历史报餐 <span class="hint">{{ orders.length }} 单</span></h2>
          <div class="filter-tabs">
            <button v-for="f in filters" :key="f" :class="{ active: activeFilter === f }" @click="activeFilter = f">{{ f }}</button>
          </div>
        </div>
        <div v-if="!filteredOrders.length" class="empty">没有相关记录</div>
        <div v-else class="history-list">
          <div v-for="order in filteredOrders" :key="order.id" class="history-card">
            <div class="history-head">
              <span class="order-id">#{{ order.id }}</span>
              <span class="chip warm">{{ order.meal_type }}</span>
              <span class="chip">{{ order.meal_time || '07:00' }} 用餐</span>
              <span class="chip" :class="statusClass(order.status)">{{ order.status }}</span>
              <span class="history-date">{{ formatDate(order.created_at) }}</span>
            </div>
            <div class="history-items">
              <div v-for="(item, i) in order.items" :key="i" class="history-item">
                <span>{{ item.name }} × {{ item.quantity }}</span>
                <span class="zone-tag" :class="zoneClass(item.zone)">{{ item.zone }}</span>
                <span class="assignee">{{ item.assignee_name || '全体' }}</span>
              </div>
            </div>
            <div v-if="order.note" class="history-note">备注：{{ order.note }}</div>
          </div>
        </div>
      </div>
    </div>

    <MobileTabbar active="profile" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { orderApi } from '../api'
import { useWebSocket } from '../composables/useWebSocket'
import MobileTabbar from '../components/MobileTabbar.vue'

const router = useRouter()
const { wsConnected, onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const isAdmin = computed(() => !!user.value.is_admin)
const orders = ref<any[]>([])
const activeFilter = ref('全部')
const filters = ['全部', '进行中', '已完成', '已取消']

const filteredOrders = computed(() => {
  if (activeFilter.value === '全部') return orders.value
  if (activeFilter.value === '已完成') return orders.value.filter(o => o.status === '已完成')
  if (activeFilter.value === '已取消') return orders.value.filter(o => o.status === '已取消')
  return orders.value.filter(o => !['已完成', '已取消'].includes(o.status))
})

const loadOrders = async () => {
  try { orders.value = await orderApi.listMine() } catch { ElMessage.error('加载历史记录失败') }
}
const statusClass = (s: string) => s === '已完成' ? 'teal' : s === '已取消' ? 'coral' : ''
const zoneClass = (zone: string) => zone === '待认领' ? 'warm' : zone === '待掌勺' ? 'teal' : zone === '制作中' ? 'coral' : ''
const formatDate = (d: string) => d ? new Date(d).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''
const logout = () => { localStorage.removeItem('token'); localStorage.removeItem('user'); router.replace('/login') }

let removeCallback: (() => void) | null = null
onMounted(() => {
  loadOrders()
  removeCallback = onMessage((data) => {
    if (['order_created', 'item_zone_changed', 'order_status_changed', 'order_cancelled'].includes(data.type)) loadOrders()
  })
})
onUnmounted(() => { if (removeCallback) removeCallback() })
</script>

<style scoped>
.desktop-nav { display: flex; gap: 4px; margin-right: 6px; }
.desktop-nav button { border: 1px solid rgba(255,255,255,0.8); background: rgba(255,255,255,0.66); color: var(--ink-soft); padding: 8px 12px; border-radius: 12px; font: inherit; font-size: 12px; cursor: pointer; }
.desktop-nav button.active { color: var(--warm-deep); background: rgba(255,226,176,0.72); font-weight: 600; }
@media (max-width: 720px) { .desktop-nav { display: none; } }
.profile-card { display: flex; align-items: center; gap: 14px; }
.avatar { width: 52px; height: 52px; border-radius: 18px; display: grid; place-items: center; font-size: 22px; font-weight: 600; color: var(--warm-deep); background: linear-gradient(145deg, rgba(255,255,255,0.95), rgba(255,226,176,0.6)); border: 1px solid var(--glass-hi); box-shadow: var(--glass-shadow); }
.profile-info { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.profile-info strong { font-size: 16px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 14px; }
.panel-head .panel-title { margin-bottom: 0; }
.filter-tabs { display: flex; gap: 6px; }
.filter-tabs button { border: 1px solid rgba(255,255,255,0.8); background: rgba(255,255,255,0.66); color: var(--ink-soft); padding: 6px 12px; border-radius: 999px; font: inherit; font-size: 12px; cursor: pointer; }
.filter-tabs button.active { color: var(--warm-deep); background: rgba(255,226,176,0.72); font-weight: 600; }
.history-list { display: grid; gap: 12px; }
.history-card { padding: 14px; border-radius: 16px; background: rgba(255,255,255,0.42); border: 1px solid rgba(255,255,255,0.7); }
.history-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 8px; }
.order-id { font-size: 16px; font-weight: 600; color: var(--warm-deep); }
.history-date { margin-left: auto; font-size: 12px; color: var(--ink-faint); }
.history-item { display: flex; align-items: center; gap: 8px; padding: 4px 0; font-size: 13px; }
.history-item .assignee { margin-left: auto; font-size: 12px; color: var(--ink-faint); }
.history-note { margin-top: 8px; font-size: 12px; color: var(--warm-deep); }
.zone-tag { padding: 3px 9px; border-radius: 999px; font-size: 11px; background: rgba(255,255,255,0.7); }
.zone-tag.warm { color: #9a6412; background: rgba(255,226,176,0.8); }
.zone-tag.teal { color: #176e66; background: rgba(190,240,232,0.8); }
.zone-tag.coral { color: #a23f46; background: rgba(255,214,216,0.8); }
</style>
