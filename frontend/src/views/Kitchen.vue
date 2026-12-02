<template>
  <div class="glass-kitchen">
    <div class="glass-shell">
      <div class="glass-card glass-topbar">
        <div class="glass-brand">
          <div class="glass-mark">🍳</div>
          <div>
            <h1 class="glass-title">后厨订单大屏</h1>
            <p class="glass-subtitle">新订单会实时出现在这里</p>
          </div>
        </div>
        <div class="glass-actions">
          <span class="glass-chip" :class="wsConnected ? 'teal' : 'coral'">
            <span class="pulse-dot">{{ wsConnected ? '●' : '○' }}</span>
            {{ wsConnected ? '已连接' : '已断开' }}
          </span>
          <span class="glass-chip warm">待确认 {{ pendingCount }}</span>
          <span class="glass-chip teal">制作中 {{ makingCount }}</span>
        </div>
      </div>

      <div v-if="activeOrders.length === 0" class="glass-card glass-section glass-empty">
        暂无待处理订单
      </div>
      <div v-else class="glass-order-grid">
        <div
          v-for="order in activeOrders"
          :key="order.id"
          class="glass-order-card kitchen-card"
          :class="order.status === '待确认' ? 'pending' : 'making'"
        >
          <div class="glass-order-head">
            <span class="glass-order-id">#{{ order.id }}</span>
            <span class="glass-chip" :class="order.status === '待确认' ? 'warm' : 'teal'">
              {{ order.status }}
            </span>
            <span class="glass-chip">{{ order.meal_type }} · {{ order.username || '家人' }}</span>
          </div>
          <div v-for="(item, index) in order.items" :key="index" class="glass-order-item kitchen-item">
            <span>{{ item.name }}</span>
            <span>× {{ item.quantity }}</span>
          </div>
          <div v-if="order.note" class="kitchen-note">备注：{{ order.note }}</div>
          <div class="order-actions">
            <el-button
              v-if="order.status === '待确认'"
              type="primary"
              @click="updateStatus(order.id, '预订')"
            >
              确认订单
            </el-button>
            <el-button
              v-if="order.status === '预订'"
              type="success"
              @click="updateStatus(order.id, '已完成')"
            >
              完成
            </el-button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { orderApi } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'

const { wsConnected, onMessage } = useWebSocket()

const orders = ref<any[]>([])
let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null

const activeOrders = computed(() => orders.value)

const pendingCount = computed(() => orders.value.filter(o => o.status === '待确认').length)
const makingCount = computed(() => orders.value.filter(o => o.status === '预订').length)

const loadOrders = async () => {
  try {
    orders.value = await orderApi.listActive()
  } catch (e) {
    ElMessage.error('加载订单失败')
  }
}

const updateStatus = async (orderId: number, status: string) => {
  try {
    await orderApi.updateStatus(orderId, status)
    ElMessage.success('状态已更新')
    loadOrders()
  } catch (e) {
    ElMessage.error('更新失败')
  }
}

onMounted(() => {
  loadOrders()

  // 注册 WebSocket 消息回调
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'order_status_changed') {
      // 自动刷新订单
      loadOrders()

      // 显示通知
      if (data.type === 'order_created') {
        showNotification(
          '新订单',
          `订单 #${data.data?.order?.id} 已提交`,
          'warning'
        )
      }
    }
  })

  // 定期刷新（兜底）
  refreshTimer = setInterval(loadOrders, 30000)
})

onUnmounted(() => {
  if (removeCallback) {
    removeCallback()
  }
  if (refreshTimer) {
    clearInterval(refreshTimer)
  }
})
</script>

<style scoped>
.pulse-dot {
  display: inline-block;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.5; }
}

.glass-kitchen .glass-order-id {
  font-size: 24px;
  color: #ffcf83;
}

.glass-kitchen .glass-order-card {
  font-size: 17px;
}

.glass-order-card.pending { border-color: rgba(232, 163, 61, 0.4); }
.glass-order-card.making { border-color: rgba(55, 168, 155, 0.4); }

.kitchen-item {
  font-size: 19px;
  padding: 9px 0;
}

.kitchen-note {
  margin-top: 12px;
  padding: 9px 12px;
  border-radius: 12px;
  font-size: 15px;
  color: #ffcf83;
  background: rgba(232, 163, 61, 0.12);
  border: 1px solid rgba(232, 163, 61, 0.22);
}

.order-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
