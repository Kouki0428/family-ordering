import { ref, onMounted, onUnmounted } from 'vue'
import { ElNotification } from 'element-plus'
import { addUnread, mergeNative, systemNotifyAllowed, type UnreadItem } from './useNotifications'

let ws: WebSocket | null = null
let reconnectTimer: any = null
let heartbeatTimer: any = null
let reconnectAttempts = 0

// 全局连接状态
export const wsConnected = ref(false)
export const wsMessage = ref<any>(null)
// 在线用户 id 列表
export const onlineUsers = ref<number[]>([])

// 消息回调列表
const messageCallbacks: Array<(data: any) => void> = []

/**
 * 初始化 WebSocket 连接
 */
export function initWebSocket() {
  if (ws && (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING)) {
    return
  }

  const nativeWs = (window as any).__APP_WS_URL__ as string | undefined
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  let token = ''
  try { token = localStorage.getItem('token') || '' } catch { /* file:// 存储异常时按未登录处理 */ }
  const baseUrl = nativeWs || `${protocol}//${window.location.host}/ws`
  try {
    ws = new WebSocket(token ? `${baseUrl}${baseUrl.includes('?') ? '&' : '?'}token=${encodeURIComponent(token)}` : baseUrl)
  } catch (e) {
    // 地址非法或无网时构造 WebSocket 抛错，不能中断页面 onMounted 后续初始化
    console.error('WebSocket 初始化失败:', e)
    return
  }

  ws.onopen = () => {
    wsConnected.value = true
    reconnectAttempts = 0
    console.log('WebSocket 已连接')

    // 启动心跳
    startHeartbeat()
  }

  ws.onmessage = (event) => {
    if (event.data === 'pong') return
    try {
      const data = JSON.parse(event.data)
      wsMessage.value = data
      if (data.type === 'online_users' && Array.isArray(data.data?.users)) {
        onlineUsers.value = data.data.users
      }

      // 通知所有回调
      messageCallbacks.forEach(callback => {
        try {
          callback(data)
        } catch (e) {
          console.error('回调执行失败:', e)
        }
      })
    } catch (e) {
      console.error('解析消息失败:', e)
    }
  }

  ws.onclose = () => {
    wsConnected.value = false
    console.log('WebSocket 已断开，尝试重连...')
    
    // 停止心跳
    stopHeartbeat()
    
    // 自动重连
    scheduleReconnect()
  }

  ws.onerror = (error) => {
    console.error('WebSocket 错误:', error)
  }
}

/**
 * 添加消息回调
 */
export function onMessage(callback: (data: any) => void) {
  messageCallbacks.push(callback)
  return () => {
    const index = messageCallbacks.indexOf(callback)
    if (index > -1) {
      messageCallbacks.splice(index, 1)
    }
  }
}

/**
 * 调度重连
 */
function scheduleReconnect() {
  if (reconnectTimer) {
    clearTimeout(reconnectTimer)
  }
  // 指数退避，避免 NAS 长时间离线时每 3 秒空连一次
  const delay = Math.min(30000, 3000 * Math.pow(2, reconnectAttempts++))
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null
    initWebSocket()
  }, delay)
}

/**
 * 启动心跳
 */
function startHeartbeat() {
  stopHeartbeat()
  heartbeatTimer = setInterval(() => {
    // 页面隐藏时暂停心跳；回到前台由 App.vue 主动 initWebSocket 恢复
    if (!document.hidden && ws && ws.readyState === WebSocket.OPEN) {
      ws.send('ping')
    }
  }, 25000)
}

/**
 * 停止心跳
 */
function stopHeartbeat() {
  if (heartbeatTimer) {
    clearInterval(heartbeatTimer)
    heartbeatTimer = null
  }
}

/**
 * 在组件中使用 WebSocket
 */
export function useWebSocket() {
  let cleanup: (() => void) | null = null

  onMounted(() => {
    initWebSocket()
  })

  onUnmounted(() => {
    if (cleanup) {
      cleanup()
    }
  })

  return {
    wsConnected,
    wsMessage,
    onMessage
  }
}

/**
 * 显示通知：始终记入未读中心；页面可见时额外弹 ElNotification。
 * 页面不可见（切到后台/锁屏）时只记未读，下次打开点铃铛可看。
 */
export function showNotification(
  title: string,
  message: string,
  type: 'success' | 'warning' | 'info' | 'error' = 'info',
  eventType = '',
) {
  // 系统通知总开关 + 类型过滤（未传类型则按总开关放行）
  if (!systemNotifyAllowed(eventType)) return
  addUnread(title, message, type)
  if (typeof document !== 'undefined' && document.hidden) return
  ElNotification({
    title,
    message,
    type,
    duration: 5000,
  })
}

/** 从 APK 原生层拉取后台期间缓存的未读，合并到前端 */
export function pullNativeUnread() {
  const bridge = (window as any).AndroidApp
  if (!bridge || typeof bridge.getUnreadNotifications !== 'function') return
  try {
    const raw = bridge.getUnreadNotifications()
    const list: UnreadItem[] = raw ? JSON.parse(raw) : []
    if (list.length) {
      mergeNative(list)
      bridge.clearUnreadNotifications()
    }
  } catch (e) {
    console.error('拉取原生未读失败:', e)
  }
}

// 暴露到 window，供 APK 回到前台时通过 evaluateJavascript 调用
if (typeof window !== 'undefined') {
  (window as any).pullNativeUnread = pullNativeUnread
}
