import { ref } from 'vue'

/** 以能否访问 NAS 健康检查为准，而不是依赖飞行模式/navigator.onLine */
export const nasReachable = ref(true)

let timer: ReturnType<typeof setInterval> | null = null

export async function checkNasReachable(): Promise<boolean> {
  const native = !!(window as any).__APP_NATIVE__
  const base = (window as any).__APP_API_BASE__ || ''
  // APK 直接访问 API 的 /health；浏览器走 nginx 的 /api/auth/me
  const url = native ? `${base}/health` : '/api/auth/me'
  const token = localStorage.getItem('token')
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 3000)
  try {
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
  timer = setInterval(checkNasReachable, 10000)
}

export function stopConnectivityCheck() {
  if (timer) clearInterval(timer)
  timer = null
}

/** 请求层发现网络错误时立刻置为离线，不用等下一次轮询 */
export function markNasOffline() {
  nasReachable.value = false
}
