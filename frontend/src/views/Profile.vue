<template>
  <div class="glass-page">
    <div class="glass-shell">
      <!-- 账户信息（常驻顶部） -->
      <div class="panel glass glass-lip">
        <h2 class="panel-title">账户信息</h2>
        <div class="profile-card">
          <div class="avatar">{{ (user.username || '?').slice(0, 1).toUpperCase() }}</div>
          <div class="profile-info">
            <strong>{{ user.username }}</strong>
            <span class="chip role-chip" :class="isAdmin ? 'warm' : ''">{{ isAdmin ? '管理员' : '家庭成员' }}</span>
          </div>
          <div class="profile-actions">
            <el-button v-if="isNativeApp" class="profile-btn" size="small" @click="openNativeSettings">服务器设置</el-button>
            <el-button class="profile-btn" size="small" @click="openAccount">修改信息</el-button>
            <el-button class="profile-btn" type="danger" text size="small" @click="logout">退出登录</el-button>
          </div>
        </div>
      </div>

      <!-- 二级菜单 -->
      <div class="panel glass glass-lip subnav-panel">
        <LiquidCapsule
          tone="light"
          adaptive
          :options="tabOptions"
          :model-value="activeTab"
          @update:model-value="activeTab = $event as string"
        />
      </div>

      <!-- 历史报餐 -->
      <div v-if="activeTab === 'history'" class="panel glass glass-lip">
        <div class="panel-head">
          <h2 class="panel-title">历史报餐 <span class="hint">{{ orders.length }} 单</span></h2>
          <LiquidCapsule
            tone="light"
            adaptive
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
              <span class="chip">{{ shortDate(order.meal_date) }}{{ order.meal_time || '07:00' }} 用餐</span>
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

      <!-- 订单历史（格子图） -->
      <div v-else-if="activeTab === 'archive'" class="archive-page">
        <div class="panel glass glass-lip">
          <div class="panel-head">
            <h2 class="panel-title">订单历史 <span class="hint">已完成菜品 · 共 {{ archiveTotal }} 道</span></h2>
          </div>
          <div class="archive-filters">
            <div class="filter-row">
              <label>人员</label>
              <el-select v-model="archiveUser" clearable placeholder="全部成员" style="width: 160px" @change="loadArchive">
                <el-option v-for="u in archiveUsers" :key="u.id" :label="u.name" :value="u.id" />
              </el-select>
            </div>
            <div class="filter-row">
              <label>年份</label>
              <el-select v-model="archiveYear" style="width: 110px" @change="loadArchive">
                <el-option v-for="y in yearOptions" :key="y" :label="`${y} 年`" :value="y" />
              </el-select>
            </div>
            <div class="filter-row">
              <label>月份</label>
              <el-select v-model="archiveMonth" clearable placeholder="全年" style="width: 110px" @change="loadArchive">
                <el-option v-for="m in 12" :key="m" :label="`${m} 月`" :value="m" />
              </el-select>
            </div>
            <div class="filter-row">
              <label>日期</label>
              <el-date-picker v-model="archiveDate" type="date" value-format="YYYY-MM-DD" placeholder="全天" style="width: 160px" @change="loadArchive" />
            </div>
          </div>

          <!-- GitHub 风格格子图 -->
          <div class="heatmap-wrap">
            <div class="heatmap-months">
              <span v-for="tick in monthTicks" :key="tick.label" :style="{ left: `${((tick.col - 1) / heatmapWeeks) * 100}%` }">{{ tick.label }}</span>
            </div>
            <div class="heatmap-body">
              <div class="heatmap-weekdays"><span>一</span><span>三</span><span>五</span></div>
              <div class="heatmap-grid" :style="{ gridTemplateColumns: `repeat(${heatmapWeeks}, minmax(0, 1fr))` }">
                <div v-for="cell in heatmapCells" :key="cell.date" class="heatmap-cell" :class="`level-${cell.level}`" :title="`${cell.date} · ${cell.count} 道菜`" @click="pickDate(cell.date)">
                  <span v-if="cell.count" class="cell-count">{{ cell.count }}</span>
                </div>
              </div>
            </div>
            <div class="heatmap-legend">
              <span>少</span>
              <i v-for="n in 5" :key="n" class="heatmap-cell" :class="`level-${n - 1}`" />
              <span>多</span>
            </div>
          </div>
        </div>

        <div class="panel glass glass-lip">
          <h2 class="panel-title">完成记录 <span class="hint">{{ archiveRecords.length }} 条</span></h2>
          <div v-if="!archiveRecords.length" class="empty">没有符合条件的记录</div>
          <div v-else class="archive-list">
            <div v-for="(r, i) in archiveRecords" :key="i" class="archive-record">
              <span class="chip warm">{{ r.date }} {{ r.time }}</span>
              <strong>{{ r.name }} × {{ r.quantity }}</strong>
              <span class="chip">用餐人 {{ r.eater }}</span>
              <span class="chip" v-if="r.cook">掌勺 {{ r.cook }}</span>
              <span class="order-id">#{{ r.order_id }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 通知 -->
      <div v-else class="notify-page">
        <!-- 系统通知 -->
        <div class="panel glass glass-lip">
          <div class="panel-head">
            <h2 class="panel-title">系统通知 <span class="hint">应用内铃铛 + 手机推送</span></h2>
            <el-switch v-model="notifyCfg.notify_system" active-text="开启" inactive-text="关闭" />
          </div>
          <div class="notify-form">
            <div class="notify-row">
              <label>接收的消息</label>
              <div class="notify-types">
                <el-checkbox v-for="t in notifyTypeOptions" :key="t.value" v-model="checkedSystemTypes" :value="t.value" :disabled="!notifyCfg.notify_system">
                  {{ t.label }}
                </el-checkbox>
              </div>
            </div>
          </div>
          <p class="tip">关闭后不再弹应用内通知、不显示铃铛角标，也不推手机系统通知。不勾选任何类型则接收全部。</p>
        </div>

        <!-- 邮箱通知 -->
        <div class="panel glass glass-lip">
          <h2 class="panel-title">邮箱通知 <span class="hint">走公网，手机在外网也能收到</span></h2>
          <div class="notify-form">
            <div class="notify-row">
              <label>收件邮箱</label>
              <el-input v-model="notifyCfg.notify_email" placeholder="留空则不接收邮件通知" />
            </div>
            <div class="notify-row">
              <label>接收的消息</label>
              <div class="notify-types">
                <el-checkbox v-for="t in notifyTypeOptions" :key="t.value" v-model="checkedTypes" :value="t.value">
                  {{ t.label }}
                </el-checkbox>
              </div>
            </div>
          </div>
          <p class="tip">不勾选任何类型则接收全部。发件邮箱由管理员在「管理 → 邮件设置」中配置。</p>
        </div>

        <div class="notify-actions">
          <el-button type="primary" @click="saveNotify">保存设置</el-button>
        </div>
      </div>
    </div>

    <el-dialog v-model="accountDialog" title="修改信息" width="min(400px, 92vw)" align-center>
      <div class="account-form">
        <div class="account-field">
          <label>用户名</label>
          <el-input v-model="newUsername" maxlength="30" placeholder="输入新用户名" />
        </div>
        <div class="account-sep">修改密码（留空则不修改）</div>
        <div class="password-form">
          <el-input v-model="oldPassword" type="password" show-password placeholder="当前密码" />
          <el-input v-model="newPassword" type="password" show-password placeholder="新密码（至少 4 位）" />
          <el-input v-model="confirmPassword" type="password" show-password placeholder="再次输入新密码" @keyup.enter="saveAccount" />
        </div>
      </div>
      <template #footer>
        <el-button @click="accountDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!canSaveAccount" @click="saveAccount">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi, orderApi, settingsApi, offlineSnapshot, offlineSave, offlineHistoryAll, clearOfflineCacheForUser, reportError } from '../api'
