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
            <div v-for="entry in zone.items" :key="`${entry.order.id}-${entry.index}`" class="dish-card glass-lip">
              <div class="dish-top">
                <strong>{{ entry.item.name }}</strong>
                <span class="qty">× {{ entry.item.quantity }}</span>
              </div>
              <div class="dish-meta-line">
                <span class="chip">{{ entry.order.meal_type }}</span>
                <span class="chip warm">{{ shortDate(entry.order.meal_date) }}{{ entry.order.meal_time || '07:00' }} 用餐</span>
                <span class="chip">{{ entry.item.assignee_name || '全体' }}</span>
              </div>
              <div class="dish-from">{{ entry.order.username || '家人' }} 点的 · #{{ entry.order.id }}</div>
              <div v-if="entry.order.note" class="dish-note">备注：{{ entry.order.note }}</div>
              <div v-if="entry.item.rating" class="dish-rating">
                <el-rate :model-value="entry.item.rating.stars" disabled size="small" />
                <span class="rating-text">{{ entry.item.rating.comment || '暂无评语' }}</span>
                <span class="rating-from">· {{ entry.item.rating.by_name || '家人' }}</span>
              </div>
              <div class="dish-action">
                <el-button v-if="zone.key === '待认领'" type="success" size="small" :disabled="entry.item.assignee_id !== user.id" @click="act(entry, '待掌勺')">
                  {{ entry.item.assignee_id === user.id ? '认领' : `等 ${entry.item.assignee_name} 认领` }}
                </el-button>
                <el-button v-if="zone.key === '待掌勺'" type="primary" size="small" @click="act(entry, '制作中')">开始制作</el-button>
                <el-button v-if="zone.key === '制作中'" type="success" size="small" @click="act(entry, '已完成')">出餐完成</el-button>
                <el-button v-if="zone.key === '已完成' && canRate(entry)" text type="primary" size="small" @click="openRate(entry)">
                  {{ entry.item.rating ? '修改评价' : '评价这道菜' }}
                </el-button>
              </div>
            </div>
            <div v-if="!zone.items.length" class="zone-empty">{{ zone.empty }}</div>
          </div>
        </section>
      </div>
    </div>

    <el-dialog v-model="rateDialog" title="评价菜品" width="min(380px, 92vw)" align-center>
      <div v-if="rateTarget" class="rate-body">
        <p class="rate-dish">{{ rateTarget.item.name }} × {{ rateTarget.item.quantity }} · 用餐人评价</p>
        <el-rate v-model="rateStars" :colors="['#d8dcd9', '#a9c4bf', '#557B79']" size="large" />
        <el-input v-model="rateComment" type="textarea" :rows="3" maxlength="100" show-word-limit placeholder="味道怎么样？说一下吧" />
      </div>
      <template #footer>
        <el-button @click="rateDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!rateStars" @click="submitRate">提交评价</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { orderApi, offlineSnapshot, offlineSave, reportError } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'
import { nasReachable, startConnectivityCheck, stopConnectivityCheck, markNasOffline } from '../composables/useConnectivity'

const router = useRouter()
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const orders = ref<any[]>([])
const rateDialog = ref(false)
const rateTarget = ref<{ order: any; item: any; index: number } | null>(null)
const rateStars = ref(5)
const rateComment = ref('')
const shortDate = (d?: string) => d ? d.slice(5).replace('-', '/') + ' ' : ''
const myId = computed(() => Number(user.value.id))
// 与后端保持一致：实际出餐人 > 开火人 > 认领人，只取优先级最高的那一个。
// 不能把「认领人」也算进去——用餐人必须先认领自己的菜，但饭可能是别人做的。
const isCook = (entry: any) => {
  const cook = entry.item.done_by ?? entry.item.made_by ?? entry.item.claimed_by
  return cook != null && Number(cook) === myId.value
}
const canRate = (entry: any) => {
  if (isCook(entry)) return false
  const assignee = entry.item.assignee_id
  return assignee == null || Number(assignee) === myId.value
}
const openRate = (entry: any) => {
  rateTarget.value = entry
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
    ElMessage.success('评价已提交，已推送给掌勺人')
  } catch (e: any) { reportError(e, '评价失败') }
}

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

