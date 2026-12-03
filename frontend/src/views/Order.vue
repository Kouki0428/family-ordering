<template>
  <div class="glass-page">
    <div class="glass-shell">
      <div class="glass glass-lip glass-topbar">
        <div class="glass-brand">
          <div class="glass-mark">🍜</div>
          <div>
            <h1 class="glass-title">家庭报餐</h1>
            <p class="glass-subtitle">选菜、指定给谁，提交后等人认领掌勺</p>
          </div>
        </div>
        <div class="glass-actions">
          <nav class="desktop-nav">
            <button class="active">🍽️ 报餐</button>
            <button @click="router.push('/kitchen')">🍳 后厨</button>
            <button v-if="isAdmin" @click="router.push('/admin')">⚙️ 管理</button>
            <button @click="router.push('/profile')">👤 我的</button>
          </nav>
          <span class="chip" :class="wsConnected ? 'teal' : 'coral'"><i class="dot"></i>{{ wsConnected ? '实时同步' : '已断开' }}</span>
          <span class="chip">{{ user?.username }}</span>
          <el-button text size="small" @click="logout">退出</el-button>
        </div>
      </div>

      <!-- 待我认领 -->
      <div v-if="toClaimCount" class="claim-banner glass glass-lip" @click="showClaim = true">
        <span class="claim-icon">✋</span>
        <div>
          <strong>有 {{ toClaimCount }} 道菜等你认领</strong>
          <p>点这里查看并确认</p>
        </div>
        <span class="claim-arrow">›</span>
      </div>

      <!-- 餐段 -->
      <div class="panel glass glass-lip">
        <h2 class="panel-title">选择餐段</h2>
        <div class="segment">
          <button v-for="m in meals" :key="m.value" :class="{ active: selectedMealType === m.value }" @click="selectMeal(m.value)">{{ m.icon }} {{ m.label }}</button>
        </div>
      </div>

      <!-- 菜单 -->
      <div class="panel glass glass-lip">
        <div class="panel-head">
          <h2 class="panel-title">{{ selectedMealType }}菜单 <span class="hint">点 + 加入，点菜品可编辑</span></h2>
          <el-button size="small" type="primary" @click="openAdd">+ 新增菜品</el-button>
        </div>
        <div class="category-filter">
          <button v-for="c in categoryFilters" :key="c" :class="{ active: selectedCategory === c }" @click="selectedCategory = c">{{ c }}</button>
        </div>
        <div class="menu-grid">
          <div v-for="menu in filteredMenus" :key="menu.id" class="dish" @click="openEdit(menu)">
            <div class="dish-media"><img :src="menu.image_url || defaultImage" :alt="menu.name" /></div>
            <div class="dish-body">
              <h3 class="dish-name">{{ menu.name }}</h3>
              <p class="dish-meta">{{ menu.category }} · {{ menu.description || '家的味道' }}</p>
            </div>
            <button class="dish-add" type="button" @click.stop="addToCart(menu)">+</button>
          </div>
          <button class="dish dish-add-card" type="button" @click="openAdd">
            <span class="plus">+</span><span>新增菜品</span>
          </button>
        </div>
      </div>

      <!-- 我的报餐 -->
      <div class="panel glass glass-lip">
        <h2 class="panel-title">我的报餐 <span class="hint">{{ myOrders.length }} 单</span></h2>
        <div v-if="!myOrders.length" class="empty">还没有报过餐</div>
        <div v-else class="my-order-list">
          <div v-for="order in myOrders" :key="order.id" class="my-order">
            <div class="my-order-head">
              <span class="chip warm">{{ order.meal_type }}</span>
              <span class="chip">{{ order.meal_time || '07:00' }} 用餐</span>
              <span class="my-order-time">{{ formatDate(order.created_at) }}</span>
              <span class="chip" :class="statusClass(order.status)">{{ order.status }}</span>
              <el-button v-if="order.status !== '已取消'" text type="danger" size="small" class="cancel-btn" @click="cancelOrder(order)">取消</el-button>
            </div>
            <div v-for="(item, i) in order.items" :key="i" class="my-order-item">
              <span>{{ item.name }} × {{ item.quantity }}</span>
              <span class="zone-tag" :class="zoneClass(item.zone)">{{ item.zone }}</span>
              <span class="assignee">{{ item.assignee_name || '全体' }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 吸底购物车 -->
      <div v-if="cart.length" class="cart-bar" @click="cartVisible = true">
        <div class="cart-summary">
          <strong>已选 {{ cartCount }} 份 · {{ cart.length }} 道菜</strong>
          <span>{{ cart.map(i => `${i.name}×${i.quantity}·${assigneeLabel(i)}`).join('，') }}</span>
        </div>
        <el-button type="primary" @click.stop="cartVisible = true">确认报餐</el-button>
      </div>
    </div>

    <MobileTabbar active="order" />

    <!-- 购物车：每道菜指定用餐人 -->
    <el-drawer v-model="cartVisible" title="报餐购物车" direction="rtl" size="min(420px, 100%)">
      <div v-if="!cart.length" class="empty">购物车是空的</div>
      <div v-else class="cart-list">
        <div v-for="(item, i) in cart" :key="i" class="cart-line">
          <div class="cart-line-top">
            <div><strong>{{ item.name }}</strong> <span class="qty">× {{ item.quantity }}</span></div>
            <div class="qty-ctrl">
              <el-button size="small" circle @click="decCart(i)">−</el-button>
              <el-button size="small" circle type="primary" @click="item.quantity++">+</el-button>
            </div>
          </div>
          <div class="assignee-row">
            <span>给谁吃</span>
            <el-select v-model="item.assignee_id" size="small" style="flex: 1">
              <el-option label="全体" :value="null" />
              <el-option v-for="u in members" :key="u.id" :label="u.id === user.id ? `${u.username}（我）` : u.username" :value="u.id" />
            </el-select>
          </div>
        </div>
      </div>
      <div class="cart-footer">
        <div class="checkout-time">
          <span class="time-label">用餐时间</span>
          <div class="time-quick">
            <button v-for="t in quickTimes" :key="t" :class="{ active: selectedMealTime === t }" @click="setTime(t)">{{ t }}</button>
          </div>
          <el-time-picker
            v-model="timePicker"
            format="HH:mm"
            value-format="HH:mm"
            placeholder="自定义"
            size="small"
            class="time-picker"
            @change="onTimeChange"
          />
        </div>
        <el-input v-model="note" placeholder="备注（少辣、不要香菜等）" />
        <el-button type="primary" class="login-submit" :disabled="!cart.length" @click="submitOrder">提交报餐</el-button>
      </div>
    </el-drawer>

    <!-- 待我认领抽屉 -->
    <el-drawer v-model="showClaim" title="待我认领的菜" direction="rtl" size="min(420px, 100%)">
      <div v-if="!toClaimItems.length" class="empty">没有待认领的菜</div>
      <div v-else class="claim-list">
        <div v-for="entry in toClaimItems" :key="`${entry.order.id}-${entry.index}`" class="claim-card">
          <div><strong>{{ entry.item.name }}</strong> × {{ entry.item.quantity }}</div>
          <p>{{ entry.order.meal_type }} · {{ entry.order.username || '家人' }} 点的</p>
          <el-button type="success" size="small" @click="claim(entry)">认领这道菜</el-button>
        </div>
      </div>
    </el-drawer>

    <MenuEditDialog v-model="menuDialog" :initial-meal="selectedMealType" :edit-menu="editingMenu" @saved="loadMenus" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { menuApi, orderApi, usersApi } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'
import MenuEditDialog from '../components/MenuEditDialog.vue'
import MobileTabbar from '../components/MobileTabbar.vue'

const router = useRouter()
const { wsConnected, onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const isAdmin = computed(() => !!user.value.is_admin)

const menus = ref<any[]>([])
const members = ref<any[]>([])
const myOrders = ref<any[]>([])
const toClaimOrders = ref<any[]>([])
const cart = ref<any[]>([])
const note = ref('')
const cartVisible = ref(false)
const showClaim = ref(false)
const selectedMealType = ref('早餐')
const selectedMealTime = ref('07:00')
const timePicker = ref('07:00')
const quickTimes = ['07:00', '13:00', '18:00', '00:00']
const menuDialog = ref(false)
const editingMenu = ref<any>(null)
const meals = [
  { label: '早餐', value: '早餐', icon: '🌅' },
  { label: '午餐', value: '午餐', icon: '☀️' },
  { label: '晚餐', value: '晚餐', icon: '🌙' },
  { label: '夜宵', value: '夜宵', icon: '🌃' },
]
const defaultImage = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="200" height="150"><rect fill="%23ece7dd" width="200" height="150"/><text x="100" y="80" font-size="15" fill="%23a89f8e" text-anchor="middle">家的味道</text></svg>'

const selectedCategory = ref('全部')
const categoryFilters = computed(() => ['全部', ...Array.from(new Set(menus.value.map(m => m.category).filter(Boolean)))])
const filteredMenus = computed(() => selectedCategory.value === '全部'
  ? menus.value
  : menus.value.filter(m => m.category === selectedCategory.value))

const cartCount = computed(() => cart.value.reduce((s, i) => s + i.quantity, 0))
const toClaimItems = computed(() => {
  const out: any[] = []
  for (const order of toClaimOrders.value) {
    order.items.forEach((item: any, index: number) => {
      if (item.zone === '待认领' && item.assignee_id === user.value.id) {
        out.push({ order, item, index })
      }
    })
  }
  return out
})
const toClaimCount = computed(() => toClaimItems.value.length)

const loadMenus = async () => { try { menus.value = await menuApi.list(selectedMealType.value) } catch { ElMessage.error('加载菜单失败') } }
const loadMine = async () => { try { myOrders.value = await orderApi.listMine() } catch { ElMessage.error('加载报餐记录失败') } }
const loadToClaim = async () => { try { toClaimOrders.value = await orderApi.listToClaim() } catch { ElMessage.error('加载待认领失败') } }
const mealDefaults: Record<string, string> = { '早餐': '07:00', '午餐': '13:00', '晚餐': '18:00', '夜宵': '00:00' }
const setTime = (t: string) => { selectedMealTime.value = t; timePicker.value = t }
const selectMeal = (m: string) => {
  selectedMealType.value = m
  setTime(mealDefaults[m] || '07:00')
  loadMenus()
}
const onTimeChange = (v: string) => { if (v) selectedMealTime.value = v }

const openAdd = () => { editingMenu.value = null; menuDialog.value = true }
const openEdit = (menu: any) => { editingMenu.value = menu; menuDialog.value = true }

const addToCart = (menu: any) => {
  const existing = cart.value.find(i => i.menu_id === menu.id && i.assignee_id === user.value.id)
  if (existing) existing.quantity++
  else cart.value.push({ menu_id: menu.id, name: menu.name, quantity: 1, assignee_id: user.value.id })
  ElMessage.success(`已加入：${menu.name}`)
}
const decCart = (i: number) => { if (cart.value[i].quantity > 1) cart.value[i].quantity--; else cart.value.splice(i, 1) }
const assigneeLabel = (item: any) => {
  if (item.assignee_id === null) return '全体'
  const m = members.value.find(u => u.id === item.assignee_id)
  return m?.username || '指定'
}
const submitOrder = async () => {
  if (!cart.value.length) return
  try {
    await orderApi.create({ items: cart.value, note: note.value, meal_type: selectedMealType.value, meal_time: selectedMealTime.value })
    ElMessage.success('报餐已提交')
    cart.value = []; note.value = ''; cartVisible.value = false
    loadMine()
  } catch { ElMessage.error('提交失败') }
}
const claim = async (entry: any) => {
  try {
    await orderApi.updateItemZone(entry.order.id, entry.index, '待掌勺')
    ElMessage.success('已认领，进入待掌勺')
    loadToClaim(); loadMine()
    if (!toClaimItems.value.length) showClaim.value = false
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '认领失败') }
}
const zoneClass = (zone: string) => zone === '待认领' ? 'warm' : zone === '待掌勺' ? 'teal' : zone === '制作中' ? 'coral' : ''
const statusClass = (s: string) => s === '已完成' ? 'teal' : s === '已取消' ? 'coral' : ''
const cancelOrder = async (order: any) => {
  try {
    await ElMessageBox.confirm(
      `确定取消 #${order.id} 这笔报餐吗？取消后家人将无法继续接单。`,
      '取消报餐',
      { type: 'warning', confirmButtonText: '确定取消', cancelButtonText: '再想想' },
    )
  } catch { return }
  try {
    await orderApi.cancel(order.id)
    ElMessage.success('已取消')
    loadMine(); loadToClaim()
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '取消失败') }
}
const formatDate = (d: string) => new Date(d).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })
const logout = () => { localStorage.removeItem('token'); localStorage.removeItem('user'); router.replace('/login') }

