<template>
  <div class="glass-page">
    <div class="glass-shell">
      <!-- 顶部胶囊栏：左=通知设置，右=在线状态 -->
      <div class="top-capsules">
        <NotificationBell inline />
        <el-popover placement="bottom-end" :width="200" trigger="click" popper-class="glass-popper">
          <template #reference>
            <button class="top-capsule glass glass-lip">
              <span class="online-dot" :class="{ on: nasReachable }" />
              <span>{{ nasReachable ? `在线 ${onlineUsers.length} 人` : '未连接' }}</span>
            </button>
          </template>
          <div class="online-list">
            <div v-if="!nasReachable" class="empty">当前离线，正在显示缓存数据<span v-if="syncAtLabel"> · 更新于 {{ syncAtLabel }}</span></div>
            <div v-for="m in onlineMembers" :key="m.id" class="online-member">
              <span class="online-dot on" /><span>{{ m.name }}</span>
            </div>
            <div v-if="!onlineMembers.length" class="empty">暂无成员在线</div>
          </div>
        </el-popover>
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
        <LiquidCapsule
          tone="light"
          adaptive
          :options="mealOptions"
          :model-value="selectedMealType"
          @update:model-value="selectMeal"
        />
      </div>

      <!-- 菜单 -->
      <div class="panel glass glass-lip">
        <div class="panel-head">
          <h2 class="panel-title"><span class="phrase-group"><span class="nowrap">{{ selectedMealType }}</span><wbr /><span class="nowrap">菜单</span></span> <span class="hint phrase-group"><span class="nowrap">点 + 加入，</span><wbr /><span class="nowrap">点菜品可编辑</span></span></h2>
          <el-button size="small" type="primary" @click="openAdd">+ 新增菜品</el-button>
        </div>
        <LiquidCapsule
          class="filter-capsule"
          tone="light"
          adaptive
          :options="categoryOptions"
          :model-value="selectedCategory"
          @update:model-value="selectedCategory = $event as string"
        />
        <div class="menu-grid">
          <div v-for="menu in filteredMenus" :key="menu.id" class="dish" :class="{ 'dish-noimg': !resolveAssetUrl(menu.image_url) }" @click="openEdit(menu)">
            <div v-if="resolveAssetUrl(menu.image_url)" class="dish-media"><img :src="resolveAssetUrl(menu.image_url)" :alt="menu.name" loading="lazy" decoding="async" /></div>
            <div class="dish-body">
              <h3 class="dish-name">{{ menu.name }}</h3>
              <p class="dish-meta">{{ menu.category }}<template v-if="menu.description"> · {{ menu.description }}</template></p>
            </div>
            <button class="dish-add" type="button" @click.stop="addToCart(menu)">+</button>
          </div>
        </div>
      </div>

      <!-- 我的报餐 -->
      <div class="panel glass glass-lip">
        <h2 class="panel-title">我的报餐 <span class="hint">最近 24 小时 · {{ recentOrders.length }} 单</span></h2>
        <div v-if="!recentOrders.length" class="empty">最近 24 小时还没有报过餐</div>
        <div v-else class="my-order-list">
          <div v-for="order in recentOrders" :key="order.id" class="my-order">
            <div class="my-order-head">
              <span class="chip warm">{{ order.meal_type }}</span>
              <span class="chip">{{ mealDateLabel(order.meal_date) }} {{ order.meal_time || '07:00' }} 用餐</span>
              <span class="my-order-time">{{ formatDate(order.created_at) }}</span>
              <span class="chip" :class="statusClass(order.status)">{{ order.status }}</span>
              <el-button v-if="order.status !== '已取消' && order.status !== '已完成'" text type="danger" size="small" class="cancel-btn" @click="cancelOrder(order)">取消</el-button>
            </div>
            <div v-for="(item, i) in order.items" :key="i" class="my-order-line">
              <div class="my-order-item">
                <span>{{ item.name }} × {{ item.quantity }}</span>
                <span class="zone-tag" :class="zoneClass(item.zone)">{{ item.zone }}</span>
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
              <button class="qty-round" type="button" aria-label="减少" @click="decCart(i)">−</button>
              <span class="qty-num">{{ item.quantity }}</span>
              <button class="qty-round primary" type="button" aria-label="增加" @click="item.quantity++">+</button>
            </div>
          </div>
          <div class="assignee-row">
            <span class="assignee-label">给谁吃</span>
            <div class="assignee-chips">
              <button
                type="button"
                class="assignee-chip"
                :class="{ selected: item.assignee_id === null }"
                @click="item.assignee_id = null"
              >全体</button>
              <button
                v-for="u in members"
                :key="u.id"
                type="button"
                class="assignee-chip"
                :class="{ selected: item.assignee_id === u.id }"
                @click="item.assignee_id = u.id"
              >{{ u.id === user.id ? '我' : u.username }}</button>
            </div>
          </div>
        </div>
      </div>
      <div class="cart-footer">
        <div class="checkout-time">
          <span class="time-label">用餐时间</span>
          <LiquidCapsule
            tone="light"
            adaptive
            :options="timeOptions"
            :model-value="selectedMealTime"
            @update:model-value="setTime($event as string)"
          />
          <button class="time-custom" type="button" @click="dateSheetVisible = true">
            <span class="time-custom-icon">📅</span>
            <span>{{ dateLabel }}</span>
          </button>
        </div>
        <el-input v-model="note" placeholder="备注（少辣、不要香菜等）" />
        <el-button type="primary" class="login-submit" :disabled="!cart.length" @click="submitOrder">提交报餐</el-button>
      </div>
    </el-drawer>

    <DateTimeSheet
      v-model="dateSheetVisible"
      :date="selectedMealDate"
      :time="selectedMealTime"
      @confirm="onDateTimeConfirm"
    />

    <GlassConfirm ref="confirmRef" />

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
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { menuApi, orderApi, usersApi, offlineSnapshot, offlineSave, offlineMenusForMeal, offlineMergeMenus, offlineGetSyncAt, reportError } from '../api'
import { useWebSocket, showNotification, onlineUsers, wsConnected } from '../composables/useWebSocket'
import { nasReachable, startConnectivityCheck, stopConnectivityCheck, markNasOffline } from '../composables/useConnectivity'
import { lastSyncAt } from '../composables/useSync'
import MenuEditDialog from '../components/MenuEditDialog.vue'
import LiquidCapsule from '../components/LiquidCapsule.vue'
import DateTimeSheet from '../components/DateTimeSheet.vue'
import GlassConfirm from '../components/GlassConfirm.vue'
import NotificationBell from '../components/NotificationBell.vue'
import { resolveAssetUrl } from '../utils/url'

