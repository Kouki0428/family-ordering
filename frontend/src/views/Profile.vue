<template>
  <div class="glass-page">
    <div class="glass-shell">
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
          <LiquidCapsule
            tone="light"
            :options="filterOptions"
            :model-value="activeFilter"
            @update:model-value="activeFilter = $event as string"
          />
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
import LiquidCapsule from '../components/LiquidCapsule.vue'

const router = useRouter()
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const isAdmin = computed(() => !!user.value.is_admin)
const orders = ref<any[]>([])
const activeFilter = ref('全部')
const filters = ['全部', '进行中', '已完成', '已取消']
const filterOptions = filters.map(f => ({ value: f, label: f }))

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
.profile-card { display: flex; align-items: center; gap: var(--spacing-16); }
.avatar { width: 56px; height: 56px; border-radius: 18px; display: grid; place-items: center; font-size: 22px; font-weight: var(--font-weight-semibold); color: var(--color-focus); background: var(--color-glass-mist); border: 1px solid var(--glass-hi); }
.profile-info { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.profile-info strong { font-size: var(--text-body-lg); }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: var(--spacing-12); flex-wrap: wrap; margin-bottom: var(--spacing-16); }
.panel-head .panel-title { margin-bottom: 0; }
.history-list { display: grid; gap: var(--spacing-12); }
.history-card { padding: var(--spacing-16); border-radius: var(--r-md); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.06); }
.history-head { display: flex; align-items: center; gap: var(--spacing-8); flex-wrap: wrap; margin-bottom: var(--spacing-8); }
.order-id { font-size: var(--text-body-lg); font-weight: var(--font-weight-semibold); color: var(--color-focus); }
.history-date { margin-left: auto; font-size: var(--text-label); color: var(--ink-faint); }
.history-item { display: flex; align-items: center; gap: var(--spacing-8); padding: 4px 0; font-size: var(--text-body); }
.history-item .assignee { margin-left: auto; font-size: var(--text-label); color: var(--ink-faint); }
.history-note { margin-top: var(--spacing-8); font-size: var(--text-label); color: var(--warm-deep); }
.zone-tag { padding: 3px 9px; border-radius: var(--radius-buttons-and-navigation); font-size: 11px; background: rgba(255,255,255,0.8); }
.zone-tag.warm { color: #6B4A1B; background: rgba(244,236,219,0.94); }
.zone-tag.teal { color: #1F5B56; background: rgba(222,239,235,0.94); }
.zone-tag.coral { color: #8B3F3F; background: rgba(247,232,232,0.94); }
</style>
