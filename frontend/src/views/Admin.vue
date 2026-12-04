<template>
  <div class="glass-page">
    <div class="glass-shell">
      <div class="glass glass-lip panel">
        <el-tabs v-model="activeTab">
          <el-tab-pane label="菜单管理" name="menus">
            <div class="tab-head">
              <h2 class="panel-title">菜品列表 <span class="hint">{{ filteredMenus.length }} / {{ menus.length }}</span></h2>
              <el-button type="primary" @click="openMenuDialog()">+ 新增菜品</el-button>
            </div>
            <div class="menu-filters">
              <el-input v-model="menuKeyword" placeholder="搜索菜品名称" clearable style="width: 180px" />
              <el-select v-model="menuCategory" clearable placeholder="全部分类" style="width: 130px">
                <el-option v-for="c in categoryOptions" :key="c" :label="c" :value="c" />
              </el-select>
              <el-select v-model="menuMealType" clearable placeholder="全部餐段" style="width: 130px">
                <el-option v-for="m in meals" :key="m.value" :label="m.label" :value="m.value" />
              </el-select>
              <el-select v-model="menuAvailable" clearable placeholder="全部状态" style="width: 130px">
                <el-option label="可售" :value="1" />
                <el-option label="下架" :value="0" />
              </el-select>
              <el-button text @click="resetMenuFilters">重置</el-button>
            </div>
            <div class="table-wrap">
              <el-table :data="filteredMenus" style="width: 100%">
                <el-table-column prop="id" label="ID" width="70" sortable />
                <el-table-column prop="name" label="菜品名称" min-width="120" sortable />
                <el-table-column prop="category" label="分类" width="100" sortable />
                <el-table-column prop="meal_type" label="餐段" width="110" sortable>
                  <template #default="{ row }"><el-tag size="small">{{ getMealTypeIcon(row.meal_type) }} {{ row.meal_type }}</el-tag></template>
                </el-table-column>
                <el-table-column prop="is_available" label="状态" width="90" sortable>
                  <template #default="{ row }"><el-tag :type="row.is_available ? 'success' : 'info'">{{ row.is_available ? '可售' : '下架' }}</el-tag></template>
                </el-table-column>
                <el-table-column label="操作" width="160">
                  <template #default="{ row }">
                    <el-button size="small" @click="openMenuDialog(row)">编辑</el-button>
                    <el-button size="small" type="danger" @click="deleteMenu(row.id)">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </el-tab-pane>

          <el-tab-pane v-if="user?.is_admin" label="订单管理" name="orders">
            <h2 class="panel-title">全部订单</h2>
            <div class="table-wrap">
              <el-table :data="orders" style="width: 100%">
                <el-table-column prop="id" label="订单号" width="80" />
                <el-table-column prop="status" label="状态" width="110">
                  <template #default="{ row }"><el-tag :type="getStatusTagType(row.status)">{{ row.status }}</el-tag></template>
                </el-table-column>
                <el-table-column prop="meal_type" label="餐段" width="80" />
                <el-table-column prop="meal_time" label="用餐时间" width="160">
                  <template #default="{ row }">{{ shortDate(row.meal_date) }} {{ row.meal_time || '07:00' }}</template>
                </el-table-column>
                <el-table-column prop="items" label="菜品" min-width="220">
                  <template #default="{ row }">
                    <span v-for="(item, i) in row.items" :key="i">{{ item.name }}×{{ item.quantity }}{{ i < row.items.length - 1 ? '、' : '' }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="note" label="备注" min-width="130">
                  <template #default="{ row }"><el-tag v-if="row.note" type="warning" size="small">{{ row.note }}</el-tag><span v-else>-</span></template>
                </el-table-column>
                <el-table-column prop="created_at" label="下单时间" width="170">
                  <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
                </el-table-column>
                <el-table-column label="操作" width="340">
                  <template #default="{ row }">
                    <el-button v-if="row.status === '待确认'" type="primary" size="small" @click="updateOrderStatus(row.id, '预订')">确认</el-button>
                    <el-button v-if="row.status === '预订'" type="warning" size="small" @click="updateOrderStatus(row.id, '待确认')">退回</el-button>
                    <el-button v-if="row.status !== '已完成' && row.status !== '已取消'" type="success" size="small" @click="updateOrderStatus(row.id, '已完成')">完成</el-button>
                    <el-button v-if="row.status !== '已完成' && row.status !== '已取消'" type="danger" size="small" @click="cancelOrder(row.id)">取消</el-button>
                    <el-button v-if="user?.is_admin" type="danger" size="small" plain @click="deleteOrder(row)">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
          </el-tab-pane>

          <el-tab-pane label="用户管理" name="users" v-if="user?.is_admin">
            <h2 class="panel-title">家庭成员 <span class="hint">管理员资格由首位管理员分配</span></h2>
            <div class="table-wrap">
              <el-table :data="users" style="width: 100%">
                <el-table-column prop="id" label="ID" width="70" />
                <el-table-column prop="username" label="用户名" min-width="120" />
                <el-table-column label="角色" width="140">
                  <template #default="{ row }"><el-tag v-if="row.is_admin" type="danger">管理员</el-tag><el-tag v-else type="info">普通用户</el-tag></template>
                </el-table-column>
                <el-table-column label="操作" min-width="260">
                  <template #default="{ row }">
                    <el-checkbox v-model="row.is_admin" :disabled="row.id === 1" @change="updateUserRole(row.id, 'is_admin', row.is_admin)" style="margin-right: 15px">设为管理员</el-checkbox>
                    <el-button type="danger" size="small" @click="deleteUser(row.id)" :disabled="row.id === user.id">删除</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </div>
            <p class="tip">首位用户（ID 1）始终是管理员，其资格不可取消；其他人的管理员权限在这里勾选即可。</p>
          </el-tab-pane>

          <el-tab-pane label="邮件设置" name="mail" v-if="user?.is_admin">
            <h2 class="panel-title">发件邮箱 <span class="hint">用于把报餐通知发到家人邮箱，走公网，外网也能收到</span></h2>
            <div class="mail-form">
              <div class="mail-row">
                <label>启用邮件通知</label>
                <el-switch v-model="mailCfg.enabled" />
              </div>
              <div class="mail-row">
                <label>SMTP 服务器</label>
                <el-input v-model="mailCfg.host" placeholder="smtp.qq.com / smtp.163.com / smtp-mail.outlook.com" />
              </div>
              <div class="mail-row">
                <label>端口</label>
                <el-input-number v-model="mailCfg.port" :min="1" :max="65535" />
              </div>
              <div class="mail-row">
                <label>发件邮箱</label>
                <el-input v-model="mailCfg.user" placeholder="你的邮箱地址" />
              </div>
              <div class="mail-row">
                <label>授权码</label>
                <el-input v-model="mailCfg.password" type="password" show-password :placeholder="mailCfg.password_set ? '已保存授权码，留空则不修改' : 'SMTP 授权码，不是登录密码'" />
              </div>
              <div class="mail-row">
                <label>加密方式</label>
                <el-select v-model="mailCfg.tls" style="width: 100%">
                  <el-option label="SSL（端口 465，QQ/163 推荐）" :value="false" />
                  <el-option label="STARTTLS（端口 587，Outlook 用）" :value="true" />
                </el-select>
              </div>
            </div>
            <div class="mail-actions">
              <el-button type="primary" @click="saveMail">保存设置</el-button>
              <el-button @click="sendTestMail">发送测试邮件</el-button>
            </div>
            <p class="tip">QQ 邮箱：设置 → 账户 → 开启 SMTP → 生成 16 位授权码；Outlook：需两步验证 → 生成应用密码，端口 587 + STARTTLS。收件邮箱在「我的 → 通知」里设置。</p>
          </el-tab-pane>
        </el-tabs>
      </div>
    </div>

    <MenuEditDialog v-model="menuDialogVisible" :edit-menu="editingMenu" @saved="loadMenus" />
    <GlassConfirm ref="confirmRef" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { menuApi, orderApi, authApi, usersApi, settingsApi, offlineSnapshot, offlineSave, offlineAllMenus, offlineMergeMenus, reportError } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'
import { nasReachable, startConnectivityCheck, stopConnectivityCheck, markNasOffline } from '../composables/useConnectivity'
import MenuEditDialog from '../components/MenuEditDialog.vue'
import GlassConfirm from '../components/GlassConfirm.vue'

const router = useRouter()
const { onMessage } = useWebSocket()
const confirmRef = ref<InstanceType<typeof GlassConfirm> | null>(null)
const activeTab = ref('menus')
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const menus = ref<any[]>([])
const orders = ref<any[]>([])
const users = ref<any[]>([])
const mailCfg = ref({ enabled: false, host: '', port: 465, user: '', password: '', tls: false, password_set: false })
const loadMail = async () => {
  try { mailCfg.value = { ...mailCfg.value, ...await settingsApi.getMail() } } catch { /* ignore */ }
}
const saveMail = async () => {
  try {
    await settingsApi.saveMail(mailCfg.value)
    ElMessage.success('发件邮箱设置已保存')
    loadMail()
  } catch (e: any) { reportError(e, '保存失败') }
}
const sendTestMail = async () => {
  try {
    await settingsApi.saveMail(mailCfg.value)
    const r = await settingsApi.testMail()
    ElMessage[r.ok ? 'success' : 'warning'](r.message)
  } catch (e: any) { reportError(e, '测试失败') }
}
const menuDialogVisible = ref(false)
const editingMenu = ref<any>(null)
const meals = [
  { label: '早餐', value: '早餐', icon: '🌅' },
  { label: '午餐', value: '午餐', icon: '☀️' },
  { label: '晚餐', value: '晚餐', icon: '🌙' },
  { label: '夜宵', value: '夜宵', icon: '🌃' },
  { label: '其它', value: '其它', icon: '🍽️' },
]
// 菜品筛选
const menuKeyword = ref('')
const menuCategory = ref('')
const menuMealType = ref('')
const menuAvailable = ref<number | ''>('')
const categoryOptions = computed(() => Array.from(new Set(menus.value.map((m: any) => m.category).filter(Boolean))).sort())
const filteredMenus = computed(() => menus.value.filter((m: any) => {
  if (menuKeyword.value && !(m.name || '').toLowerCase().includes(menuKeyword.value.toLowerCase())) return false
  if (menuCategory.value && m.category !== menuCategory.value) return false
  if (menuMealType.value && m.meal_type !== menuMealType.value) return false
  if (menuAvailable.value !== '' && m.is_available !== menuAvailable.value) return false
  return true
}))
const resetMenuFilters = () => { menuKeyword.value = ''; menuCategory.value = ''; menuMealType.value = ''; menuAvailable.value = '' }

const normalizeMenuCategory = (list: any[]) =>
  (list || []).map((m: any) => m && m.category === '其他' ? { ...m, category: '其它' } : m)
const loadMenus = async () => {
  // 管理页看全量：用不带餐段筛选的累积缓存，避免只显示某餐段的几道菜
  const cached = normalizeMenuCategory(offlineAllMenus())
  if (cached.length) menus.value = cached
  else {
    const snap = normalizeMenuCategory(offlineSnapshot('/api/menus/'))
    if (snap.length) menus.value = snap
  }
  if (menuCategory.value === '其他') menuCategory.value = '其它'
  try {
    const list = normalizeMenuCategory(await menuApi.list(undefined, true))
    menus.value = list
    offlineSave('/api/menus/', list)
    // 管理页拿到的是完整列表，直接替换累积缓存（同步删除结果）
    offlineMergeMenus(list, true)
  } catch { markNasOffline(); /* 断网时保留缓存 */ }
}
const loadOrders = async () => {
  const cached = offlineSnapshot('/api/orders/all')
  if (Array.isArray(cached)) orders.value = cached
  try {
    const list = await orderApi.listAll()
    orders.value = list
    offlineSave('/api/orders/all', list)
  } catch { markNasOffline(); /* 断网时保留缓存 */ }
}
const loadUsers = async () => {
  const cached = offlineSnapshot('/api/users/')
  if (Array.isArray(cached)) users.value = cached
  try {
    const list = await usersApi.list()
    users.value = list
    offlineSave('/api/users/', list)
  } catch { markNasOffline(); /* 断网时保留缓存 */ }
}
watch(nasReachable, (ok) => {
  if (ok) return
  const m = offlineAllMenus(); if (Array.isArray(m) && m.length) menus.value = m
  else { const s = offlineSnapshot('/api/menus/'); if (Array.isArray(s)) menus.value = s }
  const o = offlineSnapshot('/api/orders/all'); if (Array.isArray(o)) orders.value = o
  const u = offlineSnapshot('/api/users/'); if (Array.isArray(u)) users.value = u
})

const openMenuDialog = (menu?: any) => {
  editingMenu.value = menu || null
  menuDialogVisible.value = true
}
const deleteMenu = async (id: number) => {
  const ok = await confirmRef.value?.open({
    title: '删除菜品',
    message: '确定删除这道菜？删除后无法恢复。',
    confirmText: '确定删除',
    cancelText: '取消',
  })
  if (!ok) return
  try { await menuApi.delete(id); ElMessage.success('已删除'); loadMenus() } catch (e: any) { reportError(e, '删除失败') }
}
const updateOrderStatus = async (id: number, status: string) => {
  try { await orderApi.updateStatus(id, status); ElMessage.success('状态已更新'); loadOrders() } catch (e: any) { reportError(e, '更新失败') }
}
const cancelOrder = async (id: number) => {
  const ok = await confirmRef.value?.open({
    title: '取消报餐',
    message: `确定取消 #${id} 这笔报餐吗？取消后家人将无法继续接单。`,
    confirmText: '确定取消',
    cancelText: '再想想',
  })
  if (!ok) return
  try { await orderApi.cancel(id); ElMessage.success('已取消'); loadOrders() }
  catch (e: any) { reportError(e, '取消失败') }
}
const deleteOrder = async (row: any) => {
  const ok = await confirmRef.value?.open({
    title: '删除订单',
    message: `确定永久删除订单 #${row.id} 吗？此操作不可恢复。`,
    confirmText: '确定删除',
    cancelText: '再想想',
  })
  if (!ok) return
  try {
    await orderApi.remove(row.id)
    ElMessage.success('订单已删除')
    loadOrders()
  } catch (e: any) {
    reportError(e, '删除失败')
  }
}
const getStatusTagType = (s: string) => s === '待确认' ? 'warning' : s === '预订' ? 'primary' : s === '已取消' ? 'danger' : 'info'
const getMealTypeIcon = (m: string) => ({ '早餐':'🌅','午餐':'☀️','晚餐':'🌙','夜宵':'🌃' } as Record<string,string>)[m] || ''
const formatDate = (d: string) => new Date(d).toLocaleString('zh-CN')
const shortDate = (d?: string) => d ? d.slice(5).replace('-', '/') : ''
const updateUserRole = async (id: number, role: 'is_admin', value: boolean) => {
  try { await usersApi.update(id, { [role]: value }); ElMessage.success('权限已更新'); loadUsers() }
  catch (e: any) { reportError(e, '更新失败'); loadUsers() }
}
const deleteUser = async (id: number) => {
  const ok = await confirmRef.value?.open({
    title: '删除用户',
    message: '确定删除该用户？',
    confirmText: '确定删除',
    cancelText: '取消',
  })
  if (!ok) return
  try { await usersApi.delete(id); ElMessage.success('已删除'); loadUsers() }
  catch (e: any) { reportError(e, '删除失败') }
}

let removeCallback: (() => void) | null = null
onMounted(() => {
  startConnectivityCheck()
  loadMenus(); loadOrders(); loadUsers(); loadMail()
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'item_zone_changed' || data.type === 'order_status_changed' || data.type === 'order_cancelled' || data.type === 'order_deleted') {
      loadOrders()
      if (data.type === 'order_created' && data.data?.order?.user_id !== user.value.id) {
        const forMe = (data.data?.assignees || []).some((a: any) => a.id === user.value.id)
        if (forMe) showNotification('有人给你点餐', `${data.data?.order?.username || '家人'} 点了你爱吃的，订单 #${data.data?.order?.id}`, 'warning', 'assigned_to_you')
        else showNotification('新订单', `订单 #${data.data?.order?.id} 已提交`, 'warning', 'order_created')
      }
      else if (data.type === 'item_zone_changed') {
        const claim = data.data?.claim
        const order = data.data?.order || {}
        if (claim && order.user_id === user.value.id && claim.by !== user.value.id) {
          showNotification('有人接下你的报餐啦', `${claim.by_name || '家人'} 接下了「${claim.item_name || '菜品'}」，订单 #${claim.order_id || order.id}`, 'success', 'order_claimed')
        }
      }
      else if (data.type === 'order_status_changed') showNotification('菜品已齐', `订单 #${data.data?.order?.id} 状态已更新为 ${data.data?.order?.status}`, 'success', 'order_done')
    }
  })
})
onUnmounted(() => { stopConnectivityCheck(); if (removeCallback) removeCallback() })
</script>