const router = useRouter()
const confirmRef = ref<InstanceType<typeof GlassConfirm> | null>(null)
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))

// 离线卡片展示缓存最近更新时间（原生持久化）
const syncAtLabel = ref('')
const refreshSyncLabel = () => {
  const raw = offlineGetSyncAt()
  if (!raw) { syncAtLabel.value = ''; return }
  const d = new Date(raw)
  syncAtLabel.value = isNaN(d.getTime()) ? '' : `${pad2(d.getMonth() + 1)}/${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
}
watch(lastSyncAt, () => refreshSyncLabel())

const menus = ref<any[]>([])
const members = ref<any[]>([])
const myOrders = ref<any[]>([])
// 只显示最近 24 小时的报餐
const recentOrders = computed(() => {
  const cutoff = Date.now() - 24 * 60 * 60 * 1000
  return myOrders.value.filter(o => {
    if (!o.created_at) return false
    const t = new Date(o.created_at).getTime()
    return !isNaN(t) && t >= cutoff
  })
})
const toClaimOrders = ref<any[]>([])
const cart = ref<any[]>([])
const note = ref('')
const cartVisible = ref(false)
const showClaim = ref(false)
const selectedMealType = ref('早餐')
const pad2 = (n: number) => String(n).padStart(2, '0')
const todayStr = () => { const d = new Date(); return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}` }
const selectedMealDate = ref(todayStr())
const selectedMealTime = ref('07:00')
const dateSheetVisible = ref(false)
const dateLabel = computed(() => {
  const t = todayStr()
  const d = selectedMealDate.value
  const day = d === t ? '今天' : d === `${new Date(Date.now() + 86400000).getFullYear()}-${pad2(new Date(Date.now() + 86400000).getMonth() + 1)}-${pad2(new Date(Date.now() + 86400000).getDate())}` ? '明天' : d.slice(5).replace('-', '/')
  return `${day} ${selectedMealTime.value}`
})
const quickTimes = ['07:00', '13:00', '18:00', '00:00']
const menuDialog = ref(false)
const editingMenu = ref<any>(null)
const meals = [
  { label: '早餐', value: '早餐', icon: '🌅' },
  { label: '午餐', value: '午餐', icon: '☀️' },
  { label: '晚餐', value: '晚餐', icon: '🌙' },
  { label: '夜宵', value: '夜宵', icon: '🌃' },
  { label: '其它', value: '其它', icon: '🍽️' },
]
const mealOptions = computed(() => meals.map(m => ({ value: m.value, label: m.label })))
const timeOptions = computed(() => quickTimes.map(t => ({ value: t, label: t })))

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
const onlineMembers = computed(() => members.value.filter((m: any) => onlineUsers.value.includes(m.id)))