import { useWebSocket } from '../composables/useWebSocket'
import { nasReachable, startConnectivityCheck, stopConnectivityCheck, markNasOffline } from '../composables/useConnectivity'
import { setSystemNotifyPref } from '../composables/useNotifications'
import LiquidCapsule from '../components/LiquidCapsule.vue'
import { isNativeApp, openNativeSettings } from '../utils/native'

const router = useRouter()
const route = useRoute()
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const isAdmin = computed(() => !!user.value.is_admin)
const orders = ref<any[]>([])

const tabOptions = [
  { value: 'history', label: '历史报餐' },
  { value: 'archive', label: '订单历史' },
  { value: 'notify', label: '通知' },
]
const activeTab = ref((route.query.tab as string) || 'history')

const activeFilter = ref('全部')
const accountDialog = ref(false)
const newUsername = ref('')
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
// 用户名有变化，或密码三项全部填写时才可保存（单独改用户名也允许）
const nameChanged = computed(() => !!newUsername.value.trim() && newUsername.value.trim() !== user.value.username)
const passwordFilled = computed(() => !!(oldPassword.value || newPassword.value || confirmPassword.value))
const canSaveAccount = computed(() => nameChanged.value || passwordFilled.value)
const filters = ['全部', '进行中', '已完成', '已取消']
const filterOptions = filters.map(f => ({ value: f, label: f }))

