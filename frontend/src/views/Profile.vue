<template>
  <div class="glass-page">
    <div class="glass-shell">
      <!-- 二级菜单 -->
      <div class="panel glass glass-lip subnav-panel">
        <LiquidCapsule
          tone="light"
          fit
          :options="tabOptions"
          :model-value="activeTab"
          @update:model-value="activeTab = $event as string"
        />
      </div>

      <!-- 账户信息 -->
      <div v-if="activeTab === 'account'" class="panel glass glass-lip">
        <h2 class="panel-title">账户信息</h2>
        <div class="profile-card">
          <div class="avatar">{{ (user.username || '?').slice(0, 1).toUpperCase() }}</div>
          <div class="profile-info">
            <strong>{{ user.username }}</strong>
            <span class="chip" :class="isAdmin ? 'warm' : ''">{{ isAdmin ? '管理员' : '家庭成员' }}</span>
          </div>
          <div class="profile-actions">
            <el-button v-if="isNativeApp" size="small" @click="openNativeSettings">服务器设置</el-button>
            <el-button size="small" @click="openUsername">改用户名</el-button>
            <el-button size="small" @click="openPassword">改密码</el-button>
            <el-button type="danger" text size="small" @click="logout">退出登录</el-button>
          </div>
        </div>
      </div>

      <!-- 历史报餐 -->
      <div v-else-if="activeTab === 'history'" class="panel glass glass-lip">
        <div class="panel-head">
          <h2 class="panel-title">历史报餐 <span class="hint">{{ orders.length }} 单</span></h2>
          <LiquidCapsule
            tone="light"
            fit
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

    <el-dialog v-model="usernameDialog" title="修改用户名" width="min(380px, 92vw)" align-center>
      <el-input v-model="newUsername" maxlength="30" placeholder="输入新用户名" @keyup.enter="saveUsername" />
      <template #footer>
        <el-button @click="usernameDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!newUsername.trim()" @click="saveUsername">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="passwordDialog" title="修改密码" width="min(380px, 92vw)" align-center>
      <div class="password-form">
        <el-input v-model="oldPassword" type="password" show-password placeholder="当前密码" />
        <el-input v-model="newPassword" type="password" show-password placeholder="新密码（至少 4 位）" />
        <el-input v-model="confirmPassword" type="password" show-password placeholder="再次输入新密码" @keyup.enter="savePassword" />
      </div>
      <template #footer>
        <el-button @click="passwordDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!oldPassword || !newPassword" @click="savePassword">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi, orderApi, settingsApi } from '../api'
import { useWebSocket } from '../composables/useWebSocket'
import { setSystemNotifyPref } from '../composables/useNotifications'
import LiquidCapsule from '../components/LiquidCapsule.vue'
import { isNativeApp, openNativeSettings } from '../utils/native'

const router = useRouter()
const { onMessage } = useWebSocket()
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const isAdmin = computed(() => !!user.value.is_admin)
const orders = ref<any[]>([])

const tabOptions = [
  { value: 'account', label: '账户信息' },
  { value: 'history', label: '历史报餐' },
  { value: 'notify', label: '通知' },
]
const activeTab = ref('account')

const activeFilter = ref('全部')
const usernameDialog = ref(false)
const newUsername = ref('')
const passwordDialog = ref(false)
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const filters = ['全部', '进行中', '已完成', '已取消']
const filterOptions = filters.map(f => ({ value: f, label: f }))

const notifyTypeOptions = [
  { value: 'order_created', label: '新报餐' },
  { value: 'assigned_to_you', label: '有人给你点餐' },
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
  try { orders.value = await orderApi.listMine() } catch { ElMessage.error('加载历史记录失败') }
}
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
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '保存失败') }
}
const statusClass = (s: string) => s === '已完成' ? 'teal' : s === '已取消' ? 'coral' : ''
const zoneClass = (zone: string) => zone === '待认领' ? 'warm' : zone === '待掌勺' ? 'teal' : zone === '制作中' ? 'coral' : zone === '已取消' ? 'void' : ''
const formatDate = (d: string) => d ? new Date(d).toLocaleString('zh-CN', { month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' }) : ''
const shortDate = (d?: string) => d ? d.slice(5).replace('-', '/') + ' ' : ''
const openUsername = () => { newUsername.value = user.value.username || ''; usernameDialog.value = true }
const saveUsername = async () => {
  const name = newUsername.value.trim()
  if (!name) return
  try {
    const updated = await authApi.updateUsername(name)
    user.value = { ...user.value, ...updated }
    localStorage.setItem('user', JSON.stringify(user.value))
    usernameDialog.value = false
    ElMessage.success('用户名已更新')
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '修改失败') }
}
const openPassword = () => { oldPassword.value = ''; newPassword.value = ''; confirmPassword.value = ''; passwordDialog.value = true }
const savePassword = async () => {
  if (!oldPassword.value || !newPassword.value) return
  if (newPassword.value !== confirmPassword.value) { ElMessage.warning('两次输入的新密码不一致'); return }
  try {
    await authApi.changePassword(oldPassword.value, newPassword.value)
    passwordDialog.value = false
    oldPassword.value = ''; newPassword.value = ''; confirmPassword.value = ''
    ElMessage.success('密码已修改')
  } catch (e: any) { ElMessage.error(e.response?.data?.detail || '修改失败') }
}
const logout = () => { localStorage.removeItem('token'); localStorage.removeItem('user'); router.replace('/login') }

let removeCallback: (() => void) | null = null
onMounted(() => {
  loadOrders(); loadNotify()
  removeCallback = onMessage((data) => {
    if (['order_created', 'item_zone_changed', 'order_status_changed', 'order_cancelled', 'order_deleted'].includes(data.type)) loadOrders()
  })
})
onUnmounted(() => { if (removeCallback) removeCallback() })
</script>

<style scoped>
.subnav-panel { margin-bottom: var(--spacing-16); }
.profile-card { display: flex; align-items: center; gap: var(--spacing-16); }
.avatar { width: 56px; height: 56px; border-radius: 18px; display: grid; place-items: center; font-size: 22px; font-weight: var(--font-weight-semibold); color: var(--color-focus); background: var(--color-glass-mist); border: 1px solid var(--glass-hi); }
.profile-info { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.profile-info strong { font-size: var(--text-body-lg); }
.profile-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
.password-form { display: flex; flex-direction: column; gap: 12px; }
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
</style>
