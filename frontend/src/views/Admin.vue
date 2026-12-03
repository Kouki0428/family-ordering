<template>
  <div class="glass-page">
    <div class="glass-shell">
      <div class="glass glass-lip glass-topbar">
        <div class="glass-brand">
          <div class="glass-mark">⚙️</div>
          <div>
            <h1 class="glass-title">管理后台</h1>
            <p class="glass-subtitle">管菜单、看订单、分配家人权限</p>
          </div>
        </div>
        <div class="glass-actions">
          <nav class="desktop-nav">
            <button @click="router.push('/order')">🍽️ 报餐</button>
            <button @click="router.push('/kitchen')">🍳 后厨</button>
            <button class="active">⚙️ 管理</button>
            <button @click="router.push('/profile')">👤 我的</button>
          </nav>
          <span class="chip" :class="wsConnected ? 'teal' : 'coral'"><i class="dot"></i>{{ wsConnected ? '实时同步' : '已断开' }}</span>
          <span class="chip">👤 {{ user?.username }}</span>
          <el-button size="small" @click="logout">退出</el-button>
        </div>
      </div>

      <div class="glass glass-lip panel">
        <el-tabs v-model="activeTab">
          <el-tab-pane label="菜单管理" name="menus">
            <div class="tab-head">
              <h2 class="panel-title">菜品列表</h2>
              <el-button type="primary" @click="openMenuDialog()">+ 新增菜品</el-button>
            </div>
            <div class="table-wrap">
              <el-table :data="menus" style="width: 100%">
                <el-table-column prop="id" label="ID" width="70" />
                <el-table-column prop="name" label="菜品名称" min-width="120" />
                <el-table-column prop="category" label="分类" width="100" />
                <el-table-column prop="meal_type" label="餐段" width="110">
                  <template #default="{ row }"><el-tag size="small">{{ getMealTypeIcon(row.meal_type) }} {{ row.meal_type }}</el-tag></template>
                </el-table-column>
                <el-table-column prop="is_available" label="状态" width="90">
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

          <el-tab-pane label="订单管理" name="orders">
            <h2 class="panel-title">全部订单</h2>
            <div class="table-wrap">
              <el-table :data="orders" style="width: 100%">
                <el-table-column prop="id" label="订单号" width="80" />
                <el-table-column prop="status" label="状态" width="110">
                  <template #default="{ row }"><el-tag :type="getStatusTagType(row.status)">{{ row.status }}</el-tag></template>
                </el-table-column>
                <el-table-column prop="meal_type" label="餐段" width="80" />
                <el-table-column prop="meal_time" label="用餐时间" width="100">
                  <template #default="{ row }">{{ row.meal_time || '07:00' }}</template>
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
                <el-table-column label="操作" width="290">
                  <template #default="{ row }">
                    <el-button v-if="row.status === '待确认'" type="primary" size="small" @click="updateOrderStatus(row.id, '预订')">确认</el-button>
                    <el-button v-if="row.status === '预订'" type="warning" size="small" @click="updateOrderStatus(row.id, '待确认')">退回</el-button>
                    <el-button v-if="row.status !== '已完成' && row.status !== '已取消'" type="success" size="small" @click="updateOrderStatus(row.id, '已完成')">完成</el-button>
                    <el-button v-if="row.status !== '已取消'" type="danger" size="small" @click="cancelOrder(row.id)">取消</el-button>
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
        </el-tabs>
      </div>
    </div>

    <MobileTabbar active="admin" />

    <el-dialog v-model="menuDialogVisible" :title="editingMenu ? '编辑菜品' : '新增菜品'">
      <el-form :model="menuForm" label-width="80px">
        <el-form-item label="菜品名称"><el-input v-model="menuForm.name" /></el-form-item>
        <el-form-item label="分类">
          <el-select v-model="menuForm.category">
            <el-option v-for="c in ['热菜','凉菜','汤品','主食','面点','饮品','其他']" :key="c" :label="c" :value="c" />
          </el-select>
        </el-form-item>
        <el-form-item label="餐段">
          <el-select v-model="menuForm.meal_type">
            <el-option v-for="m in meals" :key="m.value" :label="m.icon + ' ' + m.label" :value="m.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="描述"><el-input v-model="menuForm.description" type="textarea" /></el-form-item>
        <el-form-item label="图片"><ImageUpload v-model="menuForm.image_url" /></el-form-item>
        <el-form-item label="是否可售"><el-switch v-model="menuForm.is_available" /></el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="menuDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="saveMenu">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { menuApi, orderApi, authApi, usersApi } from '../api'
import { useWebSocket, showNotification } from '../composables/useWebSocket'
import ImageUpload from '../components/ImageUpload.vue'
import MobileTabbar from '../components/MobileTabbar.vue'

