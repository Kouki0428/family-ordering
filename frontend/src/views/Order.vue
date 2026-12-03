<template>
  <div class="glass-page">
    <div class="glass-shell">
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
        <LiquidCapsule
          tone="light"
          :options="mealOptions"
          :model-value="selectedMealType"
          @update:model-value="selectMeal"
        />
      </div>

      <!-- 菜单 -->
      <div class="panel glass glass-lip">
        <div class="panel-head">
          <h2 class="panel-title">{{ selectedMealType }}菜单 <span class="hint">点 + 加入，点菜品可编辑</span></h2>
          <el-button size="small" type="primary" @click="openAdd">+ 新增菜品</el-button>
        </div>
        <LiquidCapsule
          class="filter-capsule"
          tone="light"
          :options="categoryOptions"
          :model-value="selectedCategory"
          @update:model-value="selectedCategory = $event as string"
        />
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
              <el-button v-if="order.status !== '已取消' && order.status !== '已完成'" text type="danger" size="small" class="cancel-btn" @click="cancelOrder(order)">取消</el-button>
            </div>
            <div v-for="(item, i) in order.items" :key="i" class="my-order-line">
              <div class="my-order-item">
                <span>{{ item.name }} × {{ item.quantity }}</span>
                <span class="zone-tag" :class="zoneClass(item.zone)">{{ item.zone }}</span>
                <span v-if="item.zone === '已完成'" class="rate-link" @click="openRate(order, i)">{{ item.rating ? '修改评价' : '评价' }}</span>
                <span class="assignee">{{ item.assignee_name || '全体' }}</span>
              </div>
              <div v-if="item.rating" class="my-order-rating">
                <el-rate :model-value="item.rating.stars" disabled size="small" />
                <span>{{ item.rating.comment || '暂无评语' }}</span>
                <span class="rating-by">· {{ item.rating.by_name || '家人' }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 吸底购物车 -->
      <div v-if="cart.length" class="cart-bar" @click="cartVisible = true">
        <span class="liquid-refract" aria-hidden="true" />
        <div class="cart-summary">
          <strong>已选 {{ cartCount }} 份 · {{ cart.length }} 道菜</strong>
          <span>{{ cart.map(i => `${i.name}×${i.quantity}·${assigneeLabel(i)}`).join('，') }}</span>
        </div>
        <el-button type="primary" class="glass-confirm" @click.stop="cartVisible = true">
          <span class="liquid-refract" aria-hidden="true" />
          确认报餐
        </el-button>
      </div>
    </div>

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
          <LiquidCapsule
            tone="light"
            :options="timeOptions"
            :model-value="selectedMealTime"
            @update:model-value="setTime($event as string)"
          />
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

    <el-dialog v-model="rateDialog" title="评价菜品" width="min(380px, 92vw)" align-center>
      <div v-if="rateTarget" class="rate-body">
        <p class="rate-dish">{{ rateTarget.item.name }} × {{ rateTarget.item.quantity }}</p>
        <el-rate v-model="rateStars" :colors="['#d8dcd9', '#a9c4bf', '#557B79']" size="large" />
        <el-input v-model="rateComment" type="textarea" :rows="3" maxlength="100" show-word-limit placeholder="味道怎么样？说一下吧" />
      </div>
      <template #footer>
        <el-button @click="rateDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!rateStars" @click="submitRate">提交评价</el-button>
      </template>
    </el-dialog>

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
import LiquidCapsule from '../components/LiquidCapsule.vue'

const router = useRouter()
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))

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
const rateDialog = ref(false)
const rateTarget = ref<{ order: any; index: number; item: any } | null>(null)
const rateStars = ref(5)
const rateComment = ref('')
const meals = [
  { label: '早餐', value: '早餐', icon: '🌅' },
  { label: '午餐', value: '午餐', icon: '☀️' },
  { label: '晚餐', value: '晚餐', icon: '🌙' },
  { label: '夜宵', value: '夜宵', icon: '🌃' },
]
const mealOptions = computed(() => meals.map(m => ({ value: m.value, label: m.label })))
const timeOptions = computed(() => quickTimes.map(t => ({ value: t, label: t })))
const defaultImage = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="200" height="150"><rect fill="%23ece7dd" width="200" height="150"/><text x="100" y="80" font-size="15" fill="%23a89f8e" text-anchor="middle">家的味道</text></svg>'

const selectedCategory = ref('全部')
const categoryFilters = computed(() => ['全部', ...Array.from(new Set(menus.value.map(m => m.category).filter(Boolean)))])
const categoryOptions = computed(() => categoryFilters.value.map(c => ({ value: c, label: c })))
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