// 离线时先用原生持久化缓存填充界面，再尝试网络刷新；网络失败也不清空已有数据
const hydrateFromCache = (url: string, target: { value: any }) => {
  const cached = offlineSnapshot(url)
  if (Array.isArray(cached)) target.value = cached
}
// 兼容旧数据里写作「其他」的分类，统一显示为「其它」
const normalizeMenuCategory = (list: any[]) =>
  (list || []).map((m: any) => m && m.category === '其他' ? { ...m, category: '其它' } : m)
// 菜单优先从跨餐段累积缓存按当前餐段筛选，避免只拿到最后加载餐段的几道菜
const hydrateMenus = () => {
  const cached = normalizeMenuCategory(offlineMenusForMeal(selectedMealType.value))
  if (cached.length) menus.value = cached
  else {
    const snap = normalizeMenuCategory(offlineSnapshot('/api/menus/'))
    if (Array.isArray(snap)) menus.value = snap
  }
}
// 前台断网时立即用缓存重新填满，避免刷新请求把界面数据带走
const hydrateAllFromCache = () => {
  hydrateMenus()
  hydrateFromCache('/api/orders/mine', myOrders)
  hydrateFromCache('/api/orders/to-claim', toClaimOrders)
  hydrateFromCache('/api/users/simple', members)
}
const handleOffline = () => hydrateAllFromCache()
// NAS 不可达（不论是否飞行模式）时立刻回填缓存
watch(nasReachable, (ok) => { if (!ok) hydrateAllFromCache() })

