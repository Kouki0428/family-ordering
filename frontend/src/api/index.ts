import axios from 'axios'

// Android APK 内由原生层注入；浏览器继续走同源 /api 代理
const nativeBase = (window as any).__APP_API_BASE__ as string | undefined
const api = axios.create({
  baseURL: nativeBase || import.meta.env.VITE_API_BASE_URL || '',
  timeout: 10000,
})

// 拦截器：自动添加 Token
api.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

// 拦截器：处理 401 错误
api.interceptors.response.use(
  response => response,
  error => {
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

// WebSocket 连接
export function createWebSocket(): WebSocket {
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return new WebSocket(`${protocol}//${window.location.host}/ws`)
}

export default api
