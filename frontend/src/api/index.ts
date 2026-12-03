import axios from 'axios'
import { ElMessage } from 'element-plus'
import { markNasOffline, nasReachable } from '../composables/useConnectivity'

const OFFLINE_MESSAGE = '当前未连接到服务器'
let lastOfflineToast = 0
/** 短时间内的重复离线提示只弹一条 */
export function showOfflineToast() {
  const now = Date.now()
  if (now - lastOfflineToast < 3000) return
  lastOfflineToast = now
  ElMessage.warning(OFFLINE_MESSAGE)
}
/** 统一的写操作错误提示：离线只弹一条去重提示，其余走后端 detail */
export function reportError(e: any, fallback = '操作失败') {
  if (e?.offline) return showOfflineToast()
  ElMessage.error(e?.response?.data?.detail || fallback)
}

// Android APK 内由原生层注入；浏览器继续走同源 /api 代理
const nativeBase = (window as any).__APP_API_BASE__ as string | undefined
const api = axios.create({
  baseURL: nativeBase || import.meta.env.VITE_API_BASE_URL || '',
  timeout: 10000,
})

// 拦截器：NAS 不可达时拦截所有写操作，明确提示且不发请求
api.interceptors.request.use(config => {
  const method = String(config?.method || '').toLowerCase()
  if (method !== 'get' && !nasReachable.value) {
    const err: any = new Error(OFFLINE_MESSAGE)
    err.offline = true
    err.response = { status: 503, data: { detail: OFFLINE_MESSAGE } }
    return Promise.reject(err)
  }
  try {
    const token = localStorage.getItem('token')
    if (token) config.headers.Authorization = `Bearer ${token}`
  } catch { /* file:// 存储异常时继续发匿名请求 */ }
  return config
})

// ---- 离线缓存：GET 成功时缓存，断网时回退缓存，实现离线浏览 ----
// APK 内 file:// 页面的 localStorage 不稳定，优先走原生 SharedPreferences 桥；浏览器仍用 localStorage
const offlineBridge = () => {
  const bridge = (window as any).AndroidApp
  return bridge && typeof bridge.loadOffline === 'function' && typeof bridge.saveOffline === 'function'
    ? bridge : null
}

// 缓存按用户隔离：换账号时不会看到上一个账号的订单/历史缓存。
const currentUserId = (): string => {
  try {
    const raw = localStorage.getItem('user')
    if (!raw) return 'anon'
    const u = JSON.parse(raw)
    return u && u.id != null ? String(u.id) : 'anon'
  } catch { return 'anon' }
}
const userScope = () => `offline:u${currentUserId()}:`

// 原生 SharedPreferences 写入批量化：短时间内多次 GET 缓存合并成一次 apply，
// 避免每次回调都同步 commit 卡住 WebView 主线程。
const pendingOffline = new Map<string, string>()
const pendingRemovals = new Set<string>()
let offlineFlushTimer: ReturnType<typeof setTimeout> | null = null

function scheduleOfflineFlush() {
  if (offlineFlushTimer) return
  offlineFlushTimer = setTimeout(() => {
    offlineFlushTimer = null
    flushOfflineWrites()
  }, 100)
}

/** 立即把待写缓存刷到原生层；页面隐藏/卸载时调用 */
export function flushOfflineWrites() {
  if (!pendingOffline.size && !pendingRemovals.size) return
  const bridge = offlineBridge()
  if (!bridge) {
    pendingOffline.clear()
    pendingRemovals.clear()
    return
  }
  const items = [
    ...Array.from(pendingRemovals, key => ({ key, remove: true })),
    ...Array.from(pendingOffline, ([key, value]) => ({ key, value })),
  ]
  try {
    if (typeof bridge.saveOfflineBatch === 'function') {
      bridge.saveOfflineBatch(JSON.stringify(items))
    } else {
      for (const it of items) {
        if ((it as any).remove && typeof bridge.removeOffline === 'function') bridge.removeOffline(it.key)
        else if (!(it as any).remove) bridge.saveOffline(it.key, (it as any).value)
      }
    }
    pendingOffline.clear()
    pendingRemovals.clear()
  } catch { /* 写失败则保留待写，下次机会再试 */ }
}

if (typeof document !== 'undefined') {
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') flushOfflineWrites()
  })
  window.addEventListener('pagehide', flushOfflineWrites)
}