const loadMenus = async () => {
  hydrateMenus()
  try {
    const list = normalizeMenuCategory(await menuApi.list(selectedMealType.value))
    menus.value = list
    offlineMergeMenus(list)
    offlineSave('/api/menus/', list)
    if (selectedCategory.value === '其他') selectedCategory.value = '其它'
    // 切餐段后旧分类可能不存在，重置为「全部」，避免胶囊在失效项与首项之间来回抽动
    const cats = ['全部', ...Array.from(new Set((list || []).map((m: any) => m.category).filter(Boolean)))]
    if (!cats.includes(selectedCategory.value)) selectedCategory.value = '全部'
  } catch { markNasOffline(); /* 断网时保留缓存数据，不弹错 */ }
}
const loadMine = async () => {
  hydrateFromCache('/api/orders/mine', myOrders)
  try {
    const list = await orderApi.listMine()
    myOrders.value = list
    offlineSave('/api/orders/mine', list)
  } catch { markNasOffline(); /* 断网时保留缓存数据 */ }
}
const loadToClaim = async () => {
  hydrateFromCache('/api/orders/to-claim', toClaimOrders)
  try {
    const list = await orderApi.listToClaim()
    toClaimOrders.value = list
    offlineSave('/api/orders/to-claim', list)
  } catch { markNasOffline(); /* 断网时保留缓存数据 */ }
}
const mealDefaults: Record<string, string> = { '早餐': '07:00', '午餐': '13:00', '晚餐': '18:00', '夜宵': '00:00' }
const setTime = (t: string) => { selectedMealTime.value = t }
const selectMeal = (m: string) => {
  selectedMealType.value = m
  // 餐段联动：日期回到今天，时间填该餐段默认值（用户仍可在弹层改）
  selectedMealDate.value = todayStr()
  if (m === '其它') {
    // 「其它」餐段：默认时间取当前点餐时刻
    const d = new Date()
    setTime(`${pad2(d.getHours())}:${pad2(d.getMinutes())}`)
  } else {
    setTime(mealDefaults[m] || '07:00')
  }
  loadMenus()
}
const mealDateLabel = (d?: string) => {
  if (!d) return ''
  const t = todayStr()
  const tomorrow = new Date(Date.now() + 86400000)
  const tm = `${tomorrow.getFullYear()}-${pad2(tomorrow.getMonth() + 1)}-${pad2(tomorrow.getDate())}`
  if (d === t) return '今天'
  if (d === tm) return '明天'
  return d.slice(5).replace('-', '/')
}
const onDateTimeConfirm = (payload: { date: string; time: string }) => {
  selectedMealDate.value = payload.date
  selectedMealTime.value = payload.time
}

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
    await orderApi.create({ items: cart.value, note: note.value, meal_type: selectedMealType.value, meal_date: selectedMealDate.value, meal_time: selectedMealTime.value })
    ElMessage.success('报餐已提交')
    cart.value = []; note.value = ''; cartVisible.value = false
    loadMine()
  } catch (e: any) { reportError(e, '提交失败') }
}
const claim = async (entry: any) => {
  try {
    await orderApi.updateItemZone(entry.order.id, entry.index, '待掌勺')
    ElMessage.success('已认领，进入待掌勺')
    loadToClaim(); loadMine()
    if (!toClaimItems.value.length) showClaim.value = false
  } catch (e: any) { reportError(e, '认领失败') }
}
const zoneClass = (zone: string) => zone === '待认领' ? 'warm' : zone === '待掌勺' ? 'teal' : zone === '制作中' ? 'coral' : zone === '已取消' ? 'void' : ''
const statusClass = (s: string) => s === '已完成' ? 'teal' : s === '已取消' ? 'coral' : ''
const cancelOrder = async (order: any) => {
  try {
    const ok = await confirmRef.value?.open({
      title: '取消报餐',
      message: `确定取消 #${order.id} 这笔报餐吗？取消后家人将无法继续接单。`,
      confirmText: '确定取消',
      cancelText: '再想想',
    })
    if (!ok) return
  } catch { return }
  try {
    await orderApi.cancel(order.id)
    ElMessage.success('已取消')
    loadMine(); loadToClaim()
  } catch (e: any) { reportError(e, '取消失败') }
}
const formatDate = (d: string) => new Date(d).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' })