let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
onMounted(async () => {
  loadMenus(); loadMine(); loadToClaim()
  try { members.value = await usersApi.listSimple() } catch { /* 忽略 */ }
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'item_zone_changed' || data.type === 'order_status_changed' || data.type === 'order_cancelled') {
      loadMine(); loadToClaim()
      if (data.type === 'order_created') showNotification('新报餐', `订单 #${data.data?.order?.id} 已提交`, 'warning')
      else if (data.type === 'order_cancelled') showNotification('订单取消', `订单 #${data.data?.order?.id} 已取消`, 'warning')
    }
  })
  refreshTimer = setInterval(() => { loadMine(); loadToClaim() }, 30000)
})
onUnmounted(() => {
  if (removeCallback) removeCallback()
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<style scoped>
.desktop-nav { display: flex; gap: 4px; margin-right: 6px; }
.desktop-nav button { border: 1px solid rgba(255,255,255,0.8); background: rgba(255,255,255,0.66); color: var(--ink-soft); padding: 8px 12px; border-radius: 12px; font: inherit; font-size: 12px; cursor: pointer; }
.desktop-nav button.active { color: var(--warm-deep); background: rgba(255,226,176,0.72); font-weight: 600; }
@media (max-width: 720px) { .desktop-nav { display: none; } }
.claim-banner { display: flex; align-items: center; gap: 14px; padding: 14px 18px; margin-bottom: 18px; cursor: pointer; border-color: rgba(242,163,60,0.5); }
.claim-icon { font-size: 24px; }
.claim-banner strong { font-size: 14px; color: var(--warm-deep); }
.claim-banner p { margin: 3px 0 0; font-size: 12px; color: var(--ink-soft); }
.claim-arrow { margin-left: auto; font-size: 24px; color: var(--ink-faint); }
.checkout-time { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; padding: 10px 12px; border-radius: 14px; background: rgba(255,255,255,0.42); border: 1px solid rgba(255,255,255,0.7); }
.category-filter { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 14px; }
.category-filter button { border: 1px solid rgba(255,255,255,0.8); background: rgba(255,255,255,0.66); color: var(--ink-soft); padding: 6px 12px; border-radius: 999px; font: inherit; font-size: 12px; cursor: pointer; }
.category-filter button.active { color: var(--warm-deep); background: rgba(255,226,176,0.72); font-weight: 600; border-color: rgba(242,163,60,0.5); }
.time-label { font-size: 13px; color: var(--ink-soft); white-space: nowrap; }
.time-quick { display: flex; gap: 6px; flex-wrap: wrap; }
.time-quick button { border: 1px solid rgba(255,255,255,0.8); background: rgba(255,255,255,0.66); color: var(--ink-soft); padding: 6px 10px; border-radius: 12px; font: inherit; font-size: 12px; cursor: pointer; }
.time-quick button.active { color: var(--warm-deep); background: rgba(255,226,176,0.72); font-weight: 600; }
.time-picker { width: 112px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.panel-head .panel-title { margin-bottom: 0; }
.dish { cursor: pointer; }
.dish-add-card { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 188px; color: var(--ink-soft); font-size: 13px; border: 1px dashed rgba(242,163,60,0.6); background: rgba(255,255,255,0.4); }
.dish-add-card .plus { font-size: 34px; color: var(--warm-deep); line-height: 1; }
.my-order-list { display: grid; gap: 12px; }
.my-order { padding: 12px 14px; border-radius: 14px; background: rgba(255,255,255,0.42); border: 1px solid rgba(255,255,255,0.7); }
.my-order-head { display: flex; align-items: center; gap: 8px; margin-bottom: 8px; }
.my-order-time { font-size: 12px; color: var(--ink-faint); }
.cancel-btn { margin-left: auto; padding: 3px 6px; }
.my-order-item { display: flex; align-items: center; gap: 8px; padding: 4px 0; font-size: 13px; }
.my-order-item .assignee { margin-left: auto; font-size: 12px; color: var(--ink-faint); }
.zone-tag { padding: 3px 9px; border-radius: 999px; font-size: 11px; background: rgba(255,255,255,0.7); }
.zone-tag.warm { color: #9a6412; background: rgba(255,226,176,0.8); }
.zone-tag.teal { color: #176e66; background: rgba(190,240,232,0.8); }
.zone-tag.coral { color: #a23f46; background: rgba(255,214,216,0.8); }
.cart-line { padding: 12px 0; border-bottom: 1px solid rgba(120,135,160,0.14); }
.cart-line-top { display: flex; justify-content: space-between; align-items: center; }
.qty { color: var(--warm-deep); }
.qty-ctrl { display: flex; gap: 6px; }
.assignee-row { display: flex; align-items: center; gap: 10px; margin-top: 10px; font-size: 12px; color: var(--ink-soft); }
.cart-footer { position: sticky; bottom: 0; margin-top: 18px; padding: 14px 0; display: flex; flex-direction: column; gap: 10px; background: rgba(246,248,252,0.92); backdrop-filter: blur(14px); }
.claim-list { display: grid; gap: 12px; }
.claim-card { padding: 14px; border-radius: 14px; background: rgba(255,255,255,0.5); border: 1px solid rgba(255,255,255,0.8); }
.claim-card p { margin: 6px 0 12px; font-size: 12px; color: var(--ink-soft); }
</style>