const storeGet = (key: string): string | null => {
  try {
    // 待写值立即对同一次会话可见，不能等 100ms 后原生写入完成才读到
    if (pendingOffline.has(key)) return pendingOffline.get(key) ?? null
    const bridge = offlineBridge()
    if (bridge) return bridge.loadOffline(key)
    return localStorage.getItem(key)
  } catch { return null }
}
const storeSet = (key: string, value: string) => {
  try {
    const bridge = offlineBridge()
    if (bridge) {
      pendingOffline.set(key, value)
      pendingRemovals.delete(key)
      scheduleOfflineFlush()
    } else localStorage.setItem(key, value)
  } catch { /* 原生桥或容量异常都不允许中断页面初始化 */ }
}

/** 退出登录 / 401 时清掉当前用户的全部离线缓存 */
export function clearOfflineCacheForUser() {
  const scope = userScope()
  try {
    const bridge = offlineBridge()
    if (bridge && typeof bridge.removeOfflineKeys === 'function') {
      bridge.removeOfflineKeys(scope)
    } else {
      for (const key of Object.keys(localStorage)) {
        if (key.startsWith(scope)) localStorage.removeItem(key)
      }
    }
  } catch { /* 清理失败不应阻断退出登录 */ }
  for (const key of Array.from(pendingOffline.keys())) if (key.startsWith(scope)) pendingOffline.delete(key)
  for (const key of Array.from(pendingRemovals)) if (key.startsWith(scope)) pendingRemovals.delete(key)
  cacheIndex = []
  cacheIndexLoaded = false
  cacheIndexScope = ''
}

// 精确参数键有上限，避免按人/年/月/日筛选时 SharedPreferences 无限膨胀。
const MAX_EXACT_CACHE_KEYS = 60
let cacheIndex: string[] = []
let cacheIndexLoaded = false
let cacheIndexScope = ''

function loadCacheIndex() {
  const scope = userScope()
  if (cacheIndexLoaded && cacheIndexScope === scope) return
  cacheIndexLoaded = true
  cacheIndexScope = scope
  try {
    const raw = storeGet(scope + 'get-index')
    const parsed = raw ? JSON.parse(raw) : []
    cacheIndex = Array.isArray(parsed) ? parsed.filter((k): k is string => typeof k === 'string') : []
  } catch { cacheIndex = [] }
}

function touchCacheKey(key: string) {
  loadCacheIndex()
  const idx = cacheIndex.indexOf(key)
  if (idx >= 0) cacheIndex.splice(idx, 1)
  cacheIndex.push(key)
  while (cacheIndex.length > MAX_EXACT_CACHE_KEYS) {
    const old = cacheIndex.shift()
    if (old) pendingRemovals.add(old)
  }
  storeSet(userScope() + 'get-index', JSON.stringify(cacheIndex))
}

// 精确键：同一接口不同参数各存一份；路径键：参数不匹配时的兜底快照
const cachePathKey = (config: any) => userScope() + 'get:' + (config.url || '')
const cacheKey = (config: any) => cachePathKey(config) + ':' + JSON.stringify(config.params || {})
const readCache = (config: any) => {
  try {
    const exact = storeGet(cacheKey(config))
    if (exact) return JSON.parse(exact)
    // 参数变了（比如切换餐段）也要能离线看到最近一次成功加载的数据
    const snapshot = storeGet(cachePathKey(config))
    return snapshot ? JSON.parse(snapshot) : null
  } catch { return null }
}

