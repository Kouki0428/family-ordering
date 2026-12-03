import { createRouter, createWebHistory, createWebHashHistory } from 'vue-router'
// 首屏路径保持静态引入；Admin/Profile 较重且非首屏，改为路由级懒加载
import Order from '../views/Order.vue'
import Kitchen from '../views/Kitchen.vue'
import Login from '../views/Login.vue'
import { authApi } from '../api'
import { syncNativeUser } from '../utils/native'

const router = createRouter({
  // APK 内从 file:// 打开，history 模式刷新会丢路由，改用 hash
  history: (window as any).__APP_NATIVE__ ? createWebHashHistory() : createWebHistory(),
  routes: [
    { path: '/', redirect: '/login' },
    { path: '/login', component: Login, name: 'login' },
    { path: '/order', component: Order, name: 'order', meta: { requiresAuth: true } },
    { path: '/admin', component: () => import('../views/Admin.vue'), name: 'admin', meta: { requiresAuth: true } },
    { path: '/kitchen', component: Kitchen, name: 'kitchen' },
    { path: '/profile', component: () => import('../views/Profile.vue'), name: 'profile', meta: { requiresAuth: true } },
    { path: '/:pathMatch(.*)*', redirect: '/login' },
  ],
})

function currentUser(): any {
  try {
    return JSON.parse(localStorage.getItem('user') || '{}')
  } catch {
    return {}
  }
}

// 启动时静默校验一次 token 并续期，避免每次打开都要重新登录。
// 关键：绝不能 await 网络请求，否则无网冷启动时 authApi.me() 要等 10s 超时，
// 路由守卫一直挂起 → 首屏白屏；切到别的页再回来时校验已完成才显示。
// 这里改为后台校验，守卫立即放行，页面先用本地登录态 + 离线缓存渲染。
let bootstrapped = false
function bootstrap(): void {
  if (bootstrapped) return
  bootstrapped = true
  void (async () => {
    const token = localStorage.getItem('token')
    if (!token) return
    try {
      const user = await authApi.me()
      localStorage.setItem('user', JSON.stringify(user))
      const refreshed = await authApi.refresh()
      localStorage.setItem('token', refreshed.access_token)
    } catch (e: any) {
      // 仅在明确 token 失效时清理；网络错误（断网）时保留本地登录态，允许离线浏览缓存数据
      if (e?.response?.status === 401) {
        localStorage.removeItem('token')
        localStorage.removeItem('user')
      }
    }
  })()
}

router.beforeEach((to, _from, next) => {
  bootstrap()
  const token = localStorage.getItem('token')
  const user = currentUser()
  syncNativeUser(user)

  if (to.path === '/') {
    next(token ? (user.is_admin ? '/admin' : '/order') : '/login')
    return
  }

  if (to.path === '/login' && token) {
    next(user.is_admin ? '/admin' : '/order')
    return
  }

  if (to.meta.requiresAuth && !token) {
    next('/login')
    return
  }

  if (to.meta.adminOnly && !user.is_admin) {
    next('/order')
    return
  }

  next()
})

export default router
