<template>
  <div class="glass-page">
    <div class="glass-shell">
      <!-- 顶部栏 -->
      <div class="glass-card glass-topbar">
        <div class="glass-brand">
          <div class="glass-mark">🍽️</div>
          <div>
            <h1 class="glass-title">家庭点餐</h1>
            <p class="glass-subtitle">选好餐段，给家人加点菜</p>
          </div>
          <span class="glass-chip" :class="currentMode === 'cook' ? 'warm' : 'teal'">
            {{ currentMode === 'cook' ? '👨‍🍳 做餐模式' : '🍽️ 订餐模式' }}
          </span>
          <span class="glass-chip" :class="wsConnected ? 'teal' : 'coral'">
            <span class="pulse-dot">{{ wsConnected ? '●' : '○' }}</span>
            {{ wsConnected ? '实时连接' : '已断开' }}
          </span>
        </div>
        <div class="glass-actions">
          <el-button
            :type="currentMode === 'cook' ? 'success' : 'default'"
            @click="toggleMode"
          >
            {{ currentMode === 'cook' ? '切换到订餐' : '切换到做餐' }}
          </el-button>
          <el-button type="primary" :disabled="cart.length === 0" @click="cartVisible = true">
            购物车 ({{ cart.length }})
          </el-button>
          <el-button text @click="logout">退出</el-button>
        </div>
      </div>

      <!-- 做餐模式：待确认 / 制作中订单 -->
      <div v-if="currentMode === 'cook'" class="glass-card glass-section">
        <h2 class="glass-section-title">📋 待确认订单</h2>
        <div v-if="pendingOrders.length === 0" class="glass-empty">
          暂无待确认订单，先让别人点几道菜吧
        </div>
        <div v-else class="glass-order-grid">
          <div v-for="order in pendingOrders" :key="order.id" class="glass-order-card pending">
            <div class="glass-order-head">
              <span class="glass-order-id">#{{ order.id }}</span>
              <span class="glass-chip warm">待确认</span>
              <span class="glass-chip">{{ order.meal_type }} · {{ order.username || '家人' }}</span>
              <span class="glass-order-time">{{ formatDate(order.created_at) }}</span>
            </div>
            <div v-for="(item, index) in order.items" :key="index" class="glass-order-item">
              <span>{{ item.name }}</span>
              <span>× {{ item.quantity }}</span>
            </div>
            <div v-if="order.note" class="glass-order-note">备注：{{ order.note }}</div>
            <div class="order-actions">
              <el-button type="success" @click="updateOrderStatus(order.id, '预订')">
                确认订单（开始制作）
              </el-button>
            </div>
          </div>
        </div>

        <h2 v-if="makingOrders.length" class="glass-section-title making-title">🍳 制作中</h2>
        <div v-if="makingOrders.length" class="glass-order-grid">
          <div v-for="order in makingOrders" :key="order.id" class="glass-order-card making">
            <div class="glass-order-head">
              <span class="glass-order-id">#{{ order.id }}</span>
              <span class="glass-chip teal">制作中</span>
              <span class="glass-chip">{{ order.meal_type }} · {{ order.username || '家人' }}</span>
              <span class="glass-order-time">{{ formatDate(order.created_at) }}</span>
            </div>
            <div v-for="(item, index) in order.items" :key="index" class="glass-order-item">
              <span>{{ item.name }}</span>
              <span>× {{ item.quantity }}</span>
            </div>
            <div v-if="order.note" class="glass-order-note">备注：{{ order.note }}</div>
            <div class="order-actions">
              <el-button type="success" @click="updateOrderStatus(order.id, '已完成')">
                完成
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- 餐段选择 -->
      <div class="glass-card glass-section">
        <h2 class="glass-section-title">选择餐段</h2>
        <el-radio-group v-model="selectedMealType" @change="loadMenus">
          <el-radio-button label="早餐">🌅 早餐</el-radio-button>
          <el-radio-button label="午餐">☀️ 午餐</el-radio-button>
          <el-radio-button label="晚餐">🌙 晚餐</el-radio-button>
          <el-radio-button label="夜宵">🌃 夜宵</el-radio-button>
        </el-radio-group>
      </div>

      <!-- 菜单列表 -->
      <div class="glass-card glass-section">
        <h2 class="glass-section-title">{{ selectedMealType }}菜单</h2>
        <div v-if="menus.length === 0" class="glass-empty">
          这个餐段还没有菜品，让管理员去后台添加吧
        </div>
        <div v-else class="glass-menu-grid">
          <div v-for="menu in menus" :key="menu.id" class="glass-menu-card">
            <div class="glass-menu-media">
              <img :src="menu.image_url || defaultImage" :alt="menu.name" />
            </div>
            <div class="glass-menu-body">
              <h3 class="glass-menu-title">{{ menu.name }}</h3>
              <p class="glass-menu-meta">{{ menu.category }} · {{ menu.description || '家的味道' }}</p>
            </div>
            <button class="glass-add" type="button" @click="addToCart(menu)">+</button>
          </div>
        </div>
      </div>

      <!-- 购物车悬浮条 -->
      <div v-if="cart.length > 0" class="glass-cart-bar">
        <div class="cart-summary">
          <strong>已选 {{ cart.length }} 项</strong>
          <span>{{ cart.map(i => `${i.name}×${i.quantity}`).join('、') }}</span>
        </div>
        <div class="glass-actions">
          <el-button @click="cartVisible = true">查看购物车</el-button>
          <el-button type="primary" @click="submitOrder">提交预订</el-button>
        </div>
      </div>

      <!-- 购物车弹窗 -->
      <el-drawer v-model="cartVisible" title="购物车" direction="rtl" size="380px">
        <div v-if="cart.length === 0" class="glass-empty">购物车是空的</div>
        <div v-else class="cart-list">
          <div v-for="(item, index) in cart" :key="index" class="cart-item">
            <span>{{ item.name }} × {{ item.quantity }}</span>
            <el-button type="danger" circle size="small" @click="removeFromCart(index)">×</el-button>
          </div>
        </div>
        <div class="cart-footer">
          <el-input v-model="note" placeholder="备注（如：少辣、不要香菜等）" />
          <el-button type="primary" :disabled="cart.length === 0" @click="submitOrder">
            提交预订
          </el-button>
        </div>
      </el-drawer>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { menuApi, orderApi } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'