// 订单历史（格子图）
const archiveUser = ref<number | null>(null)
const archiveYear = ref(new Date().getFullYear())
const archiveMonth = ref<number | null>(null)
const archiveDate = ref<string>('')
const archiveUsers = ref<{ id: number; name: string }[]>([])
const archiveDays = ref<Record<string, number>>({})
const archiveRecords = ref<any[]>([])
const archiveTotal = computed(() => Object.values(archiveDays.value).reduce((a, b) => a + b, 0))
const yearOptions = computed(() => {
  const y = new Date().getFullYear()
  return Array.from({ length: 6 }, (_, i) => y - i)
})

// 生成全年格子（按周列、周一起始），与 GitHub 贡献图一致
const heatmapCells = computed(() => {
  const year = archiveYear.value
  const start = new Date(year, 0, 1)
  // 调整到所在周周一
  const day = (start.getDay() + 6) % 7
  start.setDate(start.getDate() - day)
  const cells: { date: string; count: number; level: number }[] = []
  const cur = new Date(start)
  // 生成到年末所在周周日
  const end = new Date(year, 11, 31)
  const endDay = (end.getDay() + 6) % 7
  end.setDate(end.getDate() + (6 - endDay))
  while (cur <= end) {
    const iso = `${cur.getFullYear()}-${String(cur.getMonth() + 1).padStart(2, '0')}-${String(cur.getDate()).padStart(2, '0')}`
    const count = archiveDays.value[iso] || 0
    cells.push({ date: iso, count, level: count === 0 ? 0 : Math.min(4, Math.ceil(count / 2)) })
    cur.setDate(cur.getDate() + 1)
  }
  return cells
})
const heatmapWeeks = computed(() => Math.max(1, Math.ceil(heatmapCells.value.length / 7)))
// 月份标签按格子实际周列定位（每 7 天一列）
const monthTicks = computed(() => {
  const year = archiveYear.value
  const ticks: { label: string; col: number }[] = []
  for (let m = 1; m <= 12; m++) {
    const first = new Date(year, m - 1, 1)
    const idx = heatmapCells.value.findIndex(c => c.date === `${year}-${String(m).padStart(2,'0')}-01`)
    if (idx >= 0) ticks.push({ label: `${m}月`, col: Math.floor(idx / 7) + 1 })
  }
  return ticks
})

// 全量历史缓存按当前筛选条件在前端过滤，离线也能切年份/月份/日期/人员
const filterFullHistory = (data: any) => {
  const days: Record<string, number> = {}
  for (const [d, n] of Object.entries(data?.days || {})) {
    const day = String(d)
    if (archiveYear.value && !day.startsWith(`${archiveYear.value}-`)) continue
    if (archiveMonth.value && Number(day.slice(5, 7)) !== archiveMonth.value) continue
    if (archiveDate.value && day !== archiveDate.value) continue
    days[day] = Number(n) || 0
  }
  const records = (data?.records || []).filter((r: any) => {
    const day = String(r.date || '')
    if (archiveYear.value && !day.startsWith(`${archiveYear.value}-`)) return false
    if (archiveMonth.value && Number(day.slice(5, 7)) !== archiveMonth.value) return false
    if (archiveDate.value && day !== archiveDate.value) return false
    if (archiveUser.value !== null && r.eater_id !== archiveUser.value) return false
    return true
  })
  return { days, records, users: data?.users }
}