const router = useRouter()
const { wsConnected, onMessage } = useWebSocket()
const activeTab = ref('menus')
const user = ref(JSON.parse(localStorage.getItem('user') || '{}'))
const menus = ref<any[]>([])
const orders = ref<any[]>([])
const users = ref<any[]>([])
const menuDialogVisible = ref(false)
const editingMenu = ref<any>(null)
const meals = [
  { label: '早餐', value: '早餐', icon: '🌅' },
  { label: '午餐', value: '午餐', icon: '☀️' },
  { label: '晚餐', value: '晚餐', icon: '🌙' },
  { label: '夜宵', value: '夜宵', icon: '🌃' },
]
const menuForm = ref({ name: '', category: '热菜', meal_type: '早餐', description: '', image_url: '', is_available: true })

const loadMenus = async () => { try { menus.value = await menuApi.list(undefined, true) } catch { ElMessage.error('加载菜单失败') } }
const loadOrders = async () => { try { orders.value = await orderApi.listAll() } catch { ElMessage.error('加载订单失败') } }
const loadUsers = async () => { try { users.value = await usersApi.list() } catch { ElMessage.error('加载用户失败') } }

const openMenuDialog = (menu?: any) => {
  if (menu) { editingMenu.value = menu; menuForm.value = { ...menu, is_available: !!menu.is_available } }
  else {
    editingMenu.value = null
    menuForm.value = { name: '', category: '热菜', meal_type: '早餐', description: '', image_url: '', is_available: true }
  }
  menuDialogVisible.value = true
}
const saveMenu = async () => {
  try {
    if (editingMenu.value) await menuApi.update(editingMenu.value.id, menuForm.value)
    else await menuApi.create(menuForm.value)
    ElMessage.success('保存成功'); menuDialogVisible.value = false; loadMenus()
  } catch { ElMessage.error('保存失败') }
}
const deleteMenu = async (id: number) => {
  await ElMessageBox.confirm('确定删除？', '提示')
  try { await menuApi.delete(id); ElMessage.success('已删除'); loadMenus() } catch { ElMessage.error('删除失败') }
}
const updateOrderStatus = async (id: number, status: string) => {
  try { await orderApi.updateStatus(id, status); ElMessage.success('状态已更新'); loadOrders() } catch { ElMessage.error('更新失败') }
}
const cancelOrder = async (id: number) => {
  try {
    await ElMessageBox.confirm(`确定取消 #${id} 这笔报餐吗？取消后家人将无法继续接单。`, '取消报餐', {
      type: 'warning', confirmButtonText: '确定取消', cancelButtonText: '再想想',
    })
  } catch { return }
  try { await orderApi.cancel(id); ElMessage.success('已取消'); loadOrders() }
  catch (e: any) { ElMessage.error(e.response?.data?.detail || '取消失败') }
}
const getStatusTagType = (s: string) => s === '待确认' ? 'warning' : s === '预订' ? 'primary' : s === '已取消' ? 'danger' : 'info'
const getMealTypeIcon = (m: string) => ({ '早餐':'🌅','午餐':'☀️','晚餐':'🌙','夜宵':'🌃' } as Record<string,string>)[m] || ''
const formatDate = (d: string) => new Date(d).toLocaleString('zh-CN')
const updateUserRole = async (id: number, role: 'is_admin', value: boolean) => {
  try { await usersApi.update(id, { [role]: value }); ElMessage.success('权限已更新'); loadUsers() }
  catch (e: any) { ElMessage.error(e.response?.data?.detail || '更新失败'); loadUsers() }
}
const deleteUser = async (id: number) => {
  await ElMessageBox.confirm('确定删除该用户？', '提示')
  try { await usersApi.delete(id); ElMessage.success('已删除'); loadUsers() }
  catch (e: any) { ElMessage.error(e.response?.data?.detail || '删除失败') }
}
const logout = () => { localStorage.removeItem('token'); localStorage.removeItem('user'); router.replace('/login') }

let removeCallback: (() => void) | null = null
onMounted(() => {
  loadMenus(); loadOrders(); loadUsers()
  removeCallback = onMessage((data) => {
    if (data.type === 'order_created' || data.type === 'order_status_changed' || data.type === 'order_cancelled') {
      loadOrders()
      if (data.type === 'order_created') showNotification('新订单', `订单 #${data.data?.order?.id} 已提交`, 'warning')
      else if (data.type === 'order_status_changed') showNotification('订单更新', `订单 #${data.data?.order?.id} 状态已更新为 ${data.data?.order?.status}`, 'success')
    }
  })
})
onUnmounted(() => { if (removeCallback) removeCallback() })
</script>

<style scoped>
.desktop-nav { display: flex; gap: 4px; margin-right: 6px; }
.desktop-nav button {
  border: 1px solid rgba(255,255,255,0.8);
  background: rgba(255,255,255,0.66);
  color: var(--ink-soft);
  padding: 8px 12px;
  border-radius: 12px;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.desktop-nav button.active { color: var(--warm-deep); background: rgba(255,226,176,0.72); font-weight: 600; }
@media (max-width: 720px) { .desktop-nav { display: none; } }
.tab-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.tab-head .panel-title { margin-bottom: 8px; }
.admin-tabs :deep(.el-tabs__header) { margin-bottom: 18px; }
.tip { margin: 12px 0 0; padding: 10px 12px; font-size: 12px; color: var(--ink-soft); background: rgba(255,255,255,0.45); border: 1px solid rgba(255,255,255,0.75); border-radius: 12px; }
</style>
