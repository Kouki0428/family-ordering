import { ref, computed } from 'vue'

export interface UnreadItem {
  id: string
  title: string
  message: string
  type: 'success' | 'warning' | 'info' | 'error'
  ts: number
}

const STORAGE_KEY = 'family_ordering_unread'
const PREF_KEY = 'family_ordering_notify_pref'
const MAX_ITEMS = 50

// 系统通知偏好（全局单例）：开关 + 接收类型
export interface SystemNotifyPref {
  enabled: boolean
  types: string[]
}
const sysPref = ref<SystemNotifyPref>(loadPref())

function loadPref(): SystemNotifyPref {
  try {
    const raw = localStorage.getItem(PREF_KEY)
    if (!raw) return { enabled: true, types: [] }
    const p = JSON.parse(raw)
    return { enabled: p.enabled !== false, types: Array.isArray(p.types) ? p.types : [] }
  } catch {
    return { enabled: true, types: [] }
  }
}

/** 更新系统通知偏好（保存设置时调用，立即生效） */
export function setSystemNotifyPref(pref: SystemNotifyPref) {
  sysPref.value = pref
  try { localStorage.setItem(PREF_KEY, JSON.stringify(pref)) } catch { /* ignore */ }
}

/** 判断某类系统通知是否开启 */
export function systemNotifyAllowed(eventType: string): boolean {
  if (!sysPref.value.enabled) return false
  const types = sysPref.value.types
  return !types.length || types.includes(eventType)
}

// 全局单例未读列表
const items = ref<UnreadItem[]>(load())
const unreadCount = computed(() => items.value.length)

function load(): UnreadItem[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    const arr = raw ? JSON.parse(raw) : []
    return Array.isArray(arr) ? arr.slice(0, MAX_ITEMS) : []
  } catch {
    return []
  }
}

function persist() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(items.value))
  } catch { /* ignore */ }
}

/** 内容+时间窗去重键，避免前端与 APK 对同一条消息各记一次 */
function dedupeKey(title: string, message: string, ts: number): string {
  return `${title}|${message}|${Math.floor(ts / 5000)}`
}

/** 新增一条未读通知 */
export function addUnread(title: string, message: string, type: UnreadItem['type'] = 'info') {
  const now = Date.now()
  const key = dedupeKey(title, message, now)
  if (items.value.some(i => dedupeKey(i.title, i.message, i.ts) === key)) return
  items.value.unshift({
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    title,
    message,
    type,
    ts: now,
  })
  if (items.value.length > MAX_ITEMS) items.value = items.value.slice(0, MAX_ITEMS)
  persist()
}

/** 合并 APK 传来的未读（按 id 去重） */
export function mergeNative(list: UnreadItem[]) {
  const seenIds = new Set(items.value.map(i => i.id))
  const seenKeys = new Set(items.value.map(i => dedupeKey(i.title, i.message, i.ts)))
  let added = false
  for (const it of list) {
    const key = dedupeKey(it.title, it.message, it.ts)
    if (!seenIds.has(it.id) && !seenKeys.has(key)) {
      items.value.push(it)
      seenIds.add(it.id)
      seenKeys.add(key)
      added = true
    }
  }
  if (added) {
    items.value.sort((a, b) => b.ts - a.ts)
    if (items.value.length > MAX_ITEMS) items.value = items.value.slice(0, MAX_ITEMS)
    persist()
  }
}

/** 清除全部未读 */
export function clearUnread() {
  items.value = []
  persist()
}

/** 删除单条 */
export function removeUnread(id: string) {
  items.value = items.value.filter(i => i.id !== id)
  persist()
}

/** 格式化时间 */
export function formatTs(ts: number): string {
  const d = new Date(ts)
  const now = new Date()
  const sameDay = d.toDateString() === now.toDateString()
  const hm = d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })
  return sameDay ? hm : `${d.getMonth() + 1}/${d.getDate()} ${hm}`
}

export function useNotifications() {
  return { items, unreadCount, addUnread, mergeNative, clearUnread, removeUnread, formatTs }
}