const loadArchive = async () => {
  const full = offlineHistoryAll()
  if (!nasReachable.value && full) {
    const filtered = filterFullHistory(full)
    archiveDays.value = filtered.days
    archiveRecords.value = filtered.records
    if (filtered.users) archiveUsers.value = filtered.users
    return
  }
  const cached = offlineSnapshot('/api/orders/history')
  if (cached && typeof cached === 'object') {
    archiveDays.value = cached.days || {}
    archiveRecords.value = cached.records || []
    if (cached.users) archiveUsers.value = cached.users
  }
  try {
    const params: any = { year: archiveYear.value }
    if (archiveUser.value !== null) params.user_id = archiveUser.value
    if (archiveMonth.value) params.month = archiveMonth.value
    if (archiveDate.value) params.date = archiveDate.value
    const r = await orderApi.history(params)
    archiveDays.value = r.days || {}
    archiveRecords.value = r.records || []
    if (r.users) archiveUsers.value = r.users
    offlineSave('/api/orders/history', r)
  } catch {
    markNasOffline()
    if (full) {
      const filtered = filterFullHistory(full)
      archiveDays.value = filtered.days
      archiveRecords.value = filtered.records
      if (filtered.users) archiveUsers.value = filtered.users
    }
  }
}
const pickDate = (d: string) => { archiveDate.value = archiveDate.value === d ? '' : d; loadArchive() }

const notifyTypeOptions = [
  { value: 'order_created', label: '新报餐' },
  { value: 'assigned_to_you', label: '有人给你点餐' },
  { value: 'order_claimed', label: '有人接单' },
  { value: 'order_done', label: '菜品已齐' },
  { value: 'item_rated', label: '菜品评价' },
  { value: 'order_cancelled', label: '订单取消' },
]
const notifyCfg = ref({
  notify_system: true,
  notify_system_types: [] as string[],
  notify_email: '',
  notify_types: [] as string[],
})
const checkedSystemTypes = ref<string[]>([])
const checkedTypes = ref<string[]>([])

const filteredOrders = computed(() => {
  if (activeFilter.value === '全部') return orders.value
  if (activeFilter.value === '已完成') return orders.value.filter(o => o.status === '已完成')
  if (activeFilter.value === '已取消') return orders.value.filter(o => o.status === '已取消')
  return orders.value.filter(o => !['已完成', '已取消'].includes(o.status))
})