// 拦截器：处理 401 错误 + 离线缓存
api.interceptors.response.use(
  response => {
    // GET 成功：缓存响应数据（排除登录等敏感接口）
    const cfg = response.config
    const method = String(cfg?.method || '').toLowerCase()
    if (method === 'get' && cfg.url && !cfg.url.includes('/auth/')) {
      try {
        const data = JSON.stringify(response.data)
        const exactKey = cacheKey(cfg)
        storeSet(exactKey, data)
        touchCacheKey(exactKey)
        storeSet(cachePathKey(cfg), data)
        // 任何 GET 成功都刷新缓存时间，离线卡片据此显示数据新鲜度
        // 同步接口本身不算业务数据，避免"什么都没更新却显示刚更新"
        if (!cfg.url.includes('/sync/')) storeSet(syncAtKey(), new Date().toISOString())
      } catch { /* 容量满则忽略 */ }
    }
    return response
  },
  error => {
    // 拦截器内部任何异常都必须吞掉，原错误照常 reject，否则会中断页面初始化
    try {
      const cfg = error.config
      const method = String(cfg?.method || '').toLowerCase()
      // 网络错误（无响应）：立即标记为 NAS 不可达，让界面切到缓存模式
      // 同时打上 offline 标记，后续写操作统一走「当前未连接到服务器」去重提示
      if (!error.response) {
        error.offline = true
        markNasOffline()
      }
      // 网络错误（无响应）且是 GET：返回本地缓存，允许离线浏览
      if (!error.response && method === 'get') {
        const cached = readCache(cfg)
        if (cached !== null) return Promise.resolve({ data: cached, status: 200, config: cfg, headers: {}, statusText: 'offline' })
      }
      if (error.response?.status === 401) {
        try {
          clearOfflineCacheForUser()
          localStorage.removeItem('token')
          localStorage.removeItem('user')
        } catch { /* 存储异常忽略 */ }
        // APK 内是 file:// + hash 路由：用 pathname 判断会误跳到
        // file:///login 变成空白页，这里按环境分别处理。
        const native = !!(window as any).__APP_NATIVE__
        const inLogin = native
          ? window.location.hash.replace(/^#/, '') === '/login'
          : window.location.pathname === '/login'
        if (!inLogin) {
          if (native) window.location.hash = '#/login'   // 只改 hash，保留 file:// 的 path
          else window.location.href = '/login'
        }
      }
    } catch { /* 缓存/存储异常不影响原错误处理 */ }
    return Promise.reject(error)
  }
)

// 认证相关
export const authApi = {
  register: (data: any) => api.post('/api/auth/register', data).then(r => r.data),
  login: (username: string, password: string, remember = false) => {
    const form = new URLSearchParams()
    form.append('username', username)
    form.append('password', password)
    return api.post('/api/auth/login', form, {
      params: { remember },
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' }
    }).then(r => r.data)
  },
  me: () => api.get('/api/auth/me').then(r => r.data),
  refresh: () => api.post('/api/auth/refresh').then(r => r.data),
  updateUsername: (username: string) => api.put('/api/auth/me', { username }).then(r => r.data),
  changePassword: (oldPassword: string, newPassword: string) =>
    api.post('/api/auth/password', { old_password: oldPassword, new_password: newPassword }).then(r => r.data),
}

// 菜单相关
export const menuApi = {
  list: (mealType?: string, includeUnavailable = false) =>
    api.get('/api/menus/', {
      params: {
        ...(mealType ? { meal_type: mealType } : {}),
        ...(includeUnavailable ? { include_unavailable: true } : {}),
      },
    }).then(r => r.data),
  get: (id: number) => api.get(`/api/menus/${id}`).then(r => r.data),
  create: (data: any) => api.post('/api/menus/', data).then(r => r.data),
  update: (id: number, data: any) => api.put(`/api/menus/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/api/menus/${id}`).then(r => r.data),
}

// 图片上传（本地存储，无需图床）
export const uploadApi = {
  image: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return api.post('/api/uploads/', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 60000,
    }).then(r => r.data as { url: string; filename: string; size: number })
  },
}

// 订单相关
export const orderApi = {
  listAll: () => api.get('/api/orders/all').then(r => r.data),
  listActive: () => api.get('/api/orders/active').then(r => r.data),
  listMine: () => api.get('/api/orders/mine').then(r => r.data),
  history: (params: any) => api.get('/api/orders/history', { params }).then(r => r.data),
  listToClaim: () => api.get('/api/orders/to-claim').then(r => r.data),
  get: (id: number) => api.get(`/api/orders/${id}`).then(r => r.data),
  create: (data: any) => api.post('/api/orders/', data).then(r => r.data),
  updateItemZone: (orderId: number, itemIndex: number, zone: string) =>
    api.put(`/api/orders/${orderId}/items/${itemIndex}`, { zone }).then(r => r.data),
  rateItem: (orderId: number, itemIndex: number, rating: { stars: number; comment: string }) =>
    api.post(`/api/orders/${orderId}/items/${itemIndex}/rate`, rating).then(r => r.data),
  updateStatus: (id: number, status: string) =>
    api.put(`/api/orders/${id}/status`, { status }).then(r => r.data),
  cancel: (id: number) => api.post(`/api/orders/${id}/cancel`).then(r => r.data),
  remove: (id: number) => api.delete(`/api/orders/${id}`).then(r => r.data),
}