<style scoped>
.tab-head { display: flex; align-items: center; justify-content: space-between; gap: var(--spacing-12); }
.tab-head .panel-title { margin-bottom: 8px; }
.admin-tabs :deep(.el-tabs__header) { margin-bottom: var(--spacing-16); }
.tip { margin: var(--spacing-12) 0 0; padding: 10px var(--spacing-12); font-size: var(--text-label); color: var(--ink-soft); background: var(--color-glass-mist); border: 1px solid rgba(37,65,74,0.08); border-radius: var(--r-sm); }
.mail-form { display: grid; gap: var(--spacing-12); max-width: 560px; margin-top: var(--spacing-16); }
.mail-row { display: grid; grid-template-columns: 110px 1fr; align-items: center; gap: var(--spacing-12); }
.mail-row label { font-size: var(--text-label); color: var(--ink-soft); }
.mail-actions { display: flex; gap: var(--spacing-12); margin-top: var(--spacing-16); }
.menu-filters { display: flex; flex-wrap: wrap; gap: var(--spacing-8); margin: var(--spacing-12) 0; }
.hint { font-size: var(--text-label); font-weight: var(--font-weight-regular); color: var(--ink-faint); }
@media (max-width: 720px) {
  .menu-filters > * { flex: 1 1 130px; min-width: 0; }
}
</style>