const loadOrders = async () => {
  const cached = offlineSnapshot('/api/orders/mine')
  if (Array.isArray(cached)) orders.value = cached
  try {
    const list = await orderApi.listMine()
    orders.value = list
    offlineSave('/api/orders/mine', list)
  } catch { markNasOffline(); /* 断网时保留缓存 */ }
}
watch(nasReachable, (ok) => {
  if (ok) return
  const cachedOrders = offlineSnapshot('/api/orders/mine')
  if (Array.isArray(cachedOrders)) orders.value = cachedOrders
  const cachedArchive = offlineSnapshot('/api/orders/history')
  if (cachedArchive && typeof cachedArchive === 'object') {
    archiveDays.value = cachedArchive.days || {}
    archiveRecords.value = cachedArchive.records || []
    if (cachedArchive.users) archiveUsers.value = cachedArchive.users
  }
})
const loadNotify = async () => {
  try {
    const r = await settingsApi.getNotify()
    notifyCfg.value = {
      notify_system: r.notify_system !== false,
      notify_system_types: r.notify_system_types || [],
      notify_email: r.notify_email || '',
      notify_types: r.notify_types || [],
    }
    checkedSystemTypes.value = [...(r.notify_system_types || [])]
    checkedTypes.value = [...(r.notify_types || [])]
    setSystemNotifyPref({ enabled: notifyCfg.value.notify_system, types: checkedSystemTypes.value })
  } catch { /* ignore */ }
}
const saveNotify = async () => {
  try {
    const payload = {
      notify_system: notifyCfg.value.notify_system,
      notify_system_types: checkedSystemTypes.value,
      notify_email: notifyCfg.value.notify_email,
      notify_types: checkedTypes.value,
    }
    await settingsApi.saveNotify(payload)
    // 立即在当前页面生效
    setSystemNotifyPref({ enabled: payload.notify_system, types: payload.notify_system_types })
    // 同步到 APK 原生层，让 PushService 按新偏好推送
    const bridge = (window as any).AndroidApp
    if (bridge?.setNotifyPrefs) bridge.setNotifyPrefs(JSON.stringify(payload))
    ElMessage.success('通知设置已保存')
  } catch (e: any) { reportError(e, '保存失败') }
}
const statusClass = (s: string) => s === '已完成' ? 'teal' : s === '已取消' ? 'coral' : ''
const zoneClass = (zone: string) => zone === '待认领' ? 'warm' : zone === '待掌勺' ? 'teal' : zone === '制作中' ? 'coral' : zone === '已取消' ? 'void' : ''
const formatDate = (d: string) => d ? new Date(d).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''
const shortDate = (d?: string) => d ? d.slice(5).replace('-', '/') + ' ' : ''
const openAccount = () => {
  newUsername.value = user.value.username || ''
  oldPassword.value = ''; newPassword.value = ''; confirmPassword.value = ''
  accountDialog.value = true
}
const saveAccount = async () => {
  if (!canSaveAccount.value) return
  // 密码三项必须齐全且两次一致（只填一部分视为要改密码）
  if (passwordFilled.value) {
    if (!oldPassword.value || !newPassword.value || !confirmPassword.value) {
      ElMessage.warning('请填写完整当前密码和新密码'); return
    }
    if (newPassword.value !== confirmPassword.value) {
      ElMessage.warning('两次输入的新密码不一致'); return
    }
  }
  const done: string[] = []
  // 用户名和密码分别提交，互不影响：改用户名失败不代表密码没改成功
  if (nameChanged.value) {
    try {
      const name = newUsername.value.trim()
      const updated = await authApi.updateUsername(name)
      user.value = { ...user.value, ...updated }
      localStorage.setItem('user', JSON.stringify(user.value))
      done.push('用户名')
    } catch (e: any) { reportError(e, '用户名修改失败') }
  }
  if (passwordFilled.value) {
    try {
      await authApi.changePassword(oldPassword.value, newPassword.value)
      done.push('密码')
      oldPassword.value = ''; newPassword.value = ''; confirmPassword.value = ''
    } catch (e: any) { reportError(e, '密码修改失败') }
  }
  if (done.length) {
    accountDialog.value = false
    ElMessage.success(`${done.join('、')}已修改`)
  }
}
const logout = () => {
  clearOfflineCacheForUser()
  localStorage.removeItem('token')
  localStorage.removeItem('user')
  router.replace('/login')
}

let removeCallback: (() => void) | null = null
onMounted(() => {
  startConnectivityCheck()
  loadOrders(); loadNotify(); loadArchive()
  removeCallback = onMessage((data) => {
    if (['order_created', 'item_zone_changed', 'order_status_changed', 'order_cancelled', 'order_deleted'].includes(data.type)) loadOrders()
  })
})
onUnmounted(() => { stopConnectivityCheck(); if (removeCallback) removeCallback() })
</script>