// 用户管理相关
export const usersApi = {
  listSimple: () => api.get('/api/users/simple').then(r => r.data),
  list: () => api.get('/api/users/').then(r => r.data),
  update: (id: number, data: any) => api.put(`/api/users/${id}`, data).then(r => r.data),
  delete: (id: number) => api.delete(`/api/users/${id}`).then(r => r.data),
}

// 同步版本号
export const syncApi = {
  state: () => api.get('/api/sync/state').then(r => r.data as Record<string, number>),
}

// 设置相关
export const settingsApi = {
  getMail: () => api.get('/api/settings/mail').then(r => r.data),
  saveMail: (data: any) => api.put('/api/settings/mail', data).then(r => r.data),
  testMail: () => api.post('/api/settings/mail/test').then(r => r.data),
  getNotify: () => api.get('/api/settings/notify').then(r => r.data),
  saveNotify: (data: any) => api.put('/api/settings/notify', data).then(r => r.data),
}

/** 同步读取某个 GET 接口的最近缓存（App 启动时先填充界面，再等网络刷新） */
export const offlineSnapshot = (url: string) => readCache({ url, params: {} })
/** 显式写入某个 GET 接口的最近缓存，避免拦截器异常时丢失 */
export const offlineSave = (url: string, data: any) => {
  try { storeSet(cachePathKey({ url }), JSON.stringify(data)) } catch { /* 忽略 */ }
}

// ---- 菜单专用：跨餐段累积缓存 ----
// 接口快照键只有一份，报餐页按餐段加载时会互相覆盖，断网后只剩最后加载餐段的几道菜。
// 这里单独维护一个按 id 去重的全量菜单缓存，读取时再按餐段筛选。
const menuAllKey = () => userScope() + 'menus:all'

/** 把某次加载的菜单并入全量缓存；replace=true 用于管理页拿到的完整列表 */
export function offlineMergeMenus(items: any[], replace = false) {
  try {
    const existing = offlineSnapshot(menuAllKey())
    if (replace || !Array.isArray(existing)) {
      offlineSave(menuAllKey(), items || [])
      return items || []
    }
    const map = new Map<any, any>()
    for (const m of existing) if (m?.id != null) map.set(m.id, m)
    for (const m of items || []) if (m?.id != null) map.set(m.id, m)
    const merged = Array.from(map.values())
    offlineSave(menuAllKey(), merged)
    return merged
  } catch {
    return items || []
  }
}

/** 读取全量菜单缓存（含下架菜），供管理页使用 */
export function offlineAllMenus() {
  try {
    const all = offlineSnapshot(menuAllKey())
    return Array.isArray(all) ? all : null
  } catch {
    return null
  }
}

// ---- 同步版本号：本地存服务端各资源版本，比对后才拉数据 ----
const versionKey = (key: string) => userScope() + 'ver:' + key
export const offlineGetVersion = (key: string): number => {
  const raw = storeGet(versionKey(key))
  const n = raw == null ? 0 : Number(raw)
  return Number.isFinite(n) ? n : 0
}
export const offlineSetVersion = (key: string, v: number) => {
  storeSet(versionKey(key), String(v))
}
/** 缓存最近一次成功同步的时间（离线卡片展示用） */
const syncAtKey = () => userScope() + 'sync:at'
export const offlineGetSyncAt = (): string | null => storeGet(syncAtKey())
export const offlineSetSyncAt = (iso: string) => storeSet(syncAtKey(), iso)

/** 全量历史（不按年份筛选）单独存一份，供离线切换年份使用 */
const historyAllKey = () => userScope() + 'history:all'
export const offlineSaveHistoryAll = (data: any) => {
  try { offlineSave(historyAllKey(), data) } catch { /* 忽略 */ }
}
export const offlineHistoryAll = (): any | null => offlineSnapshot(historyAllKey())

/** 从全量缓存取某个餐段的可售菜品；无缓存时返回 null 让调用方回退接口快照 */
export function offlineMenusForMeal(mealType?: string) {
  try {
    const all = offlineSnapshot(menuAllKey())
    if (!Array.isArray(all)) return null
    return all.filter((m: any) => (!mealType || m.meal_type === mealType) && m.is_available !== false)
  } catch {
    return null
  }
}

// WebSocket 连接
export function createWebSocket(): WebSocket {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return new WebSocket(`${protocol}//${window.location.host}/ws`)
}

export default api