let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
onMounted(async () => {
  hydrateAllFromCache()
  refreshSyncLabel()
  window.addEventListener('offline', handleOffline)
  startConnectivityCheck()
  loadMenus(); loadMine(); loadToClaim()
  try {
    const list = await usersApi.listSimple()
    members.value = list
    offlineSave('/api/users/simple', list)
  } catch { markNasOffline(); /* 忽略，保留缓存 */ }
  removeCallback = onMessage((data) => {
    if (!nasReachable.value) return
    if (data.type === 'order_created' || data.type === 'item_zone_changed' || data.type === 'order_status_changed' || data.type === 'order_cancelled' || data.type === 'order_deleted' || data.type === 'item_rated') {
      loadMine(); loadToClaim()
      if (data.type === 'order_created') {
        const order = data.data?.order || {}
        // 自己下的单不给自己推任何通知
        if (order.user_id !== user.value.id) {
          const forMe = (data.data?.assignees || []).some((a: any) => a.id === user.value.id)
          if (forMe) {
            showNotification('有人给你点餐', `${order.username || '家人'} 点了你爱吃的，订单 #${order.id}`, 'warning', 'assigned_to_you')
          } else {
            showNotification('新报餐', `订单 #${order.id} 已提交`, 'warning', 'order_created')
          }
        }
      }
      else if (data.type === 'item_zone_changed') {
        const claim = data.data?.claim
        const order = data.data?.order || {}
        if (claim && order.user_id === user.value.id && claim.by !== user.value.id) {
          showNotification('有人接下你的报餐啦', `${claim.by_name || '家人'} 接下了「${claim.item_name || '菜品'}」，订单 #${claim.order_id || order.id}`, 'success', 'order_claimed')
        }
      }
      else if (data.type === 'order_cancelled') showNotification('订单取消', `订单 #${data.data?.order?.id} 已取消`, 'warning', 'order_cancelled')
    }
  })
  refreshTimer = setInterval(() => {
    // 后台不可见或 NAS 不可达时都不发请求，避免覆盖缓存与耗电
    if (document.hidden || !nasReachable.value) return
    loadMine(); loadToClaim()
  }, 30000)
})
onUnmounted(() => {
  stopConnectivityCheck()
  window.removeEventListener('offline', handleOffline)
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
.time-custom {
  display: inline-flex; align-items: center; gap: 6px;
  min-height: 36px; padding: 6px 14px;
  border-radius: var(--radius-buttons-and-navigation);
  border: 1px solid rgba(85,123,121,0.32);
  background: rgba(255,255,255,0.66); color: var(--color-ink);
  font: inherit; font-size: var(--text-label); cursor: pointer;
  transition: transform 140ms ease, background 140ms ease;
}
.time-custom:active { transform: scale(.96); }
.time-custom-icon { font-size: 14px; line-height: 1; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: var(--spacing-12); margin-bottom: var(--spacing-16); }
.panel-head .panel-title { margin-bottom: 0; }
.dish { cursor: pointer; }
.my-order-list {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr));
  gap: var(--spacing-12);
  align-items: start;
}
.my-order { min-width: 0; box-sizing: border-box; padding: var(--spacing-12) var(--spacing-16); border-radius: var(--r-md); background: rgba(228,239,235,0.42); border: 1px solid rgba(255,255,255,0.7); backdrop-filter: blur(3px); -webkit-backdrop-filter: blur(8px); }
.my-order-head { display: flex; align-items: center; flex-wrap: wrap; min-width: 0; gap: var(--spacing-8); margin-bottom: var(--spacing-8); }
.my-order-time { font-size: var(--text-label); color: var(--ink-faint); }
.cancel-btn { margin-left: auto; padding: 3px 6px; }
.my-order-item { display: flex; align-items: center; gap: var(--spacing-8); min-width: 0; padding: 4px 0; font-size: var(--text-body); }
.my-order-item > span:first-child { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.my-order-item .assignee { margin-left: auto; font-size: var(--text-label); color: var(--ink-faint); }
.my-order-rating { display: flex; align-items: center; gap: 6px; padding: 2px 0 5px; font-size: var(--text-label); color: var(--ink-soft); }
.my-order-rating > span:not(.rating-by) { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rating-by { margin-left: auto; color: var(--ink-faint); white-space: nowrap; }
.zone-tag { padding: 3px 9px; border-radius: var(--radius-buttons-and-navigation); font-size: 11px; background: rgba(255,255,255,0.8); }
.zone-tag.warm { color: #6B4A1B; background: rgba(244,236,219,0.94); }
.zone-tag.teal { color: #1F5B56; background: rgba(222,239,235,0.94); }
.zone-tag.coral { color: #8B3F3F; background: rgba(247,232,232,0.94); }
.zone-tag.void { color: #8A9493; background: rgba(232,236,235,0.9); text-decoration: line-through; }
.cart-line { padding: var(--spacing-12) 0; border-bottom: 1px solid rgba(37,65,74,0.1); }
.cart-line-top { display: flex; justify-content: space-between; align-items: center; }
.qty { color: var(--color-focus); }
.qty-ctrl { display: flex; align-items: center; gap: var(--spacing-12); }
.qty-ctrl .qty-round {
  width: 40px; height: 40px; flex: 0 0 40px;
  display: inline-flex; align-items: center; justify-content: center;
  border-radius: 50%; border: 1px solid rgba(85,123,121,0.45);
  background: rgba(255,255,255,0.7); color: var(--color-focus);
  font-size: 22px; line-height: 1; cursor: pointer; padding: 0;
  transition: transform 140ms ease, background 140ms ease;
}
.qty-ctrl .qty-round:active { transform: scale(.9); }
.qty-ctrl .qty-round.primary {
  background: var(--color-focus); color: #fff; border-color: var(--color-focus);
}
.qty-ctrl .qty-num { min-width: 24px; text-align: center; font-weight: var(--font-weight-semibold); font-size: var(--text-body); }
.assignee-row { display: flex; flex-direction: column; align-items: stretch; gap: var(--spacing-8); margin-top: var(--spacing-12); font-size: var(--text-label); color: var(--ink-soft); }
.assignee-label { color: var(--ink-faint); }
.assignee-chips { display: flex; flex-wrap: wrap; gap: var(--spacing-8); }
.assignee-chip {
  padding: 8px 16px; min-height: 36px;
  border-radius: var(--radius-buttons-and-navigation);
  border: 1px solid rgba(85,123,121,0.3);
  background: rgba(255,255,255,0.6); color: var(--ink-soft);
  font: inherit; font-size: var(--text-label); cursor: pointer;
  transition: transform 140ms ease, background 140ms ease, color 140ms ease;
}
.assignee-chip:active { transform: scale(.94); }
.assignee-chip.selected {
  background: var(--color-focus); color: #fff; border-color: var(--color-focus);
  box-shadow: 0 4px 12px -4px rgba(85,123,121,0.5);
}
.cart-footer { position: sticky; bottom: 0; margin-top: var(--spacing-16); padding: var(--spacing-16) 0; display: flex; flex-direction: column; gap: 10px; background: var(--surface-solid-content); }
.claim-list { display: grid; gap: var(--spacing-12); }
.claim-card { padding: var(--spacing-16); border-radius: var(--r-md); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.06); }
.claim-card p { margin: 6px 0 var(--spacing-12); font-size: var(--text-label); color: var(--ink-soft); }
/* 顶部胶囊栏 */
.top-capsules { display: flex; align-items: center; justify-content: space-between; gap: var(--spacing-12); margin-bottom: var(--spacing-16); }
.top-capsule { box-sizing: border-box; display: inline-flex; align-items: center; gap: 8px; height: 36px; padding: 0 16px; border-radius: var(--radius-buttons-and-navigation); border: 1px solid var(--glass-hi); background: var(--color-glass-mist); color: var(--ink); font-size: var(--text-label); cursor: pointer; transition: transform .15s; }
.top-capsule:active { transform: scale(.97); }
.cap-emoji { font-size: 14px; }
.online-dot { width: 8px; height: 8px; border-radius: 50%; background: #B7C0BE; display: inline-block; }
.online-dot.on { background: #35B37E; box-shadow: 0 0 0 3px rgba(53,179,126,.15); }
.online-list { display: grid; gap: 8px; }
.online-member { display: flex; align-items: center; gap: 8px; font-size: var(--text-body); }
</style>