const loadOrders = async () => {
  const cached = offlineSnapshot('/api/orders/active')
  if (Array.isArray(cached)) orders.value = cached
  try {
    const list = await orderApi.listActive()
    orders.value = list
    offlineSave('/api/orders/active', list)
  } catch { markNasOffline(); /* 断网时保留缓存 */ }
}
watch(nasReachable, (ok) => {
  if (!ok) {
    const cached = offlineSnapshot('/api/orders/active')
    if (Array.isArray(cached)) orders.value = cached
  }
})
const act = async (entry: any, zone: string) => {
  try {
    await orderApi.updateItemZone(entry.order.id, entry.index, zone)
    ElMessage.success(zone === '已完成' ? '出餐完成' : '状态已更新')
    loadOrders()
  } catch (e: any) { reportError(e, '更新失败') }
}

let removeCallback: (() => void) | null = null
let refreshTimer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  startConnectivityCheck()
  loadOrders()
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'item_zone_changed' || data.type === 'order_status_changed' || data.type === 'order_cancelled' || data.type === 'order_deleted' || data.type === 'item_rated') {
      loadOrders()
      if (data.type === 'order_created' && data.data?.order?.user_id !== user.value.id) {
        const forMe = (data.data?.assignees || []).some((a: any) => a.id === user.value.id)
        if (forMe) showNotification('有人给你点餐', `${data.data?.order?.username || '家人'} 点了你爱吃的，订单 #${data.data?.order?.id}`, 'warning', 'assigned_to_you')
        else showNotification('新报餐', `订单 #${data.data?.order?.id} 已提交`, 'warning', 'order_created')
      }
      if (data.type === 'item_zone_changed') {
        const claim = data.data?.claim
        const order = data.data?.order || {}
        if (claim && order.user_id === user.value.id && claim.by !== user.value.id) {
          showNotification('有人接下你的报餐啦', `${claim.by_name || '家人'} 接下了「${claim.item_name || '菜品'}」，订单 #${claim.order_id || order.id}`, 'success', 'order_claimed')
        }
      }
      // 只给真正掌勺的人弹评价通知；其他人看板上的星级照常刷新
      if (data.type === 'item_rated' && data.data?.cook_id === user.value.id) {
        const r = data.data.rating || {}
        showNotification('收到菜品评价', `${data.data.item_name || '菜品'} ${r.stars || 0} 星：${r.comment || '暂无评语'}`, 'success', 'item_rated')
      }
    }
  })
  refreshTimer = setInterval(() => {
    if (!document.hidden && nasReachable.value) loadOrders()
  }, 30000)
})
onUnmounted(() => {
  stopConnectivityCheck()
  if (removeCallback) removeCallback()
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<style scoped>
/* 与 dock 同款单层玻璃：接近隐形的填充 + 白边 + 一像素顶缘高光，不叠边带 */
.dish-card {
  position: relative;
  isolation: isolate;
  padding: var(--spacing-12) var(--spacing-16);
  border-radius: var(--r-md);
  background: linear-gradient(160deg, rgb(255 255 255 / 10%), rgb(228 239 235 / 16%));
  border: 1px solid rgb(255 255 255 / 88%);
  box-shadow:
    inset 0 1px 0 rgb(255 255 255 / 98%),
    inset 0 -1px 0 rgb(37 65 74 / 10%),
    0 14px 36px -14px rgb(8 24 38 / 28%);
  backdrop-filter: blur(2px) saturate(150%);
  -webkit-backdrop-filter: blur(10px) saturate(160%);
}
.dish-card::after {
  content: '';
  position: absolute;
  left: 8%; right: 8%; top: 0;
  height: 1px;
  border-radius: inherit;
  pointer-events: none;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.98) 24%, rgba(255,255,255,0.45) 68%, transparent);
}
.rate-body { display: flex; flex-direction: column; gap: 14px; }
.rate-dish { margin: 0; font-weight: var(--font-weight-medium); }
.dish-rating { display: flex; align-items: center; gap: 6px; margin-top: 8px; padding-top: 8px; border-top: 1px solid rgba(37,65,74,0.1); font-size: var(--text-label); color: var(--ink-soft); }
.rating-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rating-from { margin-left: auto; color: var(--ink-faint); white-space: nowrap; }
.dish-top { display: flex; justify-content: space-between; align-items: center; font-size: var(--text-body); }
.qty { color: var(--color-focus); }
.dish-meta-line { display: flex; gap: var(--spacing-8); margin-top: var(--spacing-8); flex-wrap: wrap; }
.dish-from { margin-top: var(--spacing-8); font-size: var(--text-label); color: var(--ink-faint); }
.dish-note { margin-top: 6px; font-size: var(--text-label); color: var(--warm-deep); }
.dish-action { margin-top: 10px; display: flex; justify-content: flex-end; }
</style>
