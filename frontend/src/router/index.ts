import { createRouter, createWebHistory } from 'vue-router'
import Order from '../views/Order.vue'
import Admin from '../views/Admin.vue'
import Kitchen from '../views/Kitchen.vue'
import Login from '../views/Login.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/login' },
    { path: '/login', component: Login, name: 'login' },
    { path: '/order', component: Order, name: 'order', meta: { requiresAuth: true } },
    { path: '/admin', component: Admin, name: 'admin', meta: { requiresAuth: true, adminOnly: true } },
    { path: '/kitchen', component: Kitchen, name: 'kitchen' },
    { path: '/:pathMatch(.*)*', redirect: '/login' },
  ],
})

router.beforeEach((to, _from, next) => {
  const token = localStorage.getItem('token')

  if (to.meta.requiresAuth && !token) {
    next('/login')
    return
  }

  if (to.meta.adminOnly) {
    let isAdmin = false
    try {
      isAdmin = !!JSON.parse(localStorage.getItem('user') || '{}').is_admin
    } catch {
      isAdmin = false
    }
    if (!isAdmin) {
      next('/order')
      return
    }
  }

  next()
})

export default router