<style scoped>
.subnav-panel { margin-bottom: var(--spacing-16); }
.profile-card { display: flex; align-items: center; gap: var(--spacing-16); }
.avatar { width: 56px; height: 56px; border-radius: 18px; display: grid; place-items: center; font-size: 22px; font-weight: var(--font-weight-semibold); color: var(--color-focus); background: var(--color-glass-mist); border: 1px solid var(--glass-hi); }
.profile-info { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.profile-info strong { font-size: var(--text-body-lg); }
.profile-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
.profile-btn { min-width: 88px; }
.role-chip { max-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.password-form { display: flex; flex-direction: column; gap: 12px; }
.account-form { display: flex; flex-direction: column; gap: 10px; }
.account-field { display: flex; flex-direction: column; gap: 6px; }
.account-field label { font-size: var(--text-label); color: var(--ink-soft); }
.account-sep { margin-top: 4px; padding-top: 12px; border-top: 1px solid var(--color-glass-mist); font-size: var(--text-label); color: var(--ink-soft); }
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
.zone-tag.void { color: #8A9493; background: rgba(232,236,235,0.9); text-decoration: line-through; }
.notify-page { display: grid; gap: var(--spacing-16); }
.notify-form { display: grid; gap: var(--spacing-16); margin-top: var(--spacing-16); }
.notify-row { display: grid; grid-template-columns: 110px 1fr; align-items: start; gap: var(--spacing-12); }
.notify-row label { font-size: var(--text-label); color: var(--ink-soft); padding-top: 8px; }
.notify-types { display: flex; flex-wrap: wrap; gap: var(--spacing-12); }
.notify-actions { margin-top: var(--spacing-16); }
.tip { margin: var(--spacing-16) 0 0; padding: 10px var(--spacing-12); font-size: var(--text-label); color: var(--ink-soft); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.08); border-radius: var(--r-sm); }
/* 订单历史格子图 */
.archive-page { display: grid; gap: var(--spacing-16); }
.archive-filters { display: flex; flex-wrap: wrap; gap: var(--spacing-16); margin-top: var(--spacing-16); }
.filter-row { display: flex; align-items: center; gap: var(--spacing-8); }
.filter-row label { font-size: var(--text-label); color: var(--ink-soft); }
.heatmap-wrap { --gap: 2px; margin-top: var(--spacing-24); width: 100%; max-width: 100%; }
.heatmap-months { position: relative; height: 14px; font-size: 10px; color: var(--ink-faint); margin-left: 18px; margin-bottom: 4px; }
.heatmap-months span { position: absolute; top: 0; white-space: nowrap; transform: translateX(-2px); }
.heatmap-body { display: flex; gap: 4px; }
.heatmap-weekdays { display: flex; flex-direction: column; justify-content: space-around; width: 14px; font-size: 9px; color: var(--ink-faint); }
.heatmap-grid { flex: 1 1 auto; min-width: 0; display: grid; grid-template-rows: repeat(7, minmax(0, 1fr)); gap: var(--gap); }
.heatmap-cell { width: 100%; aspect-ratio: 1; border-radius: 2px; background: rgba(37,65,74,0.08); position: relative; cursor: pointer; }
.heatmap-cell.level-0 { background: rgba(37,65,74,0.07); }
.heatmap-cell.level-1 { background: rgba(92,140,134,0.35); }
.heatmap-cell.level-2 { background: rgba(92,140,134,0.55); }
.heatmap-cell.level-3 { background: rgba(92,140,134,0.78); }
.heatmap-cell.level-4 { background: rgba(63,110,104,0.95); }
.heatmap-cell .cell-count { display: none; }
.heatmap-legend { display: flex; align-items: center; gap: 4px; justify-content: flex-end; margin-top: 8px; font-size: 10px; color: var(--ink-faint); }
.heatmap-legend .heatmap-cell { cursor: default; width: 10px; height: 10px; aspect-ratio: auto; flex: 0 0 10px; }
.archive-list { display: grid; gap: 8px; margin-top: var(--spacing-16); }
.archive-record { display: flex; align-items: center; gap: var(--spacing-8); flex-wrap: wrap; padding: 10px var(--spacing-12); border-radius: var(--r-sm); background: var(--color-glass-mist); font-size: var(--text-body); }
.archive-record strong { font-weight: var(--font-weight-medium); }
.archive-record .order-id { margin-left: auto; font-size: var(--text-label); color: var(--ink-faint); }
@media (max-width: 720px) {
  .heatmap-wrap { --gap: 1px; }
  .archive-filters { gap: 10px; }
  .filter-row label { display: none; }
  /* 手机端更紧凑 */
  .profile-card { gap: 10px; }
  .avatar { width: 44px; height: 44px; border-radius: 14px; font-size: 18px; }
  .profile-actions { gap: 5px; }
  .profile-btn { min-width: 0; padding: 5px 9px; }
  .subnav-panel { padding: 6px; }
  .panel-title { margin-bottom: 10px; }
}
</style>
