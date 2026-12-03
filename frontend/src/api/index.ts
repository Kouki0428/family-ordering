import axios from 'axios'
import { markNasOffline, nasReachable } from '../composables/useConnectivity'

// Android APK 内由原生层注入；浏览器继续走同源 /api 代理
const nativeBase = (window as any).__APP_API_BASE__ as string | undefined
const api = axios.create({
  baseURL: nativeBase || import.meta.env.VITE_API_BASE_URL || '',
  timeout: 10000,
})

// 拦截器：NAS 不可达时拦截所有写操作，明确提示且不发请求
const OFFLINE_WRITE_MESSAGE = '当前未连接到服务器，修改不成功'
api.interceptors.request.use(config => {
  const method = String(config?.method || '').toLowerCase()
  if (method !== 'get' && !nasReachable.value) {
    const err: any = new Error(OFFLINE_WRITE_MESSAGE)
    err.offline = true
    err.response = { status: 503, data: { detail: OFFLINE_WRITE_MESSAGE } }
    return Promise.reject(err)
  }
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// ---- 离线缓存：GET 成功时缓存，断网时回退缓存，实现离线浏览 ----
// APK 内 file:// 页面的 localStorage 不稳定，优先走原生 SharedPreferences 桥；浏览器仍用 localStorage
const offlineBridge = () => {
  const bridge = (window as any).AndroidApp
  return bridge && typeof bridge.loadOffline === 'function' && typeof bridge.saveOffline === 'function'
    ? bridge : null
}
const storeGet = (key: string): string | null => {
  const bridge = offlineBridge()
  if (bridge) return bridge.loadOffline(key)
  try { return localStorage.getItem(key) } catch { return null }
}
const storeSet = (key: string, value: string) => {
  const bridge = offlineBridge()
  if (bridge) bridge.saveOffline(key, value)
  else { try { localStorage.setItem(key, value) } catch { /* 容量满则忽略 */ } }
}

const CACHE_PREFIX = 'offline:get:'
// 精确键：同一接口不同参数各存一份；路径键：参数不匹配时的兜底快照
const cachePathKey = (config: any) => CACHE_PREFIX + (config.url || '')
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
        storeSet(cacheKey(cfg), data)
        storeSet(cachePathKey(cfg), data)
      } catch { /* 容量满则忽略 */ }
    }
    return response
  },
  error => {
    const cfg = error.config
    const method = String(cfg?.method || '').toLowerCase()
    // 网络错误（无响应）：立即标记为 NAS 不可达，让界面切到缓存模式
    if (!error.response) markNasOffline()
    // 网络错误（无响应）且是 GET：返回本地缓存，允许离线浏览
    if (!error.response && method === 'get') {
      const cached = readCache(cfg)
      if (cached !== null) return Promise.resolve({ data: cached, status: 200, config: cfg, headers: {}, statusText: 'offline' })
    }
    if (error.response?.status === 401) {
      localStorage.removeItem('token')
      localStorage.removeItem('user')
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

// WebSocket 连接
export function createWebSocket(): WebSocket {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return new WebSocket(`${protocol}//${window.location.host}/ws`)
}

export default api
