import { ref } from 'vue'

/** 以能否访问 NAS 健康检查为准，而不是依赖飞行模式/navigator.onLine */
export const nasReachable = ref(true)

let timer: ReturnType<typeof setInterval> | null = null

export async function checkNasReachable(): Promise<boolean> {
  const native = !!(window as any).__APP_NATIVE__
  const base = (window as any).__APP_API_BASE__ || ''
  // APK 直连后端 /health；浏览器用无需认证的静态 version.json，
  // 避免 token 过期时 /api/auth/me 返回 401 被误判成 NAS 断网。
  const url = native ? `${base}/health` : '/version.json'
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 3000)
  try {
    // file:// 下 localStorage 偶尔会抛安全异常，不能让它中断连通性检查
    const token = localStorage.getItem('token')
    const res = await fetch(url, {
      method: 'GET',
      cache: 'no-store',
      signal: controller.signal,
      headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    })
    nasReachable.value = res.ok
  } catch {
    nasReachable.value = false
  } finally {
    clearTimeout(timeout)
  }
  return nasReachable.value
}

export function startConnectivityCheck() {
  checkNasReachable()
  if (timer) clearInterval(timer)
  timer = setInterval(() => {
    // 后台不可见时不做无意义探测；回到前台由 App.vue 主动触发一次
    if (typeof document === 'undefined' || document.visibilityState === 'visible') checkNasReachable()
  }, 10000)
}

export function stopConnectivityCheck() {
  if (timer) clearInterval(timer)
  timer = null
}

/** 请求层发现网络错误时立刻置为离线，不用等下一次轮询 */
export function markNasOffline() {
  nasReachable.value = false
}