const router = useRouter()
const { wsConnected, onMessage } = useWebSocket()

const menus = ref<any[]>([])
const cart = ref<any[]>([])
const note = ref('')
const cartVisible = ref(false)
const selectedMealType = ref('早餐')
const pendingOrders = ref<any[]>([])
const makingOrders = ref<any[]>([])
const currentMode = ref<'order' | 'cook'>('order')
const defaultImage = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="200" height="150"><rect fill="%23e0e0e0" width="200" height="150"/><text x="100" y="80" font-size="14" fill="%23999" text-anchor="middle">暂无图片</text></svg>'

const loadMenus = async () => {
  try {
    menus.value = await menuApi.list(selectedMealType.value)
  } catch (e) {
    ElMessage.error('加载菜单失败')
  }
}

const loadCookOrders = async () => {
  try {
    const allOrders = await orderApi.listAll()
    pendingOrders.value = allOrders.filter((o: any) => o.status === '待确认')
    makingOrders.value = allOrders.filter((o: any) => o.status === '预订')
  } catch (e) {
    console.error('加载订单失败')
  }
}

const addToCart = (menu: any) => {
  const existing = cart.value.find(item => item.menu_id === menu.id)
  if (existing) {
    existing.quantity++
  } else {
    cart.value.push({
      menu_id: menu.id,
      name: menu.name,
      quantity: 1,
    })
  }
  cartVisible.value = true
  ElMessage.success(`已加入：${menu.name}`)
}

const removeFromCart = (index: number) => {
  cart.value.splice(index, 1)
}

const submitOrder = async () => {
  if (cart.value.length === 0) return
  try {
    await orderApi.create({
      items: cart.value,
      note: note.value,
      meal_type: selectedMealType.value,
    })
    ElMessage.success('预订已提交，等待确认')
    cart.value = []
    note.value = ''
    cartVisible.value = false
  } catch (e) {
    ElMessage.error('下单失败')
  }
}

const updateOrderStatus = async (orderId: number, status: string) => {
  try {
    await orderApi.updateStatus(orderId, status)
    ElMessage.success(status === '已完成' ? '订单已完成' : '订单已确认，开始制作')
    loadCookOrders()
  } catch (e) {
    ElMessage.error('更新失败')
  }
}

const toggleMode = () => {
  currentMode.value = currentMode.value === 'cook' ? 'order' : 'cook'
  if (currentMode.value === 'cook') {
    loadCookOrders()
  }
}

const formatDate = (date: string) => {
  return new Date(date).toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const logout = () => {
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  router.push('/login')
}

// 监听 WebSocket 消息
let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  currentMode.value = 'order'
  loadMenus()

  // 注册 WebSocket 消息回调
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'order_status_changed') {
      // 做餐模式下自动刷新待确认订单
      if (currentMode.value === 'cook') {
        loadCookOrders()
      }

      // 显示通知
      if (data.type === 'order_created') {
        showNotification(
          '新订单',
          `订单 #${data.data?.order?.id} 已提交，等待确认`,
          'warning'
        )
      } else if (data.type === 'order_status_changed') {
        showNotification(
          '订单更新',
          `订单 #${data.data?.order?.id} 状态已更新`,
          'success'
        )
      }
    }
  })
})

onUnmounted(() => {
  if (removeCallback) {
    removeCallback()
  }
  if (refreshTimer) {
    clearInterval(refreshTimer)
  }
})

// 定期刷新做餐订单（每 30 秒兜底）
refreshTimer = setInterval(() => {
  if (currentMode.value === 'cook') {
    loadCookOrders()
  }
}, 30000)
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

.making-title { margin-top: 26px; }

.glass-order-card.pending { border-color: rgba(232, 163, 61, 0.45); }
.glass-order-card.making { border-color: rgba(55, 168, 155, 0.45); }

.order-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

.cart-summary {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.cart-summary strong { font-size: 14px; }

.cart-summary span {
  font-size: 12px;
  color: var(--glass-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 58vw;
}

.cart-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid rgba(120, 135, 160, 0.14);
}

.cart-footer {
  position: sticky;
  bottom: 0;
  margin-top: 20px;
  padding: 16px 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: rgba(248, 249, 253, 0.92);
  backdrop-filter: blur(14px);
}
</style>