const loadMenus = async () => {
  try {
    const list = await menuApi.list(selectedMealType.value)
    menus.value = list
    // 切餐段后旧分类可能不存在，重置为「全部」，避免胶囊在失效项与首项之间来回抽动
    const cats = ['全部', ...Array.from(new Set((list || []).map((m: any) => m.category).filter(Boolean)))]
    if (!cats.includes(selectedCategory.value)) selectedCategory.value = '全部'
  } catch { ElMessage.error('加载菜单失败') }
}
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
const openRate = (order: any, index: number) => {
  rateTarget.value = { order, index, item: order.items[index] }
  rateStars.value = 5
  rateComment.value = ''
  rateDialog.value = true
}
const submitRate = async () => {
  if (!rateTarget.value || !rateStars.value) return
  try {
    const updated = await orderApi.rateItem(rateTarget.value.order.id, rateTarget.value.index, {
      stars: rateStars.value,
      comment: rateComment.value,
    })
    const fresh = updated?.items?.[rateTarget.value.index]
    if (fresh) rateTarget.value.item.rating = fresh.rating
    rateDialog.value = false
    ElMessage.success('评价已提交，已推送给制作人')
    loadMine()
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '评价失败') }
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

let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
onMounted(async () => {
  loadMenus(); loadMine(); loadToClaim()
  try { members.value = await usersApi.listSimple() } catch { /* 忽略 */ }
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'item_zone_changed' || data.type === 'order_status_changed' || data.type === 'order_cancelled' || data.type === 'item_rated') {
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
.claim-banner { display: flex; align-items: center; gap: var(--spacing-16); padding: var(--spacing-16); margin-bottom: var(--spacing-16); cursor: pointer; border-color: rgba(85,123,121,0.4); }
.claim-icon { font-size: 22px; }
.claim-banner strong { font-size: var(--text-body); color: var(--color-focus); }
.claim-banner p { margin: 3px 0 0; font-size: var(--text-label); color: var(--ink-soft); }
.claim-arrow { margin-left: auto; font-size: 22px; color: var(--ink-faint); }
.checkout-time { display: flex; align-items: center; gap: var(--spacing-8); flex-wrap: wrap; padding: var(--spacing-8) var(--spacing-12); border-radius: var(--r-sm); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.08); }
.filter-capsule { margin-bottom: var(--spacing-16); }
.time-label { font-size: var(--text-body); color: var(--ink-soft); white-space: nowrap; }
.time-picker { width: 112px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: var(--spacing-12); margin-bottom: var(--spacing-16); }
.panel-head .panel-title { margin-bottom: 0; }
.dish { cursor: pointer; }
.dish-add-card { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; min-height: 188px; color: var(--ink-soft); font-size: var(--text-body); border: 1px dashed rgba(85,123,121,0.5); background: rgba(255,255,255,0.3); backdrop-filter: blur(4px); -webkit-backdrop-filter: blur(8px); }
.dish-add-card .plus { font-size: 34px; color: var(--color-focus); line-height: 1; }
.my-order-list { display: grid; gap: var(--spacing-12); }
.my-order { padding: var(--spacing-12) var(--spacing-16); border-radius: var(--r-md); background: rgba(228,239,235,0.42); border: 1px solid rgba(255,255,255,0.7); backdrop-filter: blur(3px); -webkit-backdrop-filter: blur(8px); }
.my-order-head { display: flex; align-items: center; gap: var(--spacing-8); margin-bottom: var(--spacing-8); }
.my-order-time { font-size: var(--text-label); color: var(--ink-faint); }
.cancel-btn { margin-left: auto; padding: 3px 6px; }
.my-order-item { display: flex; align-items: center; gap: var(--spacing-8); padding: 4px 0; font-size: var(--text-body); }
.my-order-item .assignee { margin-left: auto; font-size: var(--text-label); color: var(--ink-faint); }
.rate-link { font-size: var(--text-label); color: var(--color-focus); cursor: pointer; text-decoration: underline; white-space: nowrap; }
.my-order-rating { display: flex; align-items: center; gap: 6px; padding: 2px 0 5px; font-size: var(--text-label); color: var(--ink-soft); }
.my-order-rating > span:not(.rating-by) { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rating-by { margin-left: auto; color: var(--ink-faint); white-space: nowrap; }
.rate-body { display: flex; flex-direction: column; gap: 14px; }
.rate-dish { margin: 0; font-weight: var(--font-weight-medium); }
.zone-tag { padding: 3px 9px; border-radius: var(--radius-buttons-and-navigation); font-size: 11px; background: rgba(255,255,255,0.8); }
.zone-tag.warm { color: #6B4A1B; background: rgba(244,236,219,0.94); }
.zone-tag.teal { color: #1F5B56; background: rgba(222,239,235,0.94); }
.zone-tag.coral { color: #8B3F3F; background: rgba(247,232,232,0.94); }
.cart-line { padding: var(--spacing-12) 0; border-bottom: 1px solid rgba(37,65,74,0.1); }
.cart-line-top { display: flex; justify-content: space-between; align-items: center; }
.qty { color: var(--color-focus); }
.qty-ctrl { display: flex; gap: var(--spacing-8); }
.assignee-row { display: flex; align-items: center; gap: var(--spacing-8); margin-top: 10px; font-size: var(--text-label); color: var(--ink-soft); }
.cart-footer { position: sticky; bottom: 0; margin-top: var(--spacing-16); padding: var(--spacing-16) 0; display: flex; flex-direction: column; gap: 10px; background: var(--surface-solid-content); }
.claim-list { display: grid; gap: var(--spacing-12); }
.claim-card { padding: var(--spacing-16); border-radius: var(--r-md); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.06); }
.claim-card p { margin: 6px 0 var(--spacing-12); font-size: var(--text-label); color: var(--ink-soft); }
</style>
